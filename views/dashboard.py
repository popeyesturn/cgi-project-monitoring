"""Dashboard — ringkasan seluruh proyek (PRD: Dashboard)."""

from datetime import datetime, timedelta

import streamlit as st

import database as db
import scheduler as sch
from ui import (BAR_COLORS, PLUM, card, esc, fmt_date, html, page_header, pill, progress_bar,
                stat_card, table)

today = db.today()
page_header("Dashboard", f"Overview of all CGI Creative Lab projects · {today:%A, %d %B %Y}")

overview = db.get_projects_overview(today)
if overview.empty:
    st.info("No projects yet. Go to **Projects** to create the first one.")
    st.stop()

# ---------------- Kartu ringkasan ----------------
total = len(overview)
completed = int((overview["Status"] == "Completed").sum())
problem = int(overview["Status"].isin(["Delayed", "At Risk"]).sum())
not_started = int((overview["Status"] == "Not Started").sum())
in_progress = int((overview["Status"] == "In Progress").sum())

c1, c2, c3, c4 = st.columns(4)
with c1:
    stat_card("Total Projects", total, f"{not_started} not started yet", PLUM)
with c2:
    stat_card("In Progress", in_progress, "on schedule", BAR_COLORS["In Progress"])
with c3:
    stat_card("Completed", completed, "all activities done", BAR_COLORS["Completed"])
with c4:
    stat_card("Delayed / At Risk", problem, "need attention", BAR_COLORS["Delayed"])

# ---------------- Project overview ----------------
rows = [
    [f"<b>{esc(r['Project'])}</b>", esc(r["Client"]), esc(r["Project Leader"]), fmt_date(r["Start"]),
     fmt_date(r["Planned Finish"]), progress_bar(r["Progress (%)"]), pill(r["Status"])]
    for _, r in overview.iterrows()
]
card("Project Overview", table(
    ["Project Name", "Client Name", "Project Leader", "Start Date", "Estimated Finish", "Progress", "Status"], rows))

# ---------------- Deadlines & aktivitas terbaru ----------------
acts = db.get_all_activities(today)
open_acts = acts[acts["status"] != sch.STATUS_COMPLETED]

left, right = st.columns(2)
with left:
    upcoming = open_acts[
        (open_acts["planned_finish"] >= today) & (open_acts["planned_finish"] <= today + timedelta(days=7))
    ].sort_values("planned_finish")
    overdue = open_acts[open_acts["display_status"].isin(["Delayed", "At Risk"])].sort_values("planned_finish")
    items = []
    upcoming = upcoming[~upcoming["id"].isin(overdue["id"])]
    for _, r in list(overdue.iterrows()) + list(upcoming.head(8).iterrows()):
        d = r["planned_finish"]
        days_left = (d - today).days
        when = ("overdue" if days_left < 0 else "due today" if days_left == 0 else f"in {days_left} day(s)")
        items.append(
            f"<div class='cgi-list-item'><div class='cgi-date'>{d:%d}<small>{d:%b}</small></div>"
            f"<div style='flex:1'><div class='cgi-item-title'>{esc(r['name'])}</div>"
            f"<div class='cgi-item-meta'>{esc(r['project_name'])} · {when}</div></div>"
            f"<div>{pill(r['display_status'])}</div></div>"
        )
    card("Upcoming Deadlines", "".join(items) or "<span class='muted'>No deadlines in the next 7 days.</span>")

with right:
    logs = db.get_recent_logs(8)
    items = []
    for _, r in logs.iterrows():
        when = datetime.strptime(r["Time"], "%Y-%m-%d %H:%M:%S").strftime("%d %b, %H:%M")
        items.append(
            f"<div class='cgi-list-item'><div class='cgi-dot'></div><div><div class='cgi-item-title'>"
            f"{esc(r['Activity'])}</div><div class='cgi-item-meta'>{esc(r['Project'] or '')} · "
            f"{esc(r['User'] or '')} · {when}</div></div></div>"
        )
    card("Recent Activity", "".join(items) or "<span class='muted'>No activity yet.</span>")
