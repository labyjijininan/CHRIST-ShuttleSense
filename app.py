import time
import random

import numpy as np
import pandas as pd
import streamlit as st

# ---------------------------------------------------------
# CHRIST ShuttleSense - Live Inter-Campus Shuttle Tracker
# MCA411-2 Python Programming - CIA 3
# ---------------------------------------------------------

st.set_page_config(page_title="CHRIST ShuttleSense", page_icon="🚌", layout="wide")

CAPACITY = 50

# Each route is a list of stops: (name, latitude, longitude)
# Coordinates are approximate and used for demonstration.
ROUTES = {
    "R1: Central Campus - Kengeri": [
        ("Central Campus", 12.9345, 77.6063),
        ("Jayanagar", 12.9250, 77.5938),
        ("Banashankari", 12.9255, 77.5468),
        ("Kengeri Campus", 12.8650, 77.4380),
    ],
    "R2: Central Campus - Bannerghatta Road": [
        ("Central Campus", 12.9345, 77.6063),
        ("Jayadeva", 12.9172, 77.5993),
        ("Bannerghatta Road Campus", 12.8727, 77.5964),
    ],
    "R3: Central Campus - Yeshwanthpur": [
        ("Central Campus", 12.9345, 77.6063),
        ("Shivajinagar", 12.9857, 77.6057),
        ("Malleshwaram", 13.0035, 77.5710),
        ("Yeshwanthpur Campus", 13.0230, 77.5400),
    ],
}


