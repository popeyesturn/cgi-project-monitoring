"""Projects — membuat & mengelola proyek + jadwal otomatis (PRD: Project Management & Automated Scheduling)."""

from datetime import timedelta

import streamlit as st

import database as db
from ui import badge, current_user, flash, fmt_date, page_header, select_project

user = current_user()
page_header("Projects", "Create projects and generate their schedules automatically from the CGI SOP.")

leaders = db.get_users(db.ROLE_PL)
leader_ids = leaders["id"].astype(int).tolist()
leader_names = dict(zip(leader_ids, leaders["name"]))

# ---------------- Buat proyek baru ----------------
if db.can_create_project(user):
    with st.expander("➕ Create New Project"):
        with st.form("create_project", clear_on_submit=True):
            c1, c2 = st.columns(2)
            name = c1.text_input("Project name *")
            client = c2.text_input("Client name *")
            description = st.text_area("Project description")
            c3, c4 = st.columns(2)
            default_leader = leader_ids.index(user["id"]) if user["id"] in leader_ids else 0
            leader_id = c3.selectbox("Project leader *", leader_ids, index=default_leader,
                                     format_func=lambda i: leader_names[i])
            start = c4.date_input("Project start date *", value=db.today(), format="DD/MM/YYYY")
            team = st.text_input("Project team members", placeholder="e.g. Rizky (Designer), Nadia (Video Editor)")
            cycles = st.radio(
                "Contract duration *", [1, 3], horizontal=True,
                format_func=lambda c: (f"1 cycle ({db.estimate_duration(1)} days)" if c == 1 else
                                       f"3 months — Project phase repeated 3× ({db.estimate_duration(3)} days)"),
            )
            st.caption("After saving, the system generates the schedule from the SOP activities "
                       "(finish-to-start, 7-day calendar). For a 3-month contract, Pre-Project runs once, "
                       "the Project phase (activities 10–25) is repeated 3 times, and Post-Project runs once at the end.")
            submitted = st.form_submit_button("Create project & generate schedule", type="primary")

        if submitted:
            if not name.strip() or not client.strip():
                st.error("Project name and client name are required.")
            else:
                pid = db.create_project(name, client, description, leader_id, team, start, user["id"], cycles)
                st.session_state["selected_project_id"] = pid
                project = db.get_project(pid)
                st.success(
                    f"Project created. Schedule generated: {fmt_date(project['start_date'])} → "
                    f"{fmt_date(project['planned_finish_date'])} "
                    f"({(project['planned_finish_date'] - project['start_date']).days + 1} days)."
                )

with st.expander("📋 SOP activity template used for scheduling"):
    st.dataframe(
        db.get_templates().rename(columns={
            "id": "No", "phase": "Phase", "stage": "Stage", "name": "Activity",
            "task_owner": "Task Owner", "duration_days": "SLA (days)", "predecessors": "Predecessor",
        }),
        hide_index=True,
    )

# ---------------- Daftar proyek ----------------
@st.dialog("Delete project")
def confirm_delete(project_id: int, project_name: str):
    st.write(f"Are you sure you want to delete **{project_name}**?")
    st.caption("All activities, corrective actions, and history of this project will be permanently deleted.")
    c1, c2 = st.columns(2)
    if c1.button("Cancel", key="cancel_delete"):
        st.rerun()
    if c2.button("Yes, delete", type="primary", key="confirm_delete"):
        db.delete_project(project_id)
        if st.session_state.get("selected_project_id") == project_id:
            st.session_state.pop("selected_project_id", None)
        flash(f"Project '{project_name}' deleted.")
        st.rerun()


st.subheader("Project List")
overview = db.get_projects_overview()
if overview.empty:
    st.info("No projects yet.")
    st.stop()

f1, f2 = st.columns([3, 1])
status_filter = f1.multiselect("Filter by status", ["Not Started", "Ongoing", "At Risk", "Delayed", "Completed"])
if status_filter:
    overview = overview[overview["Status"].isin(status_filter)]
if user["role"] == db.ROLE_PL and f2.toggle("Only projects I lead", value=False):
    overview = overview[overview["leader_id"] == user["id"]]

widths = [3, 1.6, 1.2, 1.2, 1.2, 1.3, 1.6, 0.6, 0.6]
header = st.columns(widths)
for col, title in zip(header, ["Project", "Leader", "Contract", "Start", "Planned Finish", "Status", "Progress", "", ""]):
    col.markdown(f"**{title}**")

