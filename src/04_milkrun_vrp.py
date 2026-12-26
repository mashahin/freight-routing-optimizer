import os
import numpy as np
import pandas as pd
from ortools.constraint_solver import routing_enums_pb2, pywrapcp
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

routes = pd.read_sql("SELECT * FROM vw_hub_route_analytics", engine)
dests = pd.read_sql("SELECT * FROM dim_destinations ORDER BY dest_id", engine)

# Build approximate pairwise distance matrix (km) between stops using Haversine * 1.22 road circuity factor
def road_dist_matrix(coords):
    n = len(coords)
    mat = np.zeros((n, n), dtype=int)
    for i in range(n):
        for j in range(n):
            if i != j:
                lat1, lon1 = np.radians(coords[i])
                lat2, lon2 = np.radians(coords[j])
                dlat, dlon = lat2 - lat1, lon2 - lon1
                a = np.sin(dlat/2)**2 + np.cos(lat1)*np.cos(lat2)*np.sin(dlon/2)**2
                km = 2 * 6371 * np.arcsin(np.sqrt(a)) * 1.22
                mat[i, j] = int(round(km * 100))  # Store in decameters for integer solver
    return mat

hubs = pd.read_sql("SELECT * FROM dim_hubs ORDER BY hub_id", engine)
vrp_summary = []

for _, h in hubs.iterrows():
    # Node 0 = Hub, Nodes 1..15 = Destinations
    all_coords = [(h["lat"], h["lon"])] + list(zip(dests["lat"], dests["lon"]))
    dist_mat = road_dist_matrix(all_coords)
    demands = [0] + [1] * len(dests)  # Each stop = 1 pallet cluster; truck capacity = 4 stops per milk-run

    manager = pywrapcp.RoutingIndexManager(len(all_coords), 5, 0)  # Up to 5 trucks
    routing = pywrapcp.RoutingModel(manager)

    def distance_callback(from_index, to_index):
        return dist_mat[manager.IndexToNode(from_index)][manager.IndexToNode(to_index)]

    transit_cb_idx = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_cb_idx)

    def demand_callback(from_index):
        return demands[manager.IndexToNode(from_index)]

    demand_cb_idx = routing.RegisterUnaryTransitCallback(demand_callback)
    routing.AddDimensionWithVehicleCapacity(demand_cb_idx, 0, [26]*5, True, "Capacity")

    search_params = pywrapcp.DefaultRoutingSearchParameters()
    search_params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    solution = routing.SolveWithParameters(search_params)

    milkrun_km = solution.ObjectiveValue() / 100.0
    p2p_km = routes[(routes["hub_id"] == h["hub_id"]) & (routes["season_mode"] == "Normal")]["distance_km"].sum() * 2
    savings_pct = round(((p2p_km - milkrun_km) / p2p_km) * 100, 1)

    vrp_summary.append({
        "hub_id": h["hub_id"],
        "hub_name": h["hub_name"],
        "point_to_point_loop_km": round(p2p_km, 1),
        "optimized_milkrun_km": round(milkrun_km, 1),
        "distance_savings_pct": savings_pct,
        "annual_vrp_savings_cad": round((p2p_km - milkrun_km) * 1.37 * 52 * 4, 2)  # ~$1.37/km fuel+maint across 4 weekly cycles
    })

df_vrp = pd.DataFrame(vrp_summary)
with engine.begin() as conn:
    conn.execute(text("DROP TABLE IF EXISTS fact_vrp_savings;"))

df_vrp.to_sql("fact_vrp_savings", engine, if_exists="replace", index=False)
print(df_vrp.to_string(index=False))