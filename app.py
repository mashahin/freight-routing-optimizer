import os
import altair as alt
import streamlit as st
import pandas as pd
import geopandas as gpd
import folium
from streamlit_folium import st_folium
from sqlalchemy import create_engine, URL

st.set_page_config(page_title="Manitoba Freight Hub & Detour Optimizer v2.0", layout="wide")

st.markdown("""
    <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 1rem;
            max-width: 96%;
        }
    </style>
""", unsafe_allow_html=True)

# 1. Database Connection
@st.cache_resource
def get_engine():
    with open(".env") as f:
        for line in f:
            if line.strip() and not line.startswith("#") and "=" in line:
                k, v = line.strip().split("=", 1)
                os.environ[k.strip()] = v.strip().strip('"').strip("'")
    return create_engine(URL.create(
        "postgresql+psycopg",
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASS"),
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT")),
        database=os.getenv("DB_NAME"),
    ))

engine = get_engine()

# 2. Load Spatial & Analytical Data from PostGIS
@st.cache_data
def load_freight_data():
    df_hubs = pd.read_sql("SELECT * FROM dim_hubs ORDER BY hub_id", engine)
    df_dests = pd.read_sql("SELECT * FROM dim_destinations ORDER BY dest_id", engine)
    df_vrp = pd.read_sql("SELECT * FROM fact_vrp_savings", engine)

    sql_routes = """
    SELECT 
        v.*,
        r.route_geom AS geom
    FROM vw_hub_route_analytics v
    JOIN fact_route_simulations r ON v.route_id = r.route_id;
    """
    gdf_routes = gpd.read_postgis(sql_routes, engine, geom_col="geom")
    gdf_iso = gpd.read_postgis("SELECT * FROM dim_isochrones", engine, geom_col="geom")
    return df_hubs, df_dests, df_vrp, gdf_routes, gdf_iso

df_hubs, df_dests, df_vrp, gdf_routes, gdf_iso = load_freight_data()

# 3. Sidebar: Interactive Dispatch & Site-Selection Controls
st.sidebar.header("Network & Season Controls")
selected_hub_name = st.sidebar.selectbox(
    "Candidate Winnipeg Distribution Hub",
    options=df_hubs["hub_name"].tolist(),
    index=0
)
selected_season = st.sidebar.radio(
    "Highway Operating Regime",
    options=["Normal", "Spring Restriction"],
    index=0,
    help="Spring Restriction enforces Manitoba March–May secondary PR road weight limits."
)

st.sidebar.markdown("---")
st.sidebar.subheader("Map Layers")
show_routes = st.sidebar.checkbox("Simulated Highway Routes (15 Stops)", value=True)
show_iso = st.sidebar.checkbox("60-Minute Drive-Time Isochrone", value=True)
show_stops = st.sidebar.checkbox("Regional Customer Depots", value=True)

# 4. Filter Active Hub & Season Metrics
hub_row = df_hubs[df_hubs["hub_name"] == selected_hub_name].iloc[0]
hub_id = hub_row["hub_id"]

active_routes = gdf_routes[
    (gdf_routes["hub_id"] == hub_id) & (gdf_routes["season_mode"] == selected_season)
].copy().sort_values("detour_extra_mins", ascending=False)

annual_lease = float(hub_row["monthly_lease_cad"]) * 12
annual_op_cost = float(active_routes["weekly_roundtrip_op_cad"].sum()) * 52
total_annual_cost = annual_lease + annual_op_cost

spring_penalty = 0.0
if selected_season == "Spring Restriction":
    spring_penalty = float((active_routes["detour_extra_cost_cad"] * 2 * active_routes["weekly_shipments"]).sum()) * 10

total_shipments = active_routes["weekly_shipments"].sum()
sla_shipments = active_routes[active_routes["sla_status"] == "Within 60m SLA"]["weekly_shipments"].sum()
sla_pct = round((sla_shipments / total_shipments) * 100, 1) if total_shipments > 0 else 0.0

vrp_row = df_vrp[df_vrp["hub_id"] == hub_id].iloc[0]
vrp_savings = float(vrp_row["annual_vrp_savings_cad"]) / 4.0
if selected_season == "Spring Restriction":
    vrp_savings *= 1.18

# 5. Header & Executive KPI Banner
st.title("Manitoba Cold-Chain & Agricultural Freight Optimizer (v2.0)")
st.markdown(f"**Active Hub:** {selected_hub_name} (`{hub_row['corridor']}`) • **Regime:** `{selected_season}`")

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Annual Landed Cost", f"${total_annual_cost:,.0f} CAD", f"Lease: ${annual_lease:,.0f}/yr")
k2.metric("Annual Fleet Op Cost", f"${annual_op_cost:,.0f} CAD", "Fuel + Maint + Driver Labor")
k3.metric("10-Wk Spring Thaw Penalty", f"${spring_penalty:,.0f} CAD", "March–May PR Detours" if selected_season == "Spring Restriction" else "Baseline Regime")
k4.metric("60-Min SLA Coverage", f"{sla_pct}%", f"{int(sla_shipments)}/{int(total_shipments)} weekly loads")
k5.metric("OR-Tools Milk-Run Savings", f"${vrp_savings:,.0f}/yr", f"-{vrp_row['distance_savings_pct']}% loop mileage")

# 6. Two-Column Layout: Multi-Layer Highway Map (Left) + Hub Cost Comparison (Right)
col_map, col_chart = st.columns([1.3, 1])

