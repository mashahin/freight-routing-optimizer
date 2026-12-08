import os
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point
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

# 2. Define 4 Candidate Winnipeg Metro Distribution Hubs
hubs_data = [
    {"hub_id": "HUB-01", "hub_name": "CentrePort Canada Logistics Hub", "corridor": "NW Perimeter / Hwy 101", "monthly_lease_cad": 24500.00, "lat": 49.9365, "lon": -97.2915},
    {"hub_id": "HUB-02", "hub_name": "Inkster Cold-Storage Park", "corridor": "North / Route 90 & Hwy 7", "monthly_lease_cad": 19800.00, "lat": 49.9468, "lon": -97.1852},
    {"hub_id": "HUB-03", "hub_name": "St. Boniface Industrial Terminal", "corridor": "East / Hwy 1E & Hwy 59", "monthly_lease_cad": 18200.00, "lat": 49.8825, "lon": -97.0785},
    {"hub_id": "HUB-04", "hub_name": "Headingley Trans-Canada Depot", "corridor": "West / Hwy 1W & Hwy 100", "monthly_lease_cad": 15500.00, "lat": 49.8755, "lon": -97.4120},
]

df_hubs = pd.DataFrame(hubs_data)
gdf_hubs = gpd.GeoDataFrame(
    df_hubs.drop(columns=["lat", "lon"]),
    geometry=[Point(xy) for xy in zip(df_hubs["lon"], df_hubs["lat"])],
    crs="EPSG:4326"
)

# 3. Define 15 Southern Manitoba Customer & Ag-Depot Destinations
dest_data = [
    {"dest_id": "DST-01", "dest_name": "Portage la Prairie Food Hub", "region": "Central Plains", "weekly_shipments": 14, "spring_restricted_access": False, "lat": 49.9728, "lon": -98.2919},
    {"dest_id": "DST-02", "dest_name": "Winkler Cold Distribution", "region": "Pembina Valley", "weekly_shipments": 12, "spring_restricted_access": False, "lat": 49.1817, "lon": -97.9397},
    {"dest_id": "DST-03", "dest_name": "Morden Agri-Processing", "region": "Pembina Valley", "weekly_shipments": 9, "spring_restricted_access": False, "lat": 49.1919, "lon": -98.1014},
    {"dest_id": "DST-04", "dest_name": "Steinbach Regional Grocery", "region": "Eastman", "weekly_shipments": 15, "spring_restricted_access": False, "lat": 49.5258, "lon": -96.6839},
    {"dest_id": "DST-05", "dest_name": "Selkirk Interlake Supply", "region": "Interlake", "weekly_shipments": 11, "spring_restricted_access": False, "lat": 50.1436, "lon": -96.8845},
    {"dest_id": "DST-06", "dest_name": "Morris Hwy 75 Freight Stop", "region": "Red River South", "weekly_shipments": 8, "spring_restricted_access": False, "lat": 49.3547, "lon": -97.3653},
    {"dest_id": "DST-07", "dest_name": "Altona Seed & Oil Terminal", "region": "Red River South", "weekly_shipments": 7, "spring_restricted_access": True, "lat": 49.1044, "lon": -97.5597},
    {"dest_id": "DST-08", "dest_name": "Carman Secondary Ag Depot", "region": "Pembina Valley", "weekly_shipments": 8, "spring_restricted_access": True, "lat": 49.4992, "lon": -98.0016},
    {"dest_id": "DST-09", "dest_name": "Stonewall Quarry & Farm Supply", "region": "Interlake", "weekly_shipments": 10, "spring_restricted_access": True, "lat": 50.1344, "lon": -97.3261},
    {"dest_id": "DST-10", "dest_name": "Beausejour Hwy 44 Terminal", "region": "Eastman", "weekly_shipments": 6, "spring_restricted_access": True, "lat": 50.0622, "lon": -96.5161},
    {"dest_id": "DST-11", "dest_name": "Gimli Lakefront Cold Storage", "region": "Interlake", "weekly_shipments": 5, "spring_restricted_access": True, "lat": 50.6336, "lon": -96.9908},
    {"dest_id": "DST-12", "dest_name": "Niverville Commercial Park", "region": "Eastman", "weekly_shipments": 9, "spring_restricted_access": True, "lat": 49.6056, "lon": -97.0431},
    {"dest_id": "DST-13", "dest_name": "Rosenort Manufacturing Hub", "region": "Red River South", "weekly_shipments": 7, "spring_restricted_access": True, "lat": 49.4578, "lon": -97.4342},
    {"dest_id": "DST-14", "dest_name": "MacGregor West Corridor Stop", "region": "Central Plains", "weekly_shipments": 5, "spring_restricted_access": False, "lat": 49.9722, "lon": -98.7917},
    {"dest_id": "DST-15", "dest_name": "Oak Bluff South Perimeter", "region": "Red River South", "weekly_shipments": 10, "spring_restricted_access": False, "lat": 49.7761, "lon": -97.3236},
]

df_dest = pd.DataFrame(dest_data)
gdf_dest = gpd.GeoDataFrame(
    df_dest.drop(columns=["lat", "lon"]),
    geometry=[Point(xy) for xy in zip(df_dest["lon"], df_dest["lat"])],
    crs="EPSG:4326"
)

# 4. Export GeoJSONs for Power BI Reference Layers
gdf_hubs.to_file("data/powerbi_hubs.geojson", driver="GeoJSON")
gdf_dest.to_file("data/powerbi_destinations.geojson", driver="GeoJSON")

# 5. Load cleanly into PostGIS (Idempotent Truncate + Append)
with engine.begin() as conn:
    conn.execute(text("TRUNCATE TABLE dim_hubs, dim_destinations RESTART IDENTITY CASCADE;"))

gdf_hubs.rename(columns={"geometry": "geom"}).set_geometry("geom").to_postgis(
    "dim_hubs", engine, if_exists="append", index=False
)
gdf_dest.rename(columns={"geometry": "geom"}).set_geometry("geom").to_postgis(
    "dim_destinations", engine, if_exists="append", index=False
)

print(f"Success! Loaded {len(gdf_hubs)} candidate hubs and {len(gdf_dest)} regional destinations into PostGIS.")
