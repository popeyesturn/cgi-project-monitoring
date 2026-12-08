"""Gantt Chart — visualisasi timeline aktivitas proyek (PRD: Gantt Chart Visualization)."""

from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import database as db
from ui import (BAR_COLORS, BORDER, MUTED, PHASE_TITLES, PLUM, PURPLE, SOFT, TEXT, actual_range, card, days, esc, fmt_date,
                html, page_header, pill, select_project, stage_header, stat_card)

DAY_MS = 24 * 60 * 60 * 1000
STATUS_ORDER = ["Completed", "In Progress", "Not Started", "At Risk", "Delayed"]


def month_start(d: date) -> date:
    return d.replace(day=1)


def next_month(d: date) -> date:
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1)


page_header("Gantt Chart", "Visual timeline of project activities, durations, dependencies, and progress.",
            ["Gantt Chart"])

project = select_project()
if project is None:
    st.stop()

today = db.today()
acts = db.get_project_activities(project["id"], today)
multi_cycle = project["cycles"] > 1

# ---------------- Tanggal penting proyek ----------------
forecast_finish = acts["forecast_finish"].max()
delay = (forecast_finish - project["planned_finish_date"]).days
m1, m2, m3, m4 = st.columns(4)
with m1:
    stat_card("Project Start Date", fmt_date(project["start_date"]), "Day 1 of the schedule")
with m2:
    stat_card("Estimated Finish (planned)", fmt_date(project["planned_finish_date"]), "latest planned finish date",
              PURPLE)
with m3:
    stat_card("Forecast Finish", fmt_date(forecast_finish),
              f"+{delay} days behind plan" if delay > 0 else "on schedule",
              BAR_COLORS["Delayed"] if delay > 0 else BAR_COLORS["Completed"])
with m4:
    stat_card("Total Duration (planned)",
              f"{(project['planned_finish_date'] - project['start_date']).days + 1} days",
              f"{len(acts)} activities" + (" · Project phase × 3" if multi_cycle else ""), BAR_COLORS["Not Started"])

# ---------------- Pengaturan tampilan ----------------
pref_scale = st.session_state.get("pref_gantt_scale", "Week")
pref_view = st.session_state.get("pref_gantt_view", "Planned")
c1, c2, c3 = st.columns([1.2, 1.4, 1.4])
scale = c1.radio("Timeline view", ["Day", "Week", "Month"], index=["Day", "Week", "Month"].index(pref_scale),
                 horizontal=True)
view = c2.radio("Schedule", ["Planned", "Forecast"], index=["Planned", "Forecast"].index(pref_view),
                horizontal=True, help="Planned = baseline generated from the SOP. "
                                      "Forecast = recalculated from actual progress (delays push later activities).")

f1, f2, f3, f4 = st.columns(4)
phases = f1.multiselect("Phase", ["Pre-Project", "Project", "Post-Project"])
owners = f2.multiselect("Task owner", sorted(acts["task_owner"].unique().tolist()))
statuses = f3.multiselect("Status", STATUS_ORDER)
cycles_shown = []
if multi_cycle:
    cycles_shown = f4.multiselect("Cycle", list(range(1, project["cycles"] + 1)), format_func=lambda c: f"Cycle {c}")

data = acts.copy()
if view == "Planned":
    data["Start"], data["Finish"] = data["planned_start"], data["planned_finish"]
else:
    data["Start"], data["Finish"] = data["forecast_start"], data["forecast_finish"]

# Rentang kalender: tanggal 1 bulan mulai s/d akhir bulan selesai (bulan penuh)
first_day = month_start(min(project["start_date"], data["Start"].min()))
last_day = next_month(max(project["planned_finish_date"], forecast_finish)) - timedelta(days=1)

if phases:
    data = data[data["phase"].isin(phases)]
if owners:
    data = data[data["task_owner"].isin(owners)]
if statuses:
    data = data[data["display_status"].isin(statuses)]
if cycles_shown:
    data = data[(data["phase"] != db.REPEATED_PHASE) | data["cycle"].isin(cycles_shown)]