with col_map:
    st.subheader("Highway Routing & 60-Min Isochrone Map")
    host = ".".join(["server", "arcgisonline", "com"])
    path = "/".join(["ArcGIS", "rest", "services", "World_Street_Map", "MapServer", "tile", "{z}", "{y}", "{x}"])
    m = folium.Map(location=[49.851, -97.432], zoom_start=8, scrollWheelZoom=False, tiles=f"https://{host}/{path}", attr="Tiles &copy; Esri")

    # Layer 1: 60-Minute Isochrone Polygon
    if show_iso:
        active_iso = gdf_iso[(gdf_iso["hub_id"] == hub_id) & (gdf_iso["season_mode"] == selected_season)]
        if len(active_iso) > 0:
            iso_color = "#1E88E5" if selected_season == "Normal" else "#E53935"
            folium.GeoJson(
                active_iso[["hub_id", "hub_name", "season_mode", "geom"]].to_json(),
                style_function=lambda f, c=iso_color: {"fillColor": c, "color": c, "weight": 2, "fillOpacity": 0.18},
                tooltip=f"60-Min Drive-Time Zone ({selected_season})"
            ).add_to(m)

    # Layer 2: Simulated Highway Routes (Draw Over-60m first so Within-60m Green routes render on top)
    if show_routes and len(active_routes) > 0:
        route_cols = ["dest_name", "distance_km", "drive_time_mins", "detour_extra_mins", "sla_status", "geom"]
        routes_sorted = active_routes[route_cols].sort_values(
            by="sla_status",
            key=lambda s: s == "Within 60m SLA"  # False (Over 60m) draws first, True (Within 60m) draws last on top
        )
        folium.GeoJson(
            routes_sorted.to_json(),
            style_function=lambda f: {
                "color": "#2E7D32" if f["properties"]["sla_status"] == "Within 60m SLA" else "#D84315",
                "weight": 4.0 if f["properties"]["sla_status"] == "Within 60m SLA" else 3.0,
                "opacity": 0.95 if f["properties"]["sla_status"] == "Within 60m SLA" else 0.70
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["dest_name", "distance_km", "drive_time_mins", "detour_extra_mins", "sla_status"],
                aliases=["Destination:", "Distance (km):", "Drive Time (mins):", "Detour Delay (mins):", "SLA Status:"]
            )
        ).add_to(m)

    # Layer 3: Selected Hub + 15 Regional Depots
    folium.Marker(
        [hub_row["lat"], hub_row["lon"]],
        tooltip=f"HUB: {selected_hub_name}",
        icon=folium.Icon(color="black", icon="warehouse", prefix="fa")
    ).add_to(m)

    if show_stops:
        for _, r in active_routes.iterrows():
            d_info = df_dests[df_dests["dest_id"] == r["dest_id"]].iloc[0]
            pin_color = "green" if r["sla_status"] == "Within 60m SLA" else "red"
            folium.CircleMarker(
                [d_info["lat"], d_info["lon"]],
                radius=5 + (r["weekly_shipments"] * 0.35),
                color=pin_color,
                fill=True,
                fill_opacity=0.85,
                tooltip=f"{r['dest_name']} | {r['drive_time_mins']} mins | {r['weekly_shipments']} loads/wk"
            ).add_to(m)

    st_folium(m, width=700, height=500, returned_objects=[])

with col_chart:
    st.subheader(f"Hub Cost Comparison — {selected_season}")
    summary_rows = []
    for _, h in df_hubs.iterrows():
        sub = gdf_routes[(gdf_routes["hub_id"] == h["hub_id"]) & (gdf_routes["season_mode"] == selected_season)]
        op_yr = float(sub["weekly_roundtrip_op_cad"].sum()) * 52
        lease_yr = float(h["monthly_lease_cad"]) * 12
        summary_rows.append({"Candidate Hub": h["hub_name"], "Cost Component": "1. Fleet Op Cost", "Annual Cost (CAD)": round(op_yr, 0)})
        summary_rows.append({"Candidate Hub": h["hub_name"], "Cost Component": "2. Annual Lease", "Annual Cost (CAD)": round(lease_yr, 0)})

    df_comp_chart = pd.DataFrame(summary_rows)

    chart = (
        alt.Chart(df_comp_chart)
        .mark_bar(size=45)
        .encode(
            x=alt.X(
                "Candidate Hub:N",
                title=None,
                axis=alt.Axis(labelAngle=0, labelLimit=105, labelOverlap=False)
            ),
            y=alt.Y("Annual Cost (CAD):Q", title="Annual Cost (CAD)", axis=alt.Axis(format="$,.0f")),
            color=alt.Color(
                "Cost Component:N",
                scale=alt.Scale(domain=["1. Fleet Op Cost", "2. Annual Lease"], range=["#1E88E5", "#FFA726"]),
                legend=alt.Legend(orient="top", title=None)
            ),
            order=alt.Order("Cost Component:N", sort="ascending"),
            tooltip=["Candidate Hub", "Cost Component", alt.Tooltip("Annual Cost (CAD):Q", format="$,.0f")]
        )
        .properties(height=500)
    )
    st.altair_chart(chart, width="stretch")

# 7. Dispatch & Detour Manifest Table
st.subheader(f"Route & Spring Detour Dispatch Manifest — {selected_hub_name} ({selected_season})")
manifest_cols = [
    "dest_name", "region", "weekly_shipments", "distance_km", "drive_time_mins",
    "detour_extra_km", "detour_extra_mins", "fuel_cost_cad", "driver_labor_cad",
    "weekly_roundtrip_op_cad", "sla_status"
]
st.dataframe(active_routes[manifest_cols], width="stretch", hide_index=True)
