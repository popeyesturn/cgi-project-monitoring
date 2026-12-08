"""Projects — membuat & mengelola proyek + jadwal otomatis (PRD: Project Management & Automated Scheduling)."""

import streamlit as st

import database as db
import scheduler as sch
from ui import (BAR_COLORS, PHASE_TITLES, PLUM, card, current_user, esc, flash, fmt_date, html, page_header, wrap,
                pill, progress_bar, select_project, stage_header, stat_card, table)

user = current_user()
page_header("Projects", "Create projects and generate their schedules automatically from the CGI SOP.",
            ["Projects"])

leaders = db.get_users(db.ROLE_PL)
leader_ids = leaders["id"].astype(int).tolist()
leader_names = dict(zip(leader_ids, leaders["name"]))
WORKFLOW = "CGI Social Media Management SOP"


# ---------------- Dialog: buat proyek baru ----------------
@st.dialog("Create New Project", width="large")
def create_project_dialog():
    with st.form("create_project"):
        c1, c2 = st.columns(2)
        name = c1.text_input("Project Name *", placeholder="Project 5")
        client = c2.text_input("Client Name *", placeholder="Client Name")
        description = st.text_area("Project Description")
        c3, c4 = st.columns(2)
        default_leader = leader_ids.index(user["id"]) if user["id"] in leader_ids else 0
        leader_id = c3.selectbox("Project Leader *", leader_ids, index=default_leader,
                                 format_func=lambda i: leader_names[i])
        start = c4.date_input("Project Start Date *", value=db.today(), format="DD/MM/YYYY")
        c5, c6 = st.columns(2)
        c5.selectbox("Workflow Template *", [WORKFLOW])
        cycles = c6.selectbox(
            "Contract Duration *", [1, 3],
            format_func=lambda c: (f"1 cycle — {db.estimate_duration(1)} days" if c == 1 else
                                   f"3 months (Project phase × 3) — {db.estimate_duration(3)} days"),
        )
        team = st.text_input("Project Team Members", placeholder="e.g. Designer, Video Editor, Copywriter")
        st.caption("The schedule is generated automatically from the SOP activities: start date = Day 1, "
                   "finish = start + SLA − 1, finish-to-start dependencies, calendar days incl. weekends. "
                   "For a 3-month contract, Pre-Project runs once, the Project phase (activities 10–25) runs "
                   "3 times, and Post-Project runs once at the end.")
        submitted = st.form_submit_button("Create project & generate schedule", type="primary")
    if submitted:
        if not name.strip() or not client.strip():
            st.error("Project Name and Client Name are required.")
        else:
            pid = db.create_project(name, client, description, leader_id, team, start, user["id"], cycles)
            p = db.get_project(pid)
            st.session_state["selected_project_id"] = pid
            flash(f"Project created. Estimated finish: {fmt_date(p['planned_finish_date'])}")
            st.rerun()


# ---------------- Dialog: hapus proyek ----------------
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


# ---------------- Toolbar: cari, filter, tombol buat ----------------
t1, t2, t3 = st.columns([2.2, 2, 1.1], vertical_alignment="bottom")
search = t1.text_input("Search project", placeholder="Search by project or client name…")
status_filter = t2.multiselect("Status", ["Not Started", "In Progress", "At Risk", "Delayed", "Completed"])
if db.can_create_project(user) and t3.button("Create New Project", type="primary", icon=":material/add:"):
    create_project_dialog()

overview = db.get_projects_overview()
if overview.empty:
    st.info("No projects yet. Click **Create New Project** to start.")
    st.stop()

view = overview
if search.strip():
    q = search.strip().lower()
    view = view[view["Project"].str.lower().str.contains(q, regex=False)
                | view["Client"].str.lower().str.contains(q, regex=False)]
if status_filter:
    view = view[view["Status"].isin(status_filter)]

# ---------------- Daftar proyek ----------------
st.markdown("#### Project List")
widths = [2.4, 1.6, 1.15, 1.15, 0.9, 1.6, 1.1, 0.95]
with st.container(border=True):
    head = st.columns(widths)
    for col, title in zip(head, ["Project Name", "Project Leader", "Start Date", "Est. Finish", "Activities",
                                 "Progress", "Status", "Action"]):
        col.markdown(f"<span class='cgi-table-head'>{title}</span>", unsafe_allow_html=True)
    if view.empty:
        st.caption("No projects match the search / filter.")
    for _, r in view.iterrows():
        pid = int(r["id"])
        cols = st.columns(widths, vertical_alignment="center")
        selected = st.session_state.get("selected_project_id") == pid
        marker = f"<span style='color:{PLUM}'>●</span> " if selected else ""
        cols[0].markdown(f"{marker}<b>{esc(r['Project'])}</b><br><span class='muted' style='font-size:0.8rem'>"
                         f"{esc(r['Client'])} · {esc(r['Contract'])}</span>", unsafe_allow_html=True)
        cols[1].markdown(esc(r["Project Leader"] or "-"))
        cols[2].markdown(fmt_date(r["Start"]))
        cols[3].markdown(fmt_date(r["Planned Finish"]))
        cols[4].markdown(f"{r['Completed Activities']}/{r['Activities']}")
        cols[5].markdown(progress_bar(r["Progress (%)"]), unsafe_allow_html=True)
        cols[6].markdown(pill(r["Status"]), unsafe_allow_html=True)
        a1, a2 = cols[7].columns(2)
        if a1.button("", key=f"view_{pid}", icon=":material/visibility:", help="View details"):
            st.session_state["selected_project_id"] = pid
            st.rerun()
        if db.can_edit_project(user, r) and a2.button("", key=f"delete_{pid}", icon=":material/delete:",
                                                      help="Delete project"):
            confirm_delete(pid, r["Project"])

