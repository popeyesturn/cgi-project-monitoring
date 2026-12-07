"""Dashboard — ringkasan seluruh proyek (PRD: Dashboard)."""

from datetime import timedelta

import streamlit as st

import database as db
import scheduler as sch
from ui import badge, current_user, fmt_date, page_header

user = current_user()
today = db.today()
page_header("Dashboard", f"Welcome back, {user['name']} · {today:%A, %d %B %Y}")

overview = db.get_projects_overview(today)

if overview.empty:
    st.info("No projects yet. Go to **Projects** to create the first one.")
    st.stop()

# ---------------- Kartu ringkasan ----------------
total = len(overview)
completed = int((overview["Status"] == "Completed").sum())
problem = int(overview["Status"].isin(["Delayed", "At Risk"]).sum())
ongoing = total - completed - problem

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Projects", total)
c2.metric("Ongoing (on track)", ongoing)
c3.metric("Completed", completed)
c4.metric("Delayed / At Risk", problem)

st.write("")

# ---------------- Ringkasan proyek ----------------
st.subheader("Project Summary")
table = overview.copy()
table["Status"] = table["Status"].apply(badge)
st.dataframe(
    table[["Project", "Client", "Project Leader", "Status", "Progress (%)", "Current Activity",
           "Planned Finish", "Forecast Finish", "Delay (days)"]],
    hide_index=True,
    column_config={
        "Progress (%)": st.column_config.ProgressColumn("Progress", min_value=0, max_value=100, format="%.0f%%"),
        "Planned Finish": st.column_config.DateColumn(format="DD MMM YYYY"),
        "Forecast Finish": st.column_config.DateColumn(format="DD MMM YYYY"),
    },
)

# ---------------- Deadline & aktivitas terbaru ----------------
acts = db.get_all_activities(today)
open_acts = acts[acts["status"] != sch.STATUS_COMPLETED]

left, right = st.columns(2)

with left:
    st.subheader("Upcoming Deadlines (next 7 days)")
    upcoming = open_acts[
        (open_acts["planned_finish"] >= today) & (open_acts["planned_finish"] <= today + timedelta(days=7))
    ].sort_values("planned_finish")
    if upcoming.empty:
        st.caption("No deadlines in the next 7 days.")
    else:
        for _, r in upcoming.head(8).iterrows():
            days_left = (r["planned_finish"] - today).days
            when = "today" if days_left == 0 else f"in {days_left} day(s)"
            st.markdown(
                f"**{r['name']}**  \n"
                f"<span class='muted'>{r['project_name']} · due {fmt_date(r['planned_finish'])} ({when}) · "
                f"{badge(r['flag'])}</span>",
                unsafe_allow_html=True,
            )

    overdue = open_acts[open_acts["flag"].isin(["Delayed", "At Risk"])]
    if not overdue.empty:
        st.subheader("Needs Attention")
        for _, r in overdue.iterrows():
            st.markdown(
                f"{badge(r['flag'])} **{r['name']}**  \n"
                f"<span class='muted'>{r['project_name']} · planned finish {fmt_date(r['planned_finish'])}</span>",
                unsafe_allow_html=True,
            )

with right:
    st.subheader("Recent Activity")
    logs = db.get_recent_logs(10)
    if logs.empty:
        st.caption("No activity yet.")
    else:
        st.dataframe(logs, hide_index=True)
