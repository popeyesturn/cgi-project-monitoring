"""Gantt Chart — visualisasi timeline aktivitas proyek (PRD: Gantt Chart Visualization)."""

from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

import database as db
from ui import STATUS_COLORS, badge, fmt_date, page_header, select_project

DAY_MS = 24 * 60 * 60 * 1000


def month_start(d: date) -> date:
    return d.replace(day=1)


def next_month(d: date) -> date:
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1)


page_header("Gantt Chart", "Visual timeline of project activities, durations, dependencies, and progress.")

project = select_project()
if project is None:
    st.stop()

today = db.today()
acts = db.get_project_activities(project["id"], today)
multi_cycle = project["cycles"] > 1

# ---------------- Ringkasan tanggal proyek ----------------
forecast_finish = acts["forecast_finish"].max()
delay = (forecast_finish - project["planned_finish_date"]).days
m1, m2, m3, m4 = st.columns(4)
m1.metric("Project start date", fmt_date(project["start_date"]))
m2.metric("Planned finish", fmt_date(project["planned_finish_date"]))
m3.metric("Forecast finish", fmt_date(forecast_finish),
          delta=f"+{delay} days" if delay > 0 else None, delta_color="inverse")
m4.metric("Total duration (planned)",
          f"{(project['planned_finish_date'] - project['start_date']).days + 1} days",
          help="3-month contract: Project phase repeated 3×" if multi_cycle else None)

# ---------------- Pengaturan tampilan ----------------
views = ["Planned (baseline)", "Forecast (based on actual progress)"]
default_view = st.session_state.get("pref_gantt_view", views[0])
c1, c2 = st.columns([1.3, 1])
view = c1.radio("Timeline", views, index=views.index(default_view), horizontal=True)
scale = c2.radio("Scale", ["Daily", "Weekly", "Monthly"], index=1, horizontal=True)

f1, f2, f3 = st.columns(3)
phases = f1.multiselect("Phase", ["Pre-Project", "Project", "Post-Project"],
                        default=["Pre-Project", "Project", "Post-Project"])
cycles_shown = list(range(1, project["cycles"] + 1))
if multi_cycle:
    cycles_shown = f2.multiselect("Cycle (Project phase)", cycles_shown, default=cycles_shown,
                                  format_func=lambda c: f"Cycle {c}")

data = acts[acts["phase"].isin(phases)].copy()
data = data[(data["phase"] != db.REPEATED_PHASE) | (data["cycle"].isin(cycles_shown))]

if view.startswith("Planned"):
    data["Start"] = data["planned_start"]
    data["Finish"] = data["planned_finish"]
else:
    data["Start"] = data["forecast_start"]
    data["Finish"] = data["forecast_finish"]

# Rentang kalender: dari tanggal 1 bulan mulai sampai akhir bulan selesai (bulan penuh)
first_day = month_start(min(project["start_date"], acts["forecast_start"].min()))
last_day = next_month(max(project["planned_finish_date"], forecast_finish)) - timedelta(days=1)

if scale == "Daily":
    months = []
    m = first_day
    while m <= last_day:
        months.append(m)
        m = next_month(m)
    default_month = month_start(today) if month_start(today) in months else months[0]
    chosen = f3.selectbox("Month", months, index=months.index(default_month), format_func=lambda d: d.strftime("%B %Y"))
    range_start, range_end = chosen, next_month(chosen) - timedelta(days=1)
    # Hanya aktivitas yang berlangsung di bulan tersebut
    data = data[(data["Start"] <= range_end) & (data["Finish"] >= range_start)]
else:
    range_start, range_end = first_day, last_day

if data.empty:
    st.info("No activities to show for the selected filters / month.")
    st.stop()

# Plotly memakai tanggal akhir eksklusif -> +1 hari agar aktivitas 1 hari terlihat penuh 1 kotak
data["StartTS"] = pd.to_datetime(data["Start"])
data["EndTS"] = pd.to_datetime(data["Finish"]) + timedelta(days=1)


def label(r):
    name = r["name"] if len(r["name"]) <= 42 else r["name"][:42] + "…"
    tag = f" · C{r['cycle']}" if multi_cycle and r["phase"] == db.REPEATED_PHASE else ""
    return f"{r['seq']:02d}. {name}{tag}"


data["Activity"] = data.apply(label, axis=1)
data["Schedule"] = data["flag"]
data["Planned"] = data.apply(lambda r: f"{fmt_date(r['planned_start'])} – {fmt_date(r['planned_finish'])}", axis=1)
data["Actual"] = data.apply(
    lambda r: f"{fmt_date(r['actual_start'])} – {fmt_date(r['actual_finish'])}" if r["actual_start"] else "-", axis=1
)

