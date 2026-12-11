-- (freight_optimizer_db): add Driver Labor ($38.00/hr) and Truck Maintenance ($0.45/km) alongside diesel ($0.92/km) so your cost model reflects true total commercial fleet operating cost
DROP VIEW IF EXISTS vw_hub_route_analytics;

CREATE VIEW vw_hub_route_analytics AS
WITH normal_baseline AS (
    SELECT 
        hub_id,
        dest_id,
        distance_km AS base_distance_km,
        drive_time_mins AS base_time_mins,
        fuel_cost_cad AS base_fuel_cad,
        ROUND((fuel_cost_cad + (distance_km * 0.45) + ((drive_time_mins / 60.0) * 38.00)), 2) AS base_total_trip_cad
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
    ROUND(r.distance_km * 0.45, 2) AS maintenance_cost_cad,
    ROUND((r.drive_time_mins / 60.0) * 38.00, 2) AS driver_labor_cad,
    ROUND(r.fuel_cost_cad + (r.distance_km * 0.45) + ((r.drive_time_mins / 60.0) * 38.00), 2) AS total_oneway_op_cad,
    ROUND(r.distance_km - nb.base_distance_km, 2) AS detour_extra_km,
    ROUND(r.drive_time_mins - nb.base_time_mins, 1) AS detour_extra_mins,
    ROUND((r.fuel_cost_cad + (r.distance_km * 0.45) + ((r.drive_time_mins / 60.0) * 38.00)) - nb.base_total_trip_cad, 2) AS detour_extra_cost_cad,
    ROUND(r.fuel_cost_cad * 2 * d.weekly_shipments, 2) AS weekly_roundtrip_fuel_cad,
    ROUND((r.fuel_cost_cad + (r.distance_km * 0.45) + ((r.drive_time_mins / 60.0) * 38.00)) * 2 * d.weekly_shipments, 2) AS weekly_roundtrip_op_cad,
    CASE WHEN r.drive_time_mins <= 60.0 THEN 'Within 60m SLA' ELSE 'Over 60m SLA' END AS sla_status
FROM fact_route_simulations r
JOIN dim_hubs h ON r.hub_id = h.hub_id
JOIN dim_destinations d ON r.dest_id = d.dest_id
JOIN normal_baseline nb ON r.hub_id = nb.hub_id AND r.dest_id = nb.dest_id;