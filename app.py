import sqlite3
import time
import random
from datetime import datetime

import numpy as np
import pandas as pd
import streamlit as st


st.set_page_config(page_title="CHRIST ShuttleSense", page_icon="🚌", layout="wide")

CAPACITY = 50
DB_NAME = "shuttle.db"
TABLES = ["buses", "bus_log", "alerts", "feedback"]


NAVY = "#12285a"
GOLD = "#c9a227"
GREEN = "#1f9d6b"
AMBER = "#e0a100"
RED = "#d64550"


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


st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
.stApp h1, .stApp h2, .stApp h3, .hero, .kpi, .buscard, .nextbus { font-family: 'Plus Jakarta Sans', sans-serif; }
.block-container { padding-top: 1.6rem; max-width: 1300px; }

.hero { background: #12285a; border-bottom: 5px solid #c9a227; border-radius: 16px;
        padding: 26px 30px; color: #ffffff; margin-bottom: 18px; }
.hero .title { font-size: 2.1rem; font-weight: 800; line-height: 1.2; }
.hero .sub { font-size: 1rem; opacity: 0.85; margin-top: 4px; }
.pill { display: inline-block; background: rgba(255,255,255,0.15); padding: 4px 13px;
        border-radius: 999px; font-size: 0.82rem; margin: 14px 8px 0 0; }
.pill-live { background: #c9a227; color: #12285a; font-weight: 700; }

.kpi { background: #ffffff; border-radius: 12px; padding: 14px 18px; color: #1d2433;
       box-shadow: 0 1px 5px rgba(18,40,90,0.15); }
.kpi .label { font-size: 0.85rem; color: #5b6577; }
.kpi .value { font-size: 1.9rem; font-weight: 800; line-height: 1.25; }
.kpi .note { font-size: 0.78rem; color: #5b6577; }

.buscard { background: #ffffff; border-radius: 12px; padding: 14px 16px; margin-bottom: 12px;
           color: #1d2433; box-shadow: 0 1px 5px rgba(18,40,90,0.15); }
.buscard .busno { font-weight: 700; font-size: 1.05rem; }
.buscard .meta { font-size: 0.85rem; color: #5b6577; margin-top: 4px; }
.bar { background: #e6e9f0; border-radius: 999px; height: 9px; margin: 10px 0 6px 0; overflow: hidden; }
.fill { height: 9px; border-radius: 999px; }
.chip { float: right; font-size: 0.75rem; font-weight: 700; padding: 3px 10px; border-radius: 999px; }
.chip-ok { background: #dff5ec; color: #0f6b49; }
.chip-late { background: #fde3e5; color: #9b2330; }

.nextbus { background: #12285a; color: #ffffff; border-radius: 14px; padding: 18px 22px; margin: 12px 0; }
.nextbus .meta { font-size: 0.9rem; opacity: 0.85; }
.nextbus .eta { font-size: 2.4rem; font-weight: 800; color: #c9a227; line-height: 1.2; }

.stTabs [data-baseweb="tab-list"] { gap: 6px; }
.stTabs [data-baseweb="tab"] { padding: 8px 18px; font-weight: 600; }
</style>
""", unsafe_allow_html=True)


def db_run(sql, params=()):
    """Runs one INSERT / UPDATE / DELETE statement."""
    conn = sqlite3.connect(DB_NAME)
    conn.execute(sql, params)
    conn.commit()
    conn.close()


def db_read(sql, params=()):
    """Runs a SELECT statement and returns the result as a DataFrame."""
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return df


def init_db():
    """Creates the tables (only if they do not exist) and adds the buses."""
    conn = sqlite3.connect(DB_NAME)
    conn.execute("""CREATE TABLE IF NOT EXISTS buses (
                        bus_no TEXT PRIMARY KEY,
                        route TEXT,
                        km REAL,
                        speed INTEGER,
                        occupancy INTEGER,
                        delay INTEGER,
                        updated_at TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS bus_log (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        tick INTEGER,
                        logged_at TEXT,
                        bus_no TEXT,
                        route TEXT,
                        lat REAL,
                        lon REAL,
                        occupancy_pct INTEGER,
                        delay INTEGER)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS alerts (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        logged_at TEXT,
                        bus_no TEXT,
                        alert_type TEXT,
                        message TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS feedback (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        created_at TEXT,
                        bus_no TEXT,
                        rating INTEGER,
                        comment TEXT)""")
    count = conn.execute("SELECT COUNT(*) FROM buses").fetchone()[0]
    conn.commit()
    conn.close()

    if count == 0:
        seed_buses()
        move_buses()


def seed_buses():
    """Creates 2 buses on every route and saves them in the database."""
    random.seed(7)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(DB_NAME)
    n = 1
    for route, stops in ROUTES.items():
        total = stop_distances(stops)[-1]
        for k in range(2):
            conn.execute("INSERT INTO buses VALUES (?, ?, ?, ?, ?, ?, ?)",
                         ("KA-01-B" + str(100 + n), route, total * k * 0.5,
                          random.randint(22, 35), random.randint(10, 45),
                          random.randint(0, 8), now))
            n += 1
    conn.commit()
    conn.close()


def reset_simulation():
    """Clears the simulation tables (feedback is kept) and starts again."""
    conn = sqlite3.connect(DB_NAME)
    conn.execute("DELETE FROM buses")
    conn.execute("DELETE FROM bus_log")
    conn.execute("DELETE FROM alerts")
    conn.commit()
    conn.close()
    seed_buses()
    move_buses()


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


def move_buses(crowd_limit=85, delay_limit=10):
    """One tick = 2 minutes of simulated time. Everything is saved in the database."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = sqlite3.connect(DB_NAME)
    tick = conn.execute("SELECT COALESCE(MAX(tick), 0) FROM bus_log").fetchone()[0] + 1
    buses = conn.execute("SELECT bus_no, route, km, speed, occupancy, delay FROM buses").fetchall()

    for bus_no, route, km, speed, occ, delay in buses:
        stops = ROUTES[route]
        total = stop_distances(stops)[-1]
        km = km + speed / 60 * 2
        if km >= total:
            km = 0
            occ = random.randint(5, 20)
        occ = int(np.clip(occ + random.randint(-4, 6), 3, CAPACITY))
        delay = int(np.clip(delay + random.choice([-1, 0, 0, 1]), 0, 20))
        pct = round(occ / CAPACITY * 100)
        lat, lon = position_on_route(stops, km)


        conn.execute("UPDATE buses SET km=?, occupancy=?, delay=?, updated_at=? WHERE bus_no=?",
                     (km, occ, delay, now, bus_no))

        conn.execute("INSERT INTO bus_log (tick, logged_at, bus_no, route, lat, lon, occupancy_pct, delay) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     (tick, now, bus_no, route, lat, lon, pct, delay))

        if pct >= crowd_limit:
            conn.execute("INSERT INTO alerts (logged_at, bus_no, alert_type, message) VALUES (?, ?, ?, ?)",
                         (now, bus_no, "Crowding", bus_no + " is " + str(pct) + "% full"))
        if delay >= delay_limit:
            conn.execute("INSERT INTO alerts (logged_at, bus_no, alert_type, message) VALUES (?, ?, ?, ?)",
                         (now, bus_no, "Delay", bus_no + " is delayed by " + str(delay) + " min"))


    conn.execute("DELETE FROM bus_log WHERE tick <= ?", (tick - 100,))
    conn.execute("DELETE FROM alerts WHERE id NOT IN (SELECT id FROM alerts ORDER BY id DESC LIMIT 200)")
    conn.commit()
    conn.close()


def bus_table(delay_limit):
    """Reads the buses from the database and builds a DataFrame with their status."""
    buses = db_read("SELECT * FROM buses ORDER BY bus_no")
    rows = []
    for _, b in buses.iterrows():
        stops = ROUTES[b["route"]]
        cum = stop_distances(stops)
        lat, lon = position_on_route(stops, b["km"])
        next_stop = stops[-1][0]
        for i in range(len(stops)):
            if cum[i] > b["km"]:
                next_stop = stops[i][0]
                break
        occ = int(b["occupancy"])
        delay = int(b["delay"])
        rows.append({
            "Bus": b["bus_no"], "Route": b["route"], "Next Stop": next_stop,
            "Occupancy %": round(occ / CAPACITY * 100), "Seats left": CAPACITY - occ,
            "Delay (min)": delay, "Status": "Delayed" if delay >= delay_limit else "On time",
            "Speed (km/h)": int(b["speed"]), "lat": lat, "lon": lon,
        })
    return pd.DataFrame(rows)


def kpi_card(label, value, note, color):
    return ("<div class='kpi' style='border-left: 6px solid " + color + "'>"
            "<div class='label'>" + label + "</div>"
            "<div class='value'>" + str(value) + "</div>"
            "<div class='note'>" + note + "</div></div>")


def bus_card(row, crowd_limit):
    pct = int(row["Occupancy %"])
    if pct >= crowd_limit:
        color = RED
    elif pct >= 60:
        color = AMBER
    else:
        color = GREEN
    if row["Status"] == "Delayed":
        chip = "<span class='chip chip-late'>Delayed</span>"
    else:
        chip = "<span class='chip chip-ok'>On time</span>"
    return ("<div class='buscard'>" + chip +
            "<div class='busno'>" + row["Bus"] + "</div>"
            "<div class='meta'>Next stop: " + row["Next Stop"] + "</div>"
            "<div class='bar'><div class='fill' style='width:" + str(pct) + "%; background:" + color + "'></div></div>"
            "<div class='meta'>" + str(pct) + "% full, " + str(row["Seats left"]) + " seats left</div>"
            "<div class='meta'>" + str(row["Speed (km/h)"]) + " km/h, delay " + str(row["Delay (min)"]) + " min</div>"
            "</div>")


init_db()


st.sidebar.header("⚙️ Controls")
live = st.sidebar.checkbox("🔴 Live mode (updates every 2 sec)")
crowd_limit = st.sidebar.slider("Crowding alert above (%)", 60, 100, 85)
delay_limit = st.sidebar.slider("Delay alert above (min)", 5, 20, 10)

if st.sidebar.button("⏭️ Advance 1 tick (2 min)"):
    move_buses(crowd_limit, delay_limit)
if st.sidebar.button("🔄 Reset simulation"):
    reset_simulation()

st.sidebar.caption("Every tick writes new rows to the SQLite database (" + DB_NAME + ") "
                   "and every screen reads its data back from it.")

table = bus_table(delay_limit)


tick_no = int(db_read("SELECT COALESCE(MAX(tick), 0) AS t FROM bus_log")["t"][0])
last_update = str(db_read("SELECT MAX(updated_at) AS u FROM buses")["u"][0])

if live:
    live_pill = "<span class='pill pill-live'>● Live mode on</span>"
else:
    live_pill = "<span class='pill'>Paused</span>"

st.markdown("<div class='hero'>"
            "<div class='title'>🚌 CHRIST ShuttleSense</div>"
            "<div class='sub'>Live inter-campus shuttle tracker with wait-time estimates and crowding alerts</div>"
            + live_pill +
            "<span class='pill'>Database: " + DB_NAME + "</span>"
            "<span class='pill'>Tick " + str(tick_no) + "</span>"
            "<span class='pill'>Last update " + last_update[11:] + "</span>"
            "</div>", unsafe_allow_html=True)


delayed_count = int((table["Delay (min)"] >= delay_limit).sum())
crowded_count = int((table["Occupancy %"] >= crowd_limit).sum())

c1, c2, c3, c4 = st.columns(4)
c1.markdown(kpi_card("Buses running", len(table), "across " + str(len(ROUTES)) + " routes", NAVY),
            unsafe_allow_html=True)
c2.markdown(kpi_card("Average occupancy", str(round(table["Occupancy %"].mean())) + "%",
                     "capacity " + str(CAPACITY) + " per bus", GREEN),
            unsafe_allow_html=True)
c3.markdown(kpi_card("Delayed buses", delayed_count, "delay of " + str(delay_limit) + " min or more", AMBER),
            unsafe_allow_html=True)
c4.markdown(kpi_card("Crowded buses", crowded_count, str(crowd_limit) + "% full or more", RED),
            unsafe_allow_html=True)

st.write("")
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    ["🗺️ Live Map", "🕒 Plan My Trip", "📈 Analytics", "🚨 Alerts", "💬 Feedback", "🗄️ Database"])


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
        st.info("Select at least one route to see the map.")

    if chosen:
        st.subheader("Live bus status")
        cols = st.columns(len(chosen))
        for col, r in zip(cols, chosen):
            col.markdown("**" + r + "**")
            for _, row in table[table["Route"] == r].iterrows():
                col.markdown(bus_card(row, crowd_limit), unsafe_allow_html=True)

        with st.expander("Show as table"):
            st.dataframe(table[table["Route"].isin(chosen)].drop(columns=["lat", "lon"]), hide_index=True)


with tab2:
    st.subheader("When is my next bus?")
    p1, p2 = st.columns(2)
    route = p1.selectbox("Route", list(ROUTES.keys()))
    stops = ROUTES[route]
    stop_name = p2.selectbox("Your stop", [s[0] for s in stops])

    cum = stop_distances(stops)
    stop_km = cum[[s[0] for s in stops].index(stop_name)]

    route_buses = db_read("SELECT * FROM buses WHERE route = ?", (route,))
    rows = []
    for _, b in route_buses.iterrows():
        if b["km"] <= stop_km:
            eta = round((stop_km - b["km"]) / b["speed"] * 60 + b["delay"])
            rows.append({"Bus": b["bus_no"], "ETA (min)": eta,
                         "Occupancy %": round(b["occupancy"] / CAPACITY * 100),
                         "Seats left": CAPACITY - int(b["occupancy"])})
        else:
            rows.append({"Bus": b["bus_no"], "ETA (min)": None, "Occupancy %": None, "Seats left": None})

    eta_df = pd.DataFrame(rows)
    coming = eta_df.dropna()
    if coming.empty:
        st.warning("All buses have already passed this stop. Wait for the next trip.")
    else:
        best = coming.sort_values("ETA (min)").iloc[0]
        st.markdown("<div class='nextbus'>"
                    "<div class='meta'>Next bus to " + stop_name + "</div>"
                    "<div class='eta'>" + str(int(best["ETA (min)"])) + " min</div>"
                    "<div class='meta'>" + best["Bus"] + " | " + str(int(best["Seats left"])) + " seats left</div>"
                    "</div>", unsafe_allow_html=True)
        if best["Seats left"] < 8:
            st.warning("This bus is almost full. Consider the next one.")

    st.caption("All buses on this route")
    st.dataframe(eta_df, hide_index=True)


with tab3:
    left, right = st.columns(2)

    with left:
        st.subheader("Average occupancy trend")
        history = db_read("SELECT tick, AVG(occupancy_pct) AS avg_occupancy FROM bus_log "
                          "GROUP BY tick ORDER BY tick DESC LIMIT 40")
        history = history.sort_values("tick").set_index("tick")
        st.line_chart(history)
        st.caption("Read from the bus_log table (last 40 ticks).")

    with right:
        st.subheader("Average occupancy by route")
        by_route = table.groupby("Route")["Occupancy %"].mean()
        st.bar_chart(by_route)

    st.subheader("Average delay trend by route")
    delay_df = db_read("SELECT tick, route, AVG(delay) AS avg_delay FROM bus_log "
                       "WHERE tick > (SELECT MAX(tick) FROM bus_log) - 40 GROUP BY tick, route")
    if not delay_df.empty:
        delay_df["route"] = delay_df["route"].str.split(":").str[0]
        st.line_chart(delay_df.pivot(index="tick", columns="route", values="avg_delay"))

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

    st.subheader("Alert history")
    alert_df = db_read("SELECT logged_at AS Time, bus_no AS Bus, alert_type AS Type, message AS Message "
                       "FROM alerts ORDER BY id DESC LIMIT 15")
    if alert_df.empty:
        st.info("No alerts saved yet. Alerts are saved in the database whenever a limit is crossed.")
    else:
        st.dataframe(alert_df, hide_index=True)

    st.download_button("⬇️ Download current status (CSV)",
                       table.drop(columns=["lat", "lon"]).to_csv(index=False),
                       "shuttle_status.csv", "text/csv")


with tab5:
    st.subheader("Rate your ride")
    with st.form("feedback_form", clear_on_submit=True):
        f1, f2 = st.columns(2)
        fb_bus = f1.selectbox("Bus", table["Bus"].tolist())
        fb_rating = f2.slider("Rating (1 = poor, 5 = excellent)", 1, 5, 4)
        fb_comment = st.text_input("Comment (optional)")
        sent = st.form_submit_button("Submit feedback")

    if sent:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db_run("INSERT INTO feedback (created_at, bus_no, rating, comment) VALUES (?, ?, ?, ?)",
               (now, fb_bus, fb_rating, fb_comment))
        st.success("Thank you! Your feedback was saved in the database.")

    g1, g2 = st.columns(2)
    with g1:
        st.subheader("Average rating by bus")
        avg_df = db_read("SELECT bus_no AS Bus, ROUND(AVG(rating), 1) AS 'Avg rating', COUNT(*) AS Reviews "
                         "FROM feedback GROUP BY bus_no ORDER BY bus_no")
        if avg_df.empty:
            st.info("No feedback yet. Be the first to rate a bus.")
        else:
            st.dataframe(avg_df, hide_index=True)
    with g2:
        st.subheader("Recent feedback")
        recent_df = db_read("SELECT created_at AS Time, bus_no AS Bus, rating AS Rating, comment AS Comment "
                            "FROM feedback ORDER BY id DESC LIMIT 10")
        if not recent_df.empty:
            st.dataframe(recent_df, hide_index=True)


with tab6:
    st.subheader("Database overview (" + DB_NAME + ")")
    count_cols = st.columns(len(TABLES))
    for col, t in zip(count_cols, TABLES):
        n_rows = int(db_read("SELECT COUNT(*) AS n FROM " + t)["n"][0])
        col.markdown(kpi_card(t, n_rows, "rows", NAVY), unsafe_allow_html=True)
    st.caption("Turn on Live mode and watch the row counts grow: every tick adds rows to bus_log "
               "(and to alerts when a limit is crossed).")

    st.subheader("Browse a table")
    chosen_table = st.selectbox("Table", TABLES)
    st.dataframe(db_read("SELECT * FROM " + chosen_table + " ORDER BY rowid DESC LIMIT 50"), hide_index=True)

    st.subheader("Run your own SQL query")
    query = st.text_area("Only SELECT queries are allowed",
                         "SELECT route, ROUND(AVG(occupancy_pct), 1) AS avg_occupancy, MAX(delay) AS max_delay\n"
                         "FROM bus_log GROUP BY route")
    if st.button("Run query"):
        if query.strip().lower().startswith("select"):
            try:
                read_conn = sqlite3.connect("file:" + DB_NAME + "?mode=ro", uri=True)
                st.dataframe(pd.read_sql_query(query, read_conn), hide_index=True)
                read_conn.close()
            except Exception as e:
                st.error("Query failed: " + str(e))
        else:
            st.warning("Only SELECT queries are allowed here.")
    st.caption("Tip: switch off Live mode to keep the query result on screen.")

    with open(DB_NAME, "rb") as f:
        st.download_button("⬇️ Download database file", f.read(), DB_NAME)


if live:
    time.sleep(2)
    move_buses(crowd_limit, delay_limit)
    st.rerun()
