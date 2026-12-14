# Cold-Chain & Agricultural Freight Bottleneck Optimizer V1.0 (Winnipeg & Southern Manitoba)

A geospatial network routing and warehouse site-selection pipeline that quantifies commercial trucking fuel costs, 60-minute delivery SLA coverage, and **Manitoba Spring Road Weight Restriction** detour penalties across Southern Manitoba.

---

## Business Problem & ROI

Freight carriers, food distributors, and agricultural haulers operating out of Winnipeg face two major spatial cost drivers: balancing warehouse lease rates against outbound highway mileage, and absorbing detour expenses during **Manitoba’s Spring Road Weight Restrictions (March–May)** when heavy commercial trucks are forced off secondary provincial roads (`PR` routes).

* **The Challenge:** Choosing a distribution hub based solely on cheap commercial rent or straight-line ("as the crow flies") map distances hides massive annual fuel burn and late-delivery penalties when spring thaw closures hit secondary corridors.
* **The Solution:** A **Python (`OSMnx` + `NetworkX`) -> PostGIS -> Power BI** spatial network engine that models real highway topology, simulates 120 route permutations across Normal and Spring Thaw regimes, and compares total annual operating costs (fixed warehouse lease + variable fleet fuel) across 4 candidate Winnipeg metro hubs.
* **Commercial Impact:**
  * **True Network Routing:** Replaces straight-line distance estimates with directed graph shortest-time routing across real Provincial Trunk Highways (`PTH`) and Provincial Roads (`PR`).
  * **Quantified Spring-Thaw Risk:** Isolates the exact incremental mileage, transit time, and CAD fuel penalty incurred during Manitoba's 10-week spring weight restriction window.
  * **Executive Site Selection:** Directly compares fixed industrial lease savings against variable round-trip diesel spend and 60-minute SLA customer coverage.

---

## System Architecture

```text
┌───────────────────────────────────────────────────────────────────┐
│               OpenStreetMap Highway Network (`OSMnx`)             │
│  Southern Manitoba Arterial Graph (PTH 1, 75, 59, 6, 7, 100/101)  │
└─────────────────────────────────┬─────────────────────────────────┘
                                  │
                                  ▼
┌───────────────────────────────────────────────────────────────────┐
│              Python Network and Isochrone (`NetworkX`)            │
│  • Normal Season (80–100 km/h) vs. Spring Thaw PR Impedance (28)  │
│  • Simulates 120 routes (4 Hubs × 15 Regional Stops × 2 Seasons)  │
│  • Generates 60-min drive-time isochrones (`shapely.concave_hull`)│
└─────────────────────────────────┬─────────────────────────────────┘
                                  │
                                  ▼
┌───────────────────────────────────────────────────────────────────┐
│              PostgreSQL 14 + PostGIS Spatial Warehouse            │
│  • `dim_hubs`, `dim_destinations` & `dim_isochrones` (GIST)       │
│  • `fact_route_simulations` & `vw_hub_route_analytics`            |
|     (Total Op Cost, Detours & 60m SLA)                            │
└─────────────────────────────────┬─────────────────────────────────┘
                                  │
                                  ▼
┌───────────────────────────────────────────────────────────────────┐
│               Power BI Fleet & Hub Site Optimizer                 │
│  • Native Bubble Map (SLA coverage) + Shape Map (60m Isochrones)  │
│  • Grouped Hub × Season Total Cost comparison chart               │
└───────────────────────────────────────────────────────────────────┘
```

---

## Repository Structure

```text
freight-routing-optimizer/
├── data/
│   ├── powerbi_hubs.geojson            # Candidate Winnipeg warehouse locations
│   ├── powerbi_destinations.geojson    # 15 Southern Manitoba customer/ag depots
│   ├── powerbi_routes.geojson          # Simplified simulated truck route geometries
│   ├── powerbi_isochrones.geojson      # 60-minute drive-time polygons (Normal vs. Spring)
│   └── powerbi_isochrones.json         # TopoJSON boundary file for Power BI Shape Map
├── dashboard/
│   └── Winnipeg_Freight_Hub_Optimizer.pbix
├── sql/
│   └── schema.sql                      # PostGIS tables, spatial indexes & analytical view
├── src/
│   ├── 01_load_locations.py            # Loads candidate hubs & regional stops to PostGIS
│   ├── 02_route_simulator.py           # Downloads OSM graph, runs Dijkstra & loads routes
│   ├── 03_generate_isochrones.py       # Builds 60-min concave-hull service polygons
├── .env.example                        # Database connection variables template
└── README.md
```

---

## Setup & Execution

1. **Database Setup:** Create `freight_optimizer_db` in PostgreSQL 14, enable PostGIS (`CREATE EXTENSION postgis;`), and execute `sql/schema.sql`.
2. **Environment Variables:** Copy `.env.example` to `.env` and populate `DB_USER`, `DB_PASS`, `DB_HOST`, `DB_PORT`, and `DB_NAME=freight_optimizer_db`.
3. **Run ETL, Routing, & Isochrone Pipelines:**
   ```bash
   conda activate gis
   pip install osmnx networkx scikit-learn geopandas sqlalchemy psycopg[binary] geoalchemy2
   python src/01_load_locations.py
   python src/02_route_simulator.py
   python src/03_generate_isochrones.py
   ```
   
4. **Open Power BI:** Open `dashboard/Winnipeg_Freight_Hub_Optimizer_V1.0.pbix` and click **Refresh** to load the latest warehouse simulation metrics.

---

## Power BI Dashboard — Seasonal SLA Coverage
The dashboard displays Normal and Spring seasonal SLA coverage as separate filled polygons in the Power BI Shape Map. The season filter switches between the two polygon views, allowing users to compare geographic service coverage under normal and spring road-restriction conditions.