fig = px.timeline(
    data,
    x_start="StartTS",
    x_end="EndTS",
    y="Activity",
    color="Schedule",
    color_discrete_map=STATUS_COLORS,
    category_orders={"Activity": data["Activity"].tolist(),
                     "Schedule": ["Completed", "Completed Late", "On Track", "At Risk", "Delayed"]},
    hover_data={
        "StartTS": False, "EndTS": False, "Activity": False,
        "stage": True, "cycle": multi_cycle, "assignee": True, "duration_days": True, "predecessors": True,
        "status": True, "Planned": True, "Actual": True,
    },
    labels={"stage": "Stage", "cycle": "Cycle", "assignee": "Assigned to", "duration_days": "Duration (days)",
            "predecessors": "Predecessor", "status": "Status"},
)
fig.update_yaxes(autorange="reversed", title=None)

x_range = [range_start.isoformat(), (range_end + timedelta(days=1)).isoformat()]
if scale == "Daily":
    # Setiap tanggal dalam 1 bulan ditampilkan + hari (Mon, Tue, ...); Sabtu & Minggu diberi warna abu-abu
    fig.update_xaxes(range=x_range, dtick=DAY_MS, tick0=range_start.isoformat(), tickformat="%d<br>%a",
                     title=range_start.strftime("%B %Y"))
    d = range_start
    while d <= range_end:
        if d.weekday() >= 5:
            fig.add_vrect(x0=d.isoformat(), x1=(d + timedelta(days=1)).isoformat(),
                          fillcolor="#94a3b8", opacity=0.12, line_width=0, layer="below")
        d += timedelta(days=1)
elif scale == "Weekly":
    first_monday = range_start - timedelta(days=range_start.weekday())
    fig.update_xaxes(range=x_range, dtick=7 * DAY_MS, tick0=first_monday.isoformat(), tickformat="%d %b",
                     title="Week starting (Monday)")
else:
    fig.update_xaxes(range=x_range, dtick="M1", tick0=range_start.isoformat(), tickformat="%B %Y",
                     ticklabelmode="period", title=None)
    m = next_month(range_start)
    while m <= range_end:
        fig.add_vline(x=m.isoformat(), line_width=1, line_color="#cbd5e1")
        m = next_month(m)

fig.update_xaxes(side="top", showgrid=True, gridcolor="#e2e8f0")


def marker(day: date, text: str, color: str):
    if range_start <= day <= range_end + timedelta(days=1):
        fig.add_shape(type="line", x0=day.isoformat(), x1=day.isoformat(), y0=0, y1=1, yref="paper",
                      line=dict(color=color, width=2, dash="dot"))
        fig.add_annotation(x=day.isoformat(), y=0, yref="paper", yanchor="bottom", xanchor="left", xshift=3,
                           text=text, showarrow=False, font=dict(color=color, size=11),
                           bgcolor="rgba(255,255,255,0.85)")


marker(project["start_date"], "Project start", "#16a34a")
marker(today, "Today", "#dc2626")

fig.update_layout(height=max(420, 26 * len(data) + 180), margin=dict(l=10, r=10, t=70, b=60),
                  legend_title_text="Schedule", legend=dict(orientation="h", y=-0.01, yanchor="top"),
                  bargap=0.25)
st.plotly_chart(fig)

st.caption(
    "**Planned (baseline)** = schedule generated from the SOP when the project was created. "
    "**Forecast** = recalculated from actual start/finish dates, so delays push the following activities "
    "(finish-to-start). **Daily** shows every date of the selected month (weekends shaded), "
    "**Weekly** marks every Monday, **Monthly** shows whole calendar months. Hover over a bar for details."
)

with st.expander("Activity table"):
    table = data[["seq", "cycle", "name", "duration_days", "predecessors", "planned_start", "planned_finish",
                  "forecast_start", "forecast_finish", "status", "flag"]].copy()
    table["flag"] = table["flag"].apply(badge)
    st.dataframe(table.rename(columns={
        "seq": "No", "cycle": "Cycle", "name": "Activity", "duration_days": "Duration",
        "predecessors": "Predecessor", "planned_start": "Planned Start", "planned_finish": "Planned Finish",
        "forecast_start": "Forecast Start", "forecast_finish": "Forecast Finish",
        "status": "Status", "flag": "Schedule",
    }), hide_index=True)
