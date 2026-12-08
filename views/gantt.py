"""Gantt Chart — visualisasi timeline aktivitas proyek (PRD: Gantt Chart Visualization)."""

import streamlit as st
import streamlit.components.v1 as components

import database as db
from gantt_chart import build_gantt_html, estimate_height, timeline_range
from ui import (BAR_COLORS, PHASE_TITLES, PURPLE, actual_range, card, days, esc, fmt_date, html,
                page_header, pill, select_project, stage_header, stat_card)

STATUS_ORDER = ["Completed", "In Progress", "Not Started", "At Risk", "Delayed"]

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
scales = ["Day", "Week", "Month"]
views = ["Planned", "Forecast"]
c1, c2 = st.columns(2)
scale = c1.radio("Timeline view", scales, index=scales.index(st.session_state.get("pref_gantt_scale", "Week")),
                 horizontal=True)
view = c2.radio("Schedule", views, index=views.index(st.session_state.get("pref_gantt_view", "Planned")),
                horizontal=True,
                help="Planned = baseline generated from the SOP. Forecast = recalculated from actual progress; "
                     "the thin grey line under each bar shows the original plan.")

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
if phases:
    data = data[data["phase"].isin(phases)]
if owners:
    data = data[data["task_owner"].isin(owners)]
if statuses:
    data = data[data["display_status"].isin(statuses)]
if cycles_shown:
    data = data[(data["phase"] != db.REPEATED_PHASE) | data["cycle"].isin(cycles_shown)]

if data.empty:
    st.info("No activities match the selected filters.")
    st.stop()

# ---------------- Susun baris Gantt (judul fase, sub-bagian, aktivitas) ----------------
rows, phase, stage = [], None, None
for _, r in data.iterrows():
    if r["phase"] != phase:
        phase, stage = r["phase"], None
        rows.append({"kind": "phase", "label": PHASE_TITLES.get(phase, phase)})
    sh = stage_header(r, multi_cycle)
    if sh != stage:
        stage = sh
        rows.append({"kind": "stage", "label": sh})
    tooltip = (f"{r['seq']:02d}. {r['name']}\nStatus: {r['display_status']}\nTask owner: {r['task_owner']}"
               f"\nAssigned to: {r['assignee'] or '-'}\nSLA: {days(r['duration_days'])}"
               f"\nPlanned: {fmt_date(r['planned_start'])} – {fmt_date(r['planned_finish'])}"
               f"\nForecast: {fmt_date(r['forecast_start'])} – {fmt_date(r['forecast_finish'])}"
               f"\nActual: {actual_range(r)}\nDependency: {r['predecessors']}")
    rows.append({
        "kind": "act", "no": f"{r['seq']:02d}", "name": r["name"], "owner": r["task_owner"],
        "sla": r["duration_days"], "start": r["Start"], "finish": r["Finish"], "status": r["display_status"],
        "base_start": r["planned_start"] if view == "Forecast" else None,
        "base_finish": r["planned_finish"] if view == "Forecast" else None,
        "tooltip": tooltip,
    })

starts = list(data["Start"]) + (list(data["planned_start"]) if view == "Forecast" else [])
finishes = list(data["Finish"]) + (list(data["planned_finish"]) if view == "Forecast" else [])
range_start, range_end = timeline_range(starts, finishes, scale, today)

legend = " ".join(pill(s) for s in STATUS_ORDER)
html(f"<div style='display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;"
     f"margin:4px 0 6px'><div>{legend}</div><div class='muted' style='font-size:0.8rem'>"
     f"<span style='color:#D64545'>┆</span> Today &nbsp; <span style='color:#3FA86B'>┆</span> Project start"
     f" &nbsp;·&nbsp; Scroll sideways to see the whole timeline · hover a bar for details</div></div>")

components.html(
    build_gantt_html(rows, range_start, range_end, scale, today, project["start_date"], BAR_COLORS),
    height=estimate_height(rows, scale),
)

# ---------------- Panel detail aktivitas ----------------
st.markdown("#### Activity Detail")
ids = data["id"].astype(int).tolist()
labels = {int(r["id"]): f"{r['seq']:02d}. {r['name']}" + (f" (Cycle {r['cycle']})" if multi_cycle and
          r["phase"] == db.REPEATED_PHASE else "") + f"  ·  {r['display_status']}" for _, r in data.iterrows()}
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
    ("Actual", actual_range(a)), ("Dependency", esc(a["predecessors"])),
    ("Status", pill(a["display_status"])), ("Notes", esc(a["notes"] or "-")),
    ("Corrective Actions", f"{len(cas)} recorded"),
]
grid = "".join(f"<div><div class='cgi-info-label'>{k}</div><div class='cgi-info-value'>{v}</div></div>"
               for k, v in info)
card(labels[activity_id].split("  ·  ")[0], f"<div class='cgi-info-grid'>{grid}</div>")
if st.button("Update status / add corrective action for this activity", type="primary", icon=":material/edit:"):
    st.session_state["activity_detail_id"] = activity_id
    st.switch_page("views/activities.py")
