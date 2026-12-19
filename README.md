# Cold-Chain & Agricultural Freight Bottleneck Optimizer (Winnipeg & Southern Manitoba) — v2.0
An end-to-end geospatial network routing, isochrone service-area modeling, combinatorial vehicle routing, and warehouse site-selection platform that quantifies total commercial trucking costs (diesel fuel, preventive maintenance, and driver labor), 60-minute delivery SLA coverage, multi-stop milk-run savings, and Manitoba Spring Road Weight Restriction detour penalties across Southern Manitoba.

## Business Problem & Commercial ROI
Freight carriers, cold-chain food distributors, and agricultural haulers operating out of Winnipeg face two major spatial cost drivers: balancing commercial warehouse lease rates against outbound Class-8 fleet operating expenses, and absorbing detour penalties during Manitoba’s Spring Road Weight Restrictions (March–May) when heavy commercial trucks are forced off secondary provincial roads (PR routes).
* **The Challenge:** Evaluating distribution hubs based solely on warehouse rent or straight-line ("as the crow flies") map distances hides substantial annual diesel burn, driver overtime, and missed 60-minute SLA windows when spring thaw bans hit secondary corridors.
* **The Solution:** A Python (OSMnx + NetworkX + Google OR-Tools) -> PostGIS -> Power BI (v1.0) & Streamlit Web GIS (v2.0) spatial optimization platform that models real highway topology, simulates 120 route permutations across Normal and Spring Thaw regimes, generates 60-minute drive-time isochrone polygons, solves a Capacitated Vehicle Routing Problem (CVRP) for multi-stop milk runs, and compares total annual landed costs across 4 candidate Winnipeg metro hubs.

## Key Findings Across Winnipeg Hubs:
* CentrePort Canada Way (HUB-01) — Lowest Total Cost & Maximum SLA Coverage: Direct access to the Perimeter Highway (PTH 101/100) and Trans-Canada West without inner-city staging delays yields the lowest combined fleet operating + lease cost and maximum 60-minute SLA reach.
* Headingley (HUB-04) — Highest Total Landed Cost: Longer outbound distances and seasonal detour exposure to eastern and southern Manitoba depots make Headingley the highest-cost hub across the 15-stop regional network.
* Multi-Stop Milk-Run Consolidation (OR-Tools): Consolidating nearby regional depots onto 26-pallet trailers reduces annual loop mileage by ~18–25%, with elevated savings during spring road restrictions.

## System Architecture (v1.0 & v2.0)

```text
┌───────────────────────────────────────────────────────────────────┐
│               OpenStreetMap Highway Network (`OSMnx`)             │
│  Southern Manitoba Arterial Graph (PTH 1, 75, 59, 6, 7, 100/101)  │
└─────────────────────────────────┬─────────────────────────────────┘
                                  │
                                  ▼
┌───────────────────────────────────────────────────────────────────┐
│        Python Network, Isochrone & VRP Engine (`NetworkX`)        │
│  • [v1.0] Simulates 120 routes (4 Hubs × 15 Stops × 2 Seasons)    │
│  • [v2.0] Generates 60-min drive-time isochrones (`concave_hull`) │
│  • [v2.0] Solves 26-pallet Multi-Stop Milk Runs (`OR-Tools` CVRP) │
└─────────────────────────────────┬─────────────────────────────────┘
                                  │
                                  ▼
┌───────────────────────────────────────────────────────────────────┐
│              PostgreSQL 14 + PostGIS Spatial Warehouse            │
│  • `dim_hubs`, `dim_destinations`, `dim_isochrones` (`GIST`)      │
│  • `fact_route_simulations` & `fact_vrp_savings`                  │
│  • `vw_hub_route_analytics` (Fuel + Maint + Driver Labor + SLA)   │
└───────────────┬─────────────────────────────────┬─────────────────┘
                │                                 │
                ▼                                 ▼
┌───────────────────────────────┐ ┌─────────────────────────────────┐
│  [v1.0] Power BI Desktop      │ │  [v2.0] Streamlit Web GIS App   │
│  • Bubble Map & Shape Map     │ │  • Multi-layer Folium street map│
│  • Hub & Season Slicers       │ │  • 60m Isochrones + Z-sorted SLA│
│  • Detour Dispatch Manifest   │ │  • Altair stacked cost chart    │
└───────────────────────────────┘ └─────────────────────────────────┘
```

## Repository Structure