for _, r in overview.iterrows():
    pid = int(r["id"])
    cols = st.columns(widths, vertical_alignment="center")
    cols[0].markdown(f"**{r['Project']}**  \n<span class='muted'>{r['Client']}</span>", unsafe_allow_html=True)
    cols[1].write(r["Project Leader"] or "-")
    cols[2].write(r["Contract"])
    cols[3].write(fmt_date(r["Start"]))
    cols[4].write(fmt_date(r["Planned Finish"]))
    cols[5].write(badge(r["Status"]))
    cols[6].progress(min(int(r["Progress (%)"]), 100), text=f"{r['Progress (%)']:.0f}%")
    if cols[7].button("", key=f"view_{pid}", icon=":material/visibility:", help="View details"):
        st.session_state["selected_project_id"] = pid
    if db.can_edit_project(user, r) and cols[8].button("", key=f"delete_{pid}", icon=":material/delete:",
                                                       help="Delete project"):
        confirm_delete(pid, r["Project"])

if overview.empty:
    st.caption("No projects match the filter.")

# ---------------- Detail proyek ----------------
st.divider()
st.subheader("Project Details")
project = select_project()
if project is None:
    st.stop()

row = db.get_projects_overview()
row = row[row["id"] == project["id"]].iloc[0]
acts = db.get_project_activities(project["id"])

c1, c2, c3, c4 = st.columns(4)
c1.metric("Status", badge(row["Status"]))
c2.metric("Progress", f"{row['Progress (%)']:.0f}%")
c3.metric("Planned Finish", fmt_date(row["Planned Finish"]))
c4.metric("Forecast Finish", fmt_date(row["Forecast Finish"]),
          delta=f"+{row['Delay (days)']} days" if row["Delay (days)"] else None, delta_color="inverse")
st.progress(min(int(row["Progress (%)"]), 100))

info_left, info_right = st.columns(2)
with info_left:
    st.markdown(f"**Client:** {project['client_name']}")
    st.markdown(f"**Project Leader:** {project['leader_name'] or '-'}")
    st.markdown(f"**Team:** {project['team_members'] or '-'}")
with info_right:
    st.markdown(f"**Start date:** {fmt_date(project['start_date'])}")
    st.markdown(f"**Contract:** {'3 months (Project phase × 3)' if project['cycles'] > 1 else '1 cycle'}")
    st.markdown(f"**Estimated duration:** {(project['planned_finish_date'] - project['start_date']).days + 1} days")
    st.markdown(f"**Description:** {project['description'] or '-'}")

st.markdown("##### Generated Schedule")
schedule = acts[["seq", "cycle", "phase", "stage", "name", "task_owner", "assignee", "duration_days", "predecessors",
                 "planned_start", "planned_finish", "status", "flag"]].copy()
schedule["flag"] = schedule["flag"].apply(badge)
st.dataframe(
    schedule.rename(columns={
        "seq": "No", "cycle": "Cycle", "phase": "Phase", "stage": "Stage", "name": "Activity", "task_owner": "Task Owner",
        "assignee": "Assigned To", "duration_days": "Duration (days)", "predecessors": "Predecessor",
        "planned_start": "Planned Start", "planned_finish": "Planned Finish", "status": "Status",
        "flag": "Schedule",
    }),
    hide_index=True,
    column_config={
        "Planned Start": st.column_config.DateColumn(format="DD MMM YYYY"),
        "Planned Finish": st.column_config.DateColumn(format="DD MMM YYYY"),
    },
)
st.caption("Open **Gantt Chart** to see this schedule as a timeline, or **Activities** to update progress.")

# ---------------- Edit / reschedule / delete ----------------
if db.can_edit_project(user, project):
    with st.expander("✏️ Edit project information"):
        with st.form(f"edit_project_{project['id']}"):
            name = st.text_input("Project name", value=project["name"])
            client = st.text_input("Client name", value=project["client_name"])
            description = st.text_area("Description", value=project["description"] or "")
            idx = leader_ids.index(project["leader_id"]) if project["leader_id"] in leader_ids else 0
            leader_id = st.selectbox("Project leader", leader_ids, index=idx, format_func=lambda i: leader_names[i])
            team = st.text_input("Team members", value=project["team_members"] or "")
            if st.form_submit_button("Save changes", type="primary"):
                db.update_project_info(project["id"], name, client, description, leader_id, team, user["id"])
                flash("Project updated.")
                st.rerun()

    with st.expander("📅 Change start date (regenerate schedule)"):
        st.caption("Allowed only while all activities are still 'Not Started'.")
        new_start = st.date_input("New start date", value=project["start_date"], format="DD/MM/YYYY",
                                  key=f"new_start_{project['id']}")
        if st.button("Regenerate schedule"):
            ok, msg = db.reschedule_project(project["id"], new_start, user["id"])
            if ok:
                flash(msg)
                st.rerun()
            else:
                st.error(msg)
