import os
import osmnx as ox
import networkx as nx
import geopandas as gpd
from shapely.geometry import MultiPoint
from shapely import concave_hull
from sqlalchemy import create_engine, URL, text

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

hubs = gpd.read_postgis("SELECT * FROM dim_hubs", engine, geom_col="geom")
G = ox.load_graphml("data/mb_highways.graphml")

SPEED_MAP_NORMAL = {"motorway": 100, "motorway_link": 70, "trunk": 100, "trunk_link": 70, "primary": 90, "primary_link": 65, "secondary": 80, "secondary_link": 60}
SPEED_MAP_SPRING = {"motorway": 100, "motorway_link": 70, "trunk": 100, "trunk_link": 70, "primary": 85, "primary_link": 60, "secondary": 28, "secondary_link": 25}

for u, v, k, data in G.edges(keys=True, data=True):
    hw = data.get("highway", "secondary")
    if isinstance(hw, list): hw = hw[0]
    length_km = float(data.get("length", 100.0)) / 1000.0
    data["time_normal_mins"] = (length_km / SPEED_MAP_NORMAL.get(hw, 70)) * 60.0
    data["time_spring_mins"] = (length_km / SPEED_MAP_SPRING.get(hw, 35)) * 60.0

hubs["osm_node"] = ox.nearest_nodes(G, hubs.geometry.x, hubs.geometry.y)
iso_records = []

for season_mode, weight_col in [("Normal", "time_normal_mins"), ("Spring Restriction", "time_spring_mins")]:
    for _, h in hubs.iterrows():
        staging_penalty = 12.0 if h["hub_id"] in ["HUB-02", "HUB-03"] else 0.0
        cutoff_mins = 60.0 - staging_penalty

        # Find all highway nodes reachable within 60 minutes
        reachable = nx.single_source_dijkstra_path_length(G, h["osm_node"], cutoff=cutoff_mins, weight=weight_col)
        pts = [(G.nodes[n]["x"], G.nodes[n]["y"]) for n in reachable.keys()]

        if len(pts) >= 4:
            poly = concave_hull(MultiPoint(pts), ratio=0.35).buffer(0.015)
            iso_records.append({
                "iso_key": f"{h['hub_id']}_{season_mode}",
                "hub_id": h["hub_id"],
                "hub_name": h["hub_name"],
                "season_mode": season_mode,
                "sla_minutes": 60,
                "geom": poly
            })

gdf_iso = gpd.GeoDataFrame(iso_records, geometry="geom", crs="EPSG:4326")
gdf_iso.to_file("data/powerbi_isochrones.geojson", driver="GeoJSON")

with engine.begin() as conn:
    conn.execute(text("DROP TABLE IF EXISTS dim_isochrones;"))

gdf_iso.to_postgis("dim_isochrones", engine, if_exists="replace", index=False)
print(f"Success! Generated {len(gdf_iso)} 60-minute drive-time isochrone polygons.")