```text
freight-routing-optimizer/
├── app.py                              # [v2.0] Interactive Streamlit + Folium + Altair Web GIS UI
├── data/
│   ├── powerbi_hubs.geojson            # Candidate Winnipeg warehouse locations
│   ├── powerbi_destinations.geojson    # 15 Southern Manitoba customer/ag depots
│   ├── powerbi_routes.geojson          # Simulated truck route geometries (Normal vs. Spring)
│   ├── powerbi_isochrones.geojson      # [v1.0] 60-minute drive-time polygons
│   └── powerbi_isochrones.json         # [v1.0] TopoJSON boundary file for Power BI Shape Map
├── dashboard/
│   └── Winnipeg_Freight_Hub_Optimizer.pbix # [v1.0] Power BI Desktop dashboard
├── sql/
│   └── schema.sql                      # PostGIS tables, spatial indexes & analytical view
├── src/
│   ├── 01_load_locations.py            # [v1.0] Loads candidate hubs & regional stops to PostGIS
│   ├── 02_route_simulator.py           # [v1.0] Downloads OSM graph, runs Dijkstra & loads routes
│   ├── 03_generate_isochrones.py       # [v1.0] Builds 60-min concave-hull service polygons
│   └── 04_milkrun_vrp.py               # [v2.0] Solves multi-stop CVRP milk runs via OR-Tools
├── .env.example                        # Database connection variables template
├── .gitignore                          # Excludes .env, caches, and heavy .graphml files
└── README.md
```

## Setup & Execution Guide

### Prerequisites & Environment Setup

1. Database Setup: Create freight_optimizer_db in PostgreSQL 14+, enable PostGIS (CREATE EXTENSION IF NOT EXISTS postgis;), and execute sql/schema.sql.
2. Environment Variables: Copy .env.example to .env and populate DB_USER, DB_PASS, DB_HOST, DB_PORT, and DB_NAME=freight_optimizer_db.
3. Python Dependencies:
```bash
conda activate gis
pip install osmnx networkx scikit-learn ortools geopandas sqlalchemy psycopg[binary] geoalchemy2 streamlit streamlit-folium folium altair
```

### Part 1: Version 1.0 Pipeline & Power BI Desktop Dashboard

Run the core location loader and seasonal highway route simulator (Normal vs. Spring Restriction road bans):
```bash
python src/01_load_locations.py
python src/02_route_simulator.py
python src/03_generate_isochrones.py
```

### Launch the v1.0 Power BI Dashboard:

1. Open dashboard/Winnipeg_Freight_Hub_Optimizer.pbix in Power BI Desktop.
2. Click Refresh on the Home ribbon to pull the latest simulated routes from vw_hub_route_analytics.
3. Use the Candidate Hub and Season Mode slicers to inspect annual Class-8 fleet operating costs ($0.92/km fuel, $0.45/km maintenance, $38.00/hr driver labor), 10-week spring thaw detour penalties, and 60-minute SLA coverage. (Built with native Power BI Map and Shape Map visuals—no Microsoft 365 AppSource sign-in required).
4. Generate 60-Minute Drive-Time Isochrones: Computes single-source Dijkstra reachability (60 mins minus urban staging penalties) across the cached Manitoba highway graph, wraps reachable nodes in shapely.concave_hull polygons, and loads dim_isochrones into PostGIS.

### Part 2: Version 2.0 Upgrades (Isochrones, OR-Tools Milk Runs & Streamlit Web GIS)

**Extend the v1.0 database with 60-minute drive-time service polygons and multi-stop Capacitated Vehicle Routing (Google OR-Tools), then launch the unified Web GIS application:**

1. Run Multi-Stop Milk-Run VRP Optimization (Google OR-Tools):
```bash
python src/04_milkrun_vrp.py
```
Solves a Capacitated Vehicle Routing Problem (26-pallet 53-foot trailer capacity, 6 pallets/visit, up to 4 stops per loop across 5 available vehicles per hub) and persists annualized mileage and cost savings into fact_vrp_savings.

2 Launch the v2.0 Interactive Web GIS Dashboard (Streamlit + Folium + Altair):
```bash
streamlit run app.py
```

Opens http://localhost:8501 in your browser with:

* **Multi-Layer Interactive Street Map (Folium):** Overlays 60-minute drive-time isochrones, Z-sorted highway route trajectories (keeping green Within 60m SLA routes cleanly visible on top), and shipment-weighted customer depots.
* **Dynamic Stacked Cost Chart (Altair):** Compares all 4 candidate Winnipeg hubs side-by-side with Annual Fleet Op Cost at the base and Annual Lease stacked on top, updating live between Normal and Spring Restriction.
* **Detour Dispatch Manifest:** Full route-by-route breakdown of detour miles, driver delay, and SLA status.