if scale == "Day":
    months, m = [], first_day
    while m <= last_day:
        months.append(m)
        m = next_month(m)
    default_month = month_start(today) if month_start(today) in months else months[0]
    chosen = c3.selectbox("Month", months, index=months.index(default_month),
                          format_func=lambda d: d.strftime("%B %Y"))
    range_start, range_end = chosen, next_month(chosen) - timedelta(days=1)
    data = data[(data["Start"] <= range_end) & (data["Finish"] >= range_start)]
else:
    range_start, range_end = first_day, last_day

if data.empty:
    st.info("No activities match the selected filters" + (" in this month." if scale == "Day" else "."))
    st.stop()

# ---------------- Susun baris: header fase & sub-bagian + aktivitas ----------------
rows, header_rows = [], []
phase, stage = None, None
for _, r in data.iterrows():
    if r["phase"] != phase:
        phase, stage = r["phase"], None
        label = f"<b>{PHASE_TITLES.get(phase, phase).upper()}</b>"
        rows.append(label)
        header_rows.append((len(rows) - 1, "phase"))
    sh = stage_header(r, multi_cycle)
    if sh != stage:
        stage = sh
        rows.append(f"<span style='color:{PURPLE}'><b>{esc(sh)}</b></span>")
        header_rows.append((len(rows) - 1, "stage"))
    name = r["name"] if len(r["name"]) <= 44 else r["name"][:44] + "…"
    rows.append(f"{r['seq']:02d}  {esc(name)}")

# Label baris untuk setiap aktivitas (urutannya sama dengan loop di atas)
header_idx = {h for h, _ in header_rows}
activity_labels = [row for idx, row in enumerate(rows) if idx not in header_idx]
data = data.assign(Row=activity_labels)

data["StartTS"] = pd.to_datetime(data["Start"])
data["EndTS"] = pd.to_datetime(data["Finish"]) + timedelta(days=1)   # tanggal akhir eksklusif
data["Status"] = data["display_status"]
data["Dates"] = data.apply(lambda r: f"{fmt_date(r['Start'])} – {fmt_date(r['Finish'])}", axis=1)
data["Actual"] = data.apply(actual_range, axis=1)

fig = px.timeline(
    data, x_start="StartTS", x_end="EndTS", y="Row", color="Status",
    color_discrete_map=BAR_COLORS,
    category_orders={"Row": rows, "Status": STATUS_ORDER},
    hover_name="name",
    hover_data={"StartTS": False, "EndTS": False, "Row": False, "Status": True, "stage": True,
                "task_owner": True, "assignee": True, "duration_days": True, "predecessors": True,
                "Dates": True, "Actual": True},
    labels={"stage": "Stage", "task_owner": "Task owner", "assignee": "Assigned to",
            "duration_days": "SLA (days)", "predecessors": "Dependency", "Dates": f"{view} dates"},
)
# Baris judul (fase / sub-bagian) tidak punya batang: tambahkan titik tak terlihat agar barisnya tetap muncul
fig.add_trace(go.Scatter(x=[pd.Timestamp(range_start)] * len(header_rows), y=[rows[h] for h, _ in header_rows],
                         mode="markers", marker=dict(opacity=0), hoverinfo="skip", showlegend=False))
for idx, kind in header_rows:
    fig.add_shape(type="rect", xref="paper", x0=0, x1=1, y0=idx - 0.5, y1=idx + 0.5, yref="y",
                  fillcolor=SOFT if kind == "phase" else "#FBFAFD", line_width=0, layer="below")

fig.update_yaxes(categoryorder="array", categoryarray=rows, autorange="reversed", title=None,
                 tickfont=dict(size=12, color=TEXT), showgrid=False)
fig.update_traces(marker_line_width=0, selector=dict(type="bar"))

x_range = [range_start.isoformat(), (range_end + timedelta(days=1)).isoformat()]
if scale == "Day":
    fig.update_xaxes(range=x_range, dtick=DAY_MS, tick0=range_start.isoformat(), tickformat="%d<br>%a",
                     title=dict(text=range_start.strftime("%B %Y"), font=dict(color=PLUM)))
    d = range_start
    while d <= range_end:
        if d.weekday() >= 5:
            fig.add_vrect(x0=d.isoformat(), x1=(d + timedelta(days=1)).isoformat(),
                          fillcolor="#B7A7D9", opacity=0.12, line_width=0, layer="below")
        d += timedelta(days=1)