# ---------------- Detail proyek ----------------
st.markdown("#### Project Details")
project = select_project()
if project is None:
    st.stop()

row = db.get_projects_overview()
row = row[row["id"] == project["id"]].iloc[0]
acts = db.get_project_activities(project["id"])
multi_cycle = project["cycles"] > 1

info = [
    ("Project Name", esc(project["name"])), ("Client Name", esc(project["client_name"])),
    ("Project Leader", esc(project["leader_name"] or "-")), ("Workflow Template", WORKFLOW),
    ("Project Start Date", fmt_date(project["start_date"])),
    ("Estimated Finish Date", fmt_date(project["planned_finish_date"])),
    ("Forecast Finish", fmt_date(row["Forecast Finish"]) +
     (f" <span class='overdue' style='color:#A32929'>(+{row['Delay (days)']} days)</span>" if row["Delay (days)"] else "")),
    ("Contract", "3 months (Project phase × 3)" if multi_cycle else "1 cycle"),
    ("Overall Progress", progress_bar(row["Progress (%)"])), ("Project Status", pill(row["Status"])),
    ("Team", esc(project["team_members"] or "-")), ("Description", esc(project["description"] or "-")),
]
grid = "".join(f"<div><div class='cgi-info-label'>{k}</div><div class='cgi-info-value'>{v}</div></div>" for k, v in info)
card("Project Information", f"<div class='cgi-info-grid'>{grid}</div>")

counts = acts["display_status"].value_counts()
s1, s2, s3, s4, s5 = st.columns(5)
with s1:
    stat_card("Total Activities", len(acts))
with s2:
    stat_card("Completed", int((acts["status"] == sch.STATUS_COMPLETED).sum()), color=BAR_COLORS["Completed"])
with s3:
    stat_card("In Progress", int(counts.get("In Progress", 0)), color=BAR_COLORS["In Progress"])
with s4:
    stat_card("Not Started", int(counts.get("Not Started", 0)), color=BAR_COLORS["Not Started"])
with s5:
    stat_card("Delayed / At Risk", int(counts.get("Delayed", 0) + counts.get("At Risk", 0)),
              color=BAR_COLORS["Delayed"])

l1, l2, _ = st.columns([1, 1, 3])
l1.page_link("views/gantt.py", label="Open Gantt Chart", icon=":material/view_timeline:")
l2.page_link("views/activities.py", label="Open Activities", icon=":material/task_alt:")

tab_schedule, tab_edit = st.tabs(["Generated Schedule", "Edit Project"])

with tab_schedule:
    rows, phase, stage = [], None, None
    for _, r in acts.iterrows():
        if r["phase"] != phase:
            phase, stage = r["phase"], None
            rows.append(("group", PHASE_TITLES.get(phase, phase)))
        sh = stage_header(r, multi_cycle)
        if sh != stage:
            stage = sh
            rows.append(("subgroup", sh))
        rows.append([f"{r['seq']:02d}", wrap(esc(r["name"])), esc(r["task_owner"]), f"{r['duration_days']} d",
                     fmt_date(r["planned_start"]), fmt_date(r["planned_finish"]), esc(r["predecessors"]),
                     pill(r["display_status"])])
    card("Automated Project Schedule", table(
        ["No", "Activity", "Task Owner", "SLA", "Start Date", "Finish Date", "Dependency", "Status"], rows))

with tab_edit:
    if not db.can_edit_project(user, project):
        st.info("You do not have permission to edit this project.")
    else:
        with st.form(f"edit_project_{project['id']}"):
            c1, c2 = st.columns(2)
            name = c1.text_input("Project Name", value=project["name"])
            client = c2.text_input("Client Name", value=project["client_name"])
            description = st.text_area("Project Description", value=project["description"] or "")
            c3, c4 = st.columns(2)
            idx = leader_ids.index(project["leader_id"]) if project["leader_id"] in leader_ids else 0
            leader_id = c3.selectbox("Project Leader", leader_ids, index=idx, format_func=lambda i: leader_names[i])
            team = c4.text_input("Project Team Members", value=project["team_members"] or "")
            if st.form_submit_button("Save changes", type="primary"):
                db.update_project_info(project["id"], name, client, description, leader_id, team, user["id"])
                flash("Project updated.")
                st.rerun()

        with st.container(border=True):
            st.markdown("**Change project start date**")
            st.caption("The whole schedule is recalculated automatically. Allowed only while all activities "
                       "are still 'Not Started'.")
            c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
            new_start = c1.date_input("New start date", value=project["start_date"], format="DD/MM/YYYY",
                                      key=f"new_start_{project['id']}")
            if c2.button("Recalculate schedule", type="primary"):
                ok, msg = db.reschedule_project(project["id"], new_start, user["id"])
                if ok:
                    flash(msg)
                    st.rerun()
                else:
                    st.error(msg)
