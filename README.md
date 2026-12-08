# Cold-Chain & Agricultural Freight Bottleneck Optimizer (Winnipeg & Southern Manitoba)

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
│              Python Graph & Impedance Engine (`NetworkX`)         │
│  • Normal Season: Full highway speeds (80–100 km/h)               │
│  • Spring Thaw: Secondary PR road impedance penalty -> RTAC detour│
│  • Simulates 120 routes (4 Hubs × 15 Regional Stops × 2 Seasons)  │
└─────────────────────────────────┬─────────────────────────────────┘
                                  │
                                  ▼
┌───────────────────────────────────────────────────────────────────┐
│              PostgreSQL 14 + PostGIS Spatial Warehouse            │
│  • `dim_hubs` & `dim_destinations` (GIST-indexed Points + Lat/Lon)│
│  • `fact_route_simulations` (LineString route geometries & costs) │
│  • `vw_hub_route_analytics` (Detour deltas & 60-min SLA flags)    │
└─────────────────────────────────┬─────────────────────────────────┘
                                  │
                                  ▼
┌───────────────────────────────────────────────────────────────────┐
│               Power BI Fleet & Hub Site Optimizer                 │
│  • Interactive regional SLA map (Bubble size = weekly shipments)  │
│  • Warehouse Lease vs. Annual Fleet Fuel trade-off breakdown      │
│  • Spring-thaw detour manifest sorted by delay penalty            │
└───────────────────────────────────────────────────────────────────┘
```

---

## Repository Structure

```text
freight-routing-optimizer/
├── data/
│   ├── powerbi_hubs.geojson            # Candidate Winnipeg warehouse locations
│   ├── powerbi_destinations.geojson    # 15 Southern Manitoba customer/ag depots
│   └── powerbi_routes.geojson          # Simplified simulated truck route geometries
├── dashboard/
│   └── Winnipeg_Freight_Hub_Optimizer.pbix
├── sql/
│   └── schema.sql                      # PostGIS tables, spatial indexes & analytical view
├── src/
│   ├── 01_load_locations.py            # Loads candidate hubs & regional stops to PostGIS
│   └── 02_route_simulator.py           # Downloads OSM graph, runs Dijkstra & loads routes
├── .env.example                        # Database connection variables template
└── README.md
```

---

## Setup & Execution

1. **Database Setup:** Create `freight_optimizer_db` in PostgreSQL 14, enable PostGIS (`CREATE EXTENSION postgis;`), and execute `sql/schema.sql`.
2. **Environment Variables:** Copy `.env.example` to `.env` and populate `DB_USER`, `DB_PASS`, `DB_HOST`, `DB_PORT`, and `DB_NAME=freight_optimizer_db`.
3. **Run ETL & Routing Simulation:**
   ```bash
   conda activate gis
   pip install osmnx networkx scikit-learn geopandas sqlalchemy psycopg[binary] geoalchemy2
   python src/01_load_locations.py
   python src/02_route_simulator.py
   ```
4. **Open Power BI:** Open `dashboard/Winnipeg_Freight_Hub_Optimizer.pbix` and click **Refresh** to load the latest warehouse simulation metrics.