# ---------------------------------------------------------
# 1. HELPER FUNCTIONS
# ---------------------------------------------------------
def distance_km(a, b):
    """Rough distance between two (lat, lon) points in km."""
    return (((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5) * 111


def stop_distances(stops):
    """Distance of every stop from the start of the route (km)."""
    result = [0.0]
    for i in range(1, len(stops)):
        d = distance_km(stops[i - 1][1:], stops[i][1:])
        result.append(result[-1] + d)
    return result


def position_on_route(stops, km):
    """Finds the latitude and longitude of a bus that has travelled 'km'."""
    cum = stop_distances(stops)
    for i in range(1, len(stops)):
        if km <= cum[i]:
            part = (km - cum[i - 1]) / (cum[i] - cum[i - 1])
            lat = stops[i - 1][1] + part * (stops[i][1] - stops[i - 1][1])
            lon = stops[i - 1][2] + part * (stops[i][2] - stops[i - 1][2])
            return lat, lon
    return stops[-1][1], stops[-1][2]


def make_buses():
    """Creates 2 buses on every route."""
    buses = []
    n = 1
    for route, stops in ROUTES.items():
        total = stop_distances(stops)[-1]
        for k in range(2):
            buses.append({
                "Bus": "KA-01-B" + str(100 + n),
                "Route": route,
                "km": total * k * 0.5,
                "speed": random.randint(22, 35),
                "Occupancy": random.randint(10, 45),
                "Delay": random.randint(0, 8),
            })
            n += 1
    return buses


def move_buses():
    """One tick = 2 minutes of simulated time."""
    for b in st.session_state.buses:
        total = stop_distances(ROUTES[b["Route"]])[-1]
        b["km"] += b["speed"] / 60 * 2
        if b["km"] >= total:          # reached the end, start again
            b["km"] = 0
            b["Occupancy"] = random.randint(5, 20)
        b["Occupancy"] = int(np.clip(b["Occupancy"] + random.randint(-4, 6), 3, CAPACITY))
        b["Delay"] = int(np.clip(b["Delay"] + random.choice([-1, 0, 0, 1]), 0, 20))

    avg = np.mean([b["Occupancy"] for b in st.session_state.buses]) / CAPACITY * 100
    st.session_state.history.append(round(avg, 1))
    st.session_state.history = st.session_state.history[-40:]   # keep last 40 points


def bus_table():
    """Builds a DataFrame with the current status of every bus."""
    rows = []
    for b in st.session_state.buses:
        stops = ROUTES[b["Route"]]
        cum = stop_distances(stops)
        lat, lon = position_on_route(stops, b["km"])
        next_stop = stops[-1][0]
        for i in range(len(stops)):
            if cum[i] > b["km"]:
                next_stop = stops[i][0]
                break
        full = round(b["Occupancy"] / CAPACITY * 100)
        status = "Delayed" if b["Delay"] >= 10 else "On time"
        rows.append({
            "Bus": b["Bus"], "Route": b["Route"], "Next Stop": next_stop,
            "Occupancy %": full, "Delay (min)": b["Delay"], "Status": status,
            "Speed (km/h)": b["speed"], "lat": lat, "lon": lon,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------
# 2. SESSION STATE (keeps data between reruns)
# ---------------------------------------------------------
if "buses" not in st.session_state:
    random.seed(7)
    st.session_state.buses = make_buses()
    st.session_state.history = []
    move_buses()

# ---------------------------------------------------------
# 3. HEADER AND SIDEBAR
# ---------------------------------------------------------
st.title("🚌 CHRIST ShuttleSense")
st.caption("Live inter-campus shuttle tracker | Wait-time estimates | Crowding alerts")

st.sidebar.header("⚙️ Controls")
if st.sidebar.button("⏭️ Advance 1 tick (2 min)"):
    move_buses()
live = st.sidebar.checkbox("🔴 Live mode (updates every 2 sec)")
if st.sidebar.button("🔄 Reset simulation"):
    random.seed(7)
    st.session_state.buses = make_buses()
    st.session_state.history = []
    move_buses()

crowd_limit = st.sidebar.slider("Crowding alert above (%)", 60, 100, 85)
delay_limit = st.sidebar.slider("Delay alert above (min)", 5, 20, 10)

table = bus_table()

# ---------------------------------------------------------
# 4. KPIs
# ---------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Buses running", len(table))
c2.metric("Average occupancy", str(round(table["Occupancy %"].mean())) + " %")
c3.metric("Delayed buses", int((table["Delay (min)"] >= delay_limit).sum()))
c4.metric("Crowded buses", int((table["Occupancy %"] >= crowd_limit).sum()))

tab1, tab2, tab3, tab4 = st.tabs(["🗺️ Live Map", "🕒 Plan My Trip", "📈 Analytics", "🚨 Alerts"])

# ---------------------------------------------------------
# TAB 1 : LIVE MAP
# ---------------------------------------------------------
with tab1:
    chosen = st.multiselect("Show routes", list(ROUTES.keys()), default=list(ROUTES.keys()))
    points = []
    for r in chosen:
        for s in ROUTES[r]:
            points.append({"lat": s[1], "lon": s[2], "color": "#888888", "size": 120})
    for _, row in table[table["Route"].isin(chosen)].iterrows():
        points.append({"lat": row["lat"], "lon": row["lon"], "color": "#e63946", "size": 250})

    if points:
        st.map(pd.DataFrame(points), latitude="lat", longitude="lon", color="color", size="size")
        st.caption("🔴 Buses  |  ⚪ Stops")
    else:
        st.info("Select at least one route.")

    st.subheader("Live bus status")
    st.dataframe(table[table["Route"].isin(chosen)].drop(columns=["lat", "lon"]), hide_index=True)

# ---------------------------------------------------------
# TAB 2 : PLAN MY TRIP
# ---------------------------------------------------------
with tab2:
    st.subheader("When is my next bus?")
    route = st.selectbox("Route", list(ROUTES.keys()))
    stops = ROUTES[route]
    stop_name = st.selectbox("Your stop", [s[0] for s in stops])

    cum = stop_distances(stops)
    stop_km = cum[[s[0] for s in stops].index(stop_name)]

    rows = []
    for b in st.session_state.buses:
        if b["Route"] == route:
            if b["km"] <= stop_km:
                eta = round((stop_km - b["km"]) / b["speed"] * 60 + b["Delay"])
                rows.append({"Bus": b["Bus"], "ETA (min)": eta,
                             "Occupancy %": round(b["Occupancy"] / CAPACITY * 100),
                             "Seats left": CAPACITY - b["Occupancy"]})
            else:
                rows.append({"Bus": b["Bus"], "ETA (min)": None, "Occupancy %": None, "Seats left": None})

    eta_df = pd.DataFrame(rows)
    st.dataframe(eta_df, hide_index=True)

    coming = eta_df.dropna()
    if coming.empty:
        st.warning("All buses have already passed this stop. Wait for the next trip.")
    else:
        best = coming.sort_values("ETA (min)").iloc[0]
        st.success("Next bus: " + best["Bus"] + " in " + str(int(best["ETA (min)"])) +
                   " min | Seats left: " + str(int(best["Seats left"])))
        if best["Seats left"] < 8:
            st.warning("This bus is almost full. Consider the next one.")

# ---------------------------------------------------------
# TAB 3 : ANALYTICS
# ---------------------------------------------------------
with tab3:
    left, right = st.columns(2)

    with left:
        st.subheader("Live average occupancy trend")
        if st.session_state.history:
            st.line_chart(pd.DataFrame({"Occupancy %": st.session_state.history}))
        st.caption("Updates with every tick of the simulation.")

    with right:
        st.subheader("Average occupancy by route")
        by_route = table.groupby("Route")["Occupancy %"].mean()
        st.bar_chart(by_route)

    st.subheader("Hourly demand pattern (typical weekday)")
    hours = list(range(6, 21))
    np.random.seed(3)
    demand = pd.DataFrame(index=[str(h) + ":00" for h in hours])
    for r in ROUTES:
        base = [30 + 55 * np.exp(-((h - 8) ** 2) / 4) + 45 * np.exp(-((h - 17) ** 2) / 4) for h in hours]
        demand[r.split(":")[0]] = [int(x + np.random.randint(-5, 6)) for x in base]
    st.line_chart(demand)
    peak = demand.sum(axis=1).idxmax()
    st.info("Peak demand is around " + peak + ". Add extra buses before this time.")
    st.caption("Hourly demand is sample data for demonstration.")

# ---------------------------------------------------------
# TAB 4 : ALERTS
# ---------------------------------------------------------
with tab4:
    st.subheader("Active alerts")
    found = False
    for _, row in table.iterrows():
        if row["Occupancy %"] >= crowd_limit:
            st.error("🚌 " + row["Bus"] + " (" + row["Route"].split(":")[0] + ") is " +
                     str(row["Occupancy %"]) + "% full.")
            found = True
        if row["Delay (min)"] >= delay_limit:
            st.warning("⏱️ " + row["Bus"] + " (" + row["Route"].split(":")[0] + ") is delayed by " +
                       str(row["Delay (min)"]) + " min.")
            found = True
    if not found:
        st.success("All buses are running normally.")

    st.download_button("⬇️ Download current status (CSV)",
                       table.drop(columns=["lat", "lon"]).to_csv(index=False),
                       "shuttle_status.csv", "text/csv")

# ---------------------------------------------------------
# 5. LIVE MODE LOOP
# ---------------------------------------------------------
if live:
    time.sleep(2)
    move_buses()
    st.rerun()
