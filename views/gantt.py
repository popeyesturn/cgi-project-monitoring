"""Gantt Chart — visualisasi timeline aktivitas proyek (PRD: Gantt Chart Visualization)."""

from datetime import timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

import database as db
from ui import STATUS_COLORS, badge, fmt_date, page_header, select_project

page_header("Gantt Chart", "Visual timeline of project activities, durations, dependencies, and progress.")

project = select_project()
if project is None:
    st.stop()

today = db.today()
acts = db.get_project_activities(project["id"], today)

default_view = st.session_state.get("pref_gantt_view", "Planned (baseline)")
views = ["Planned (baseline)", "Forecast (based on actual progress)"]
c1, c2 = st.columns([2, 1])
view = c1.radio("Timeline", views, index=views.index(default_view), horizontal=True)
phases = c2.multiselect("Phase", ["Pre-Project", "Project", "Post-Project"],
                        default=["Pre-Project", "Project", "Post-Project"])

data = acts[acts["phase"].isin(phases)].copy()
if data.empty:
    st.info("Select at least one phase.")
    st.stop()

if view.startswith("Planned"):
    data["Start"] = data["planned_start"]
    data["Finish"] = data["planned_finish"]
else:
    data["Start"] = data["forecast_start"]
    data["Finish"] = data["forecast_finish"]

# Plotly memakai tanggal akhir eksklusif -> +1 hari agar aktivitas 1 hari tetap terlihat 1 kotak penuh
data["StartTS"] = pd.to_datetime(data["Start"])
data["EndTS"] = pd.to_datetime(data["Finish"]) + timedelta(days=1)
data["Activity"] = data.apply(
    lambda r: f"{r['seq']:02d}. {r['name'][:45]}{'…' if len(r['name']) > 45 else ''}", axis=1
)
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
    category_orders={"Activity": data["Activity"].tolist()},
    hover_data={
        "StartTS": False, "EndTS": False, "Activity": False,
        "stage": True, "assignee": True, "duration_days": True, "predecessors": True,
        "status": True, "Planned": True, "Actual": True,
    },
    labels={"stage": "Stage", "assignee": "Assigned to", "duration_days": "Duration (days)",
            "predecessors": "Predecessor", "status": "Status"},
)
fig.update_yaxes(autorange="reversed", title=None)
fig.update_xaxes(title=None, dtick=7 * 24 * 60 * 60 * 1000, tickformat="%d %b")

# Garis "hari ini"
today_str = today.isoformat()
fig.add_shape(type="line", x0=today_str, x1=today_str, y0=0, y1=1, yref="paper",
              line=dict(color="#dc2626", width=2, dash="dot"))
fig.add_annotation(x=today_str, y=1.02, yref="paper", text="Today", showarrow=False,
                   font=dict(color="#dc2626"))

fig.update_layout(height=max(400, 26 * len(data) + 140), margin=dict(l=10, r=10, t=40, b=10),
                  legend_title_text="Schedule", bargap=0.25)
st.plotly_chart(fig)

c1, c2, c3 = st.columns(3)
c1.metric("Planned finish", fmt_date(project["planned_finish_date"]))
forecast_finish = acts["forecast_finish"].max()
delay = (forecast_finish - project["planned_finish_date"]).days
c2.metric("Forecast finish", fmt_date(forecast_finish),
          delta=f"+{delay} days" if delay > 0 else None, delta_color="inverse")
c3.metric("Total duration (planned)", f"{(project['planned_finish_date'] - project['start_date']).days + 1} days")

st.caption(
    "**Planned (baseline)** = schedule generated from the SOP when the project was created. "
    "**Forecast** = recalculated from actual start/finish dates, so delays push the following activities "
    "(finish-to-start). Hover over a bar to see its details."
)

with st.expander("Activity table"):
    table = data[["seq", "name", "duration_days", "predecessors", "planned_start", "planned_finish",
                  "forecast_start", "forecast_finish", "status", "flag"]].copy()
    table["flag"] = table["flag"].apply(badge)
    st.dataframe(table.rename(columns={
        "seq": "No", "name": "Activity", "duration_days": "Duration", "predecessors": "Predecessor",
        "planned_start": "Planned Start", "planned_finish": "Planned Finish",
        "forecast_start": "Forecast Start", "forecast_finish": "Forecast Finish",
        "status": "Status", "flag": "Schedule",
    }), hide_index=True)