elif scale == "Week":
    first_monday = range_start - timedelta(days=range_start.weekday())
    fig.update_xaxes(range=x_range, dtick=7 * DAY_MS, tick0=first_monday.isoformat(), tickformat="%d %b",
                     title=dict(text="Weeks (starting Monday)", font=dict(color=MUTED, size=12)))
else:
    fig.update_xaxes(range=x_range, dtick="M1", tick0=range_start.isoformat(), tickformat="%B %Y",
                     ticklabelmode="period", title=None)
    m = next_month(range_start)
    while m <= range_end:
        fig.add_vline(x=m.isoformat(), line_width=1, line_color="#CFC6E3")
        m = next_month(m)

fig.update_xaxes(side="top", showgrid=True, gridcolor=BORDER, tickfont=dict(color=MUTED))


def marker(day: date, text: str, color: str):
    if range_start <= day <= range_end + timedelta(days=1):
        fig.add_shape(type="line", x0=day.isoformat(), x1=day.isoformat(), y0=0, y1=1, yref="paper",
                      line=dict(color=color, width=2, dash="dot"))
        fig.add_annotation(x=day.isoformat(), y=0, yref="paper", yanchor="bottom", xanchor="left", xshift=3,
                           text=text, showarrow=False, font=dict(color=color, size=11),
                           bgcolor="rgba(255,255,255,0.9)")


marker(project["start_date"], "Project start", "#17663A")
marker(today, "Today", "#A32929")

fig.update_layout(
    height=max(420, 28 * len(rows) + 170), margin=dict(l=10, r=10, t=70, b=60),
    plot_bgcolor="#FFFFFF", paper_bgcolor="#FFFFFF", bargap=0.3,
    legend=dict(title=None, orientation="h", y=-0.01, yanchor="top", x=0),
    hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=BORDER, font=dict(color=TEXT)),
    font=dict(color=TEXT),
)
with st.container(border=True):
    st.plotly_chart(fig)
    st.caption("Day view shows every date of the selected month (weekends shaded). Week view marks every Monday. "
               "Month view shows whole calendar months. Dotted lines mark the project start and today.")

# ---------------- Panel detail aktivitas ----------------
st.markdown("#### Activity Detail")
ids = data["id"].astype(int).tolist()
labels = {int(r["id"]): f"{r['seq']:02d}. {r['name']}" + (f" (Cycle {r['cycle']})" if multi_cycle and
          r["phase"] == db.REPEATED_PHASE else "") for _, r in data.iterrows()}
open_ids = data[data["status"] != "Completed"]["id"].astype(int).tolist()
activity_id = st.selectbox("Select an activity", ids, index=ids.index(open_ids[0]) if open_ids else 0,
                           format_func=labels.get)
a = data[data["id"] == activity_id].iloc[0]
cas = db.get_corrective_actions(project["id"])
cas = cas[cas["activity_id"] == activity_id]
info = [
    ("Phase / Stage", f"{esc(a['phase'])} · {esc(a['stage'])}"), ("Task Owner", esc(a["task_owner"])),
    ("Assigned To", esc(a["assignee"] or "-")), ("SLA", days(a["duration_days"])),
    ("Planned", f"{fmt_date(a['planned_start'])} – {fmt_date(a['planned_finish'])}"),
    ("Forecast", f"{fmt_date(a['forecast_start'])} – {fmt_date(a['forecast_finish'])}"),
    ("Actual", a["Actual"]), ("Dependency", esc(a["predecessors"])),
    ("Status", pill(a["display_status"])), ("Notes", esc(a["notes"] or "-")),
    ("Corrective Actions", f"{len(cas)} recorded"),
]
grid = "".join(f"<div><div class='cgi-info-label'>{k}</div><div class='cgi-info-value'>{v}</div></div>"
               for k, v in info)
card(labels[activity_id], f"<div class='cgi-info-grid'>{grid}</div>")
st.page_link("views/activities.py", label="Update status or add a corrective action in Activities",
             icon=":material/edit:")
