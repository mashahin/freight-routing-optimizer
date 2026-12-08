import os
import osmnx as ox
import networkx as nx
import pandas as pd
import geopandas as gpd
from shapely.geometry import LineString
from sqlalchemy import create_engine, URL, text

# 1. Load .env credentials safely
with open(".env") as f:
    for line in f:
        if line.strip() and not line.startswith("#") and "=" in line:
            k, v = line.strip().split("=", 1)
            os.environ[k.strip()] = v.strip().strip('"').strip("'")

engine = create_engine(URL.create(
    "postgresql+psycopg",
    username=os.getenv("DB_USER"),
    password=os.getenv("DB_PASS"),
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT")),
    database=os.getenv("DB_NAME"),
))

# 2. Load candidate hubs and regional destinations from PostGIS
hubs = gpd.read_postgis("SELECT * FROM dim_hubs", engine, geom_col="geom")
dests = gpd.read_postgis("SELECT * FROM dim_destinations", engine, geom_col="geom")
print(f"Loaded {len(hubs)} hubs and {len(dests)} destinations.")

# 3. Download Southern Manitoba highway graph in 1 single query & cache locally
graph_path = "data/mb_highways.graphml"
custom_filter = '["highway"~"motorway|motorway_link|trunk|trunk_link|primary|primary_link|secondary|secondary_link"]'
bbox = (-98.95, 49.02, -96.35, 50.72)  # (west, south, east, north)

if os.path.exists(graph_path):
    print("Loading cached Manitoba highway graph from disk...")
    G = ox.load_graphml(graph_path)
else:
    # Single-query setting prevents 14x sub-query rate limits; leave overpass_url untouched!
    ox.settings.max_query_area_size = 50_000_000_000
    ox.settings.requests_timeout = 180

    print("Downloading Southern Manitoba highway graph in 1 single query (~10-20s)...")
    G = ox.graph_from_bbox(bbox=bbox, custom_filter=custom_filter, simplify=True)
    G = ox.truncate.largest_component(G, strongly=True)
    ox.save_graphml(G, graph_path)
    print("Saved highway graph to data/mb_highways.graphml for instant future runs.")

# 4. Assign commercial truck speeds & travel times for Normal vs. Spring Thaw
SPEED_MAP_NORMAL = {
    "motorway": 100, "motorway_link": 70,
    "trunk": 100, "trunk_link": 70,
    "primary": 90, "primary_link": 65,
    "secondary": 80, "secondary_link": 60,
}

# During Spring Road Restrictions, secondary PR roads face heavy weight/speed & detour penalties
SPEED_MAP_SPRING = {
    "motorway": 100, "motorway_link": 70,
    "trunk": 100, "trunk_link": 70,
    "primary": 85, "primary_link": 60,
    "secondary": 28, "secondary_link": 25,  # Forces router onto RTAC primary highways where possible
}

for u, v, k, data in G.edges(keys=True, data=True):
    hw = data.get("highway", "secondary")
    if isinstance(hw, list):
        hw = hw[0]
    length_km = float(data.get("length", 100.0)) / 1000.0
    data["length_km"] = length_km

    spd_norm = SPEED_MAP_NORMAL.get(hw, 70)
    spd_spr = SPEED_MAP_SPRING.get(hw, 35)

    data["time_normal_mins"] = (length_km / spd_norm) * 60.0
    data["time_spring_mins"] = (length_km / spd_spr) * 60.0

# 5. Snap hubs and destinations to nearest highway nodes
hubs["osm_node"] = ox.nearest_nodes(G, hubs.geometry.x, hubs.geometry.y)
dests["osm_node"] = ox.nearest_nodes(G, dests.geometry.x, dests.geometry.y)

# 6. Compute shortest-time truck routes across all 120 permutations
FUEL_RATE_CAD_PER_KM = 0.92  # Commercial Class-8 refrigerated/grain truck operating fuel rate
route_records = []

for season_mode, weight_col in [("Normal", "time_normal_mins"), ("Spring Restriction", "time_spring_mins")]:
    print(f"Simulating {season_mode} routes...")
    for _, h in hubs.iterrows():
        for _, d in dests.iterrows():
            path_nodes = nx.shortest_path(G, source=h["osm_node"], target=d["osm_node"], weight=weight_col)

            total_km = 0.0
            total_mins = 0.0
            coords = [(G.nodes[path_nodes[0]]["x"], G.nodes[path_nodes[0]]["y"])]

            for n1, n2 in zip(path_nodes[:-1], path_nodes[1:]):
                edge_dict = G.get_edge_data(n1, n2)
                best_edge = min(edge_dict.values(), key=lambda x: x[weight_col])
                total_km += best_edge["length_km"]
                total_mins += best_edge[weight_col]
                coords.append((G.nodes[n2]["x"], G.nodes[n2]["y"]))

            # Add 12 mins urban/yard staging time for inner-city Winnipeg hubs (HUB-02, HUB-03)
            if h["hub_id"] in ["HUB-02", "HUB-03"]:
                total_mins += 12.0

            fuel_cost = total_km * FUEL_RATE_CAD_PER_KM

            route_records.append({
                "hub_id": h["hub_id"],
                "dest_id": d["dest_id"],
                "season_mode": season_mode,
                "distance_km": round(total_km, 2),
                "drive_time_mins": round(total_mins, 1),
                "fuel_cost_cad": round(fuel_cost, 2),
                "route_geom": LineString(coords)
            })

gdf_routes = gpd.GeoDataFrame(route_records, geometry="route_geom", crs="EPSG:4326")

# 7. Export simplified GeoJSON for Power BI & load into PostGIS
gdf_routes_simple = gdf_routes.copy()
gdf_routes_simple["route_geom"] = gdf_routes_simple["route_geom"].simplify(0.001)
gdf_routes_simple.to_file("data/powerbi_routes.geojson", driver="GeoJSON")

with engine.begin() as conn:
    conn.execute(text("TRUNCATE TABLE fact_route_simulations RESTART IDENTITY;"))

gdf_routes.to_postgis("fact_route_simulations", engine, if_exists="append", index=False)

print(f"Success! Simulated & stored {len(gdf_routes)} truck routes in fact_route_simulations.")
