-- 1. Dimension Table: Candidate Distribution Hubs (Winnipeg Metro & Highway Corridors)
CREATE TABLE IF NOT EXISTS dim_hubs (
    hub_id VARCHAR(15) PRIMARY KEY,
    hub_name VARCHAR(100) NOT NULL,
    corridor VARCHAR(100),
    monthly_lease_cad NUMERIC(10, 2),
    geom GEOMETRY(Point, 4326)
);

CREATE INDEX IF NOT EXISTS idx_dim_hubs_geom ON dim_hubs USING GIST (geom);

-- 2. Dimension Table: Regional Customer / Ag-Depot Delivery Stops
CREATE TABLE IF NOT EXISTS dim_destinations (
    dest_id VARCHAR(15) PRIMARY KEY,
    dest_name VARCHAR(100) NOT NULL,
    region VARCHAR(50),
    weekly_shipments INT,
    spring_restricted_access BOOLEAN DEFAULT FALSE, -- True if secondary road faces spring weight limits
    geom GEOMETRY(Point, 4326)
);

CREATE INDEX IF NOT EXISTS idx_dim_dest_geom ON dim_destinations USING GIST (geom);

-- 3. Fact Table: Calculated Truck Routes (Normal vs. Spring Thaw Detour Scenarios)
CREATE TABLE IF NOT EXISTS fact_route_simulations (
    route_id SERIAL PRIMARY KEY,
    hub_id VARCHAR(15) REFERENCES dim_hubs(hub_id) ON DELETE CASCADE,
    dest_id VARCHAR(15) REFERENCES dim_destinations(dest_id) ON DELETE CASCADE,
    season_mode VARCHAR(25) NOT NULL, -- 'Normal' or 'Spring Restriction'
    distance_km NUMERIC(8, 2),
    drive_time_mins NUMERIC(8, 1),
    fuel_cost_cad NUMERIC(8, 2),
    route_geom GEOMETRY(LineString, 4326),
    UNIQUE(hub_id, dest_id, season_mode)
);

CREATE INDEX IF NOT EXISTS idx_fact_routes_geom ON fact_route_simulations USING GIST (route_geom);

-- 4. Analytical View: Hub Cost, Detour Penalty & SLA Coverage for Power BI
CREATE OR REPLACE VIEW vw_hub_route_analytics AS
WITH normal_baseline AS (
    SELECT 
        hub_id,
        dest_id,
        distance_km AS base_distance_km,
        drive_time_mins AS base_time_mins,
        fuel_cost_cad AS base_fuel_cad
    FROM fact_route_simulations
    WHERE season_mode = 'Normal'
)
SELECT 
    r.route_id,
    r.hub_id,
    h.hub_name,
    h.corridor,
    h.monthly_lease_cad,
    r.dest_id,
    d.dest_name,
    d.region,
    d.weekly_shipments,
    d.spring_restricted_access,
    r.season_mode,
    r.distance_km,
    r.drive_time_mins,
    r.fuel_cost_cad,
    -- Extra km, minutes, and CAD cost incurred compared to Normal season
    ROUND(r.distance_km - nb.base_distance_km, 2) AS detour_extra_km,
    ROUND(r.drive_time_mins - nb.base_time_mins, 1) AS detour_extra_mins,
    ROUND(r.fuel_cost_cad - nb.base_fuel_cad, 2) AS detour_extra_cost_cad,
    -- Weekly fleet fuel spend based on shipment frequency (round-trip = 2x one-way)
    ROUND(r.fuel_cost_cad * 2 * d.weekly_shipments, 2) AS weekly_roundtrip_fuel_cad,
    -- Service Level Agreement (SLA) Flag: Can truck reach destination within 60 minutes?
    CASE WHEN r.drive_time_mins <= 60.0 THEN 'Within 60m SLA' ELSE 'Over 60m SLA' END AS sla_status
FROM fact_route_simulations r
JOIN dim_hubs h ON r.hub_id = h.hub_id
JOIN dim_destinations d ON r.dest_id = d.dest_id
JOIN normal_baseline nb ON r.hub_id = nb.hub_id AND r.dest_id = nb.dest_id;
