"""Activities — monitoring & update status aktivitas + corrective action
(PRD: Activity Monitoring & Corrective Action Documentation).

Cara pakai: klik satu baris di tabel aktivitas -> panel di sebelah kanan langsung
menampilkan aktivitas tersebut, lengkap dengan Corrective Action dan Update Status.
"""

import streamlit as st

import database as db
import scheduler as sch
from ui import (BAR_COLORS, PILL_COLORS, activity_label, actual_range, current_user, days, esc, flash,
                fmt_date, html, page_header, pill, progress_bar, select_project, stat_card, table, wrap)

STATUS_ORDER = ["Completed", "In Progress", "Not Started", "At Risk", "Delayed"]

user = current_user()
page_header("Activities", "Monitor activity progress, update statuses, and document corrective actions.",
            ["Activities"])

project = select_project()
if project is None:
    st.stop()

today = db.today()
acts = db.get_project_activities(project["id"], today)
cas_all = db.get_corrective_actions(project["id"])
can_edit = db.can_edit_project(user, project)
multi_cycle = project["cycles"] > 1

# ---------------- Ringkasan ----------------
counts = acts["display_status"].value_counts()
progress = sch.progress_percent(list(acts["duration_days"]), list(acts["status"]))
s0, s1, s2, s3, s4 = st.columns([1.4, 1, 1, 1, 1])
with s0:
    html(f"<div class='cgi-stat'><div class='cgi-stat-label'>Overall Progress</div>"
         f"<div class='cgi-stat-value'>{progress:.0f}%</div>{progress_bar(progress)}</div>")
with s1:
    stat_card("Completed", int((acts["status"] == sch.STATUS_COMPLETED).sum()), f"of {len(acts)} activities",
              BAR_COLORS["Completed"])
with s2:
    stat_card("In Progress", int(counts.get("In Progress", 0)), "currently running", BAR_COLORS["In Progress"])
with s3:
    stat_card("Not Started", int(counts.get("Not Started", 0)), "waiting", BAR_COLORS["Not Started"])
with s4:
    stat_card("Delayed / At Risk", int(counts.get("Delayed", 0) + counts.get("At Risk", 0)), "need attention",
              BAR_COLORS["Delayed"])

# ---------------- Pencarian & filter ----------------
f0, f1, f2, f3 = st.columns([1.6, 1, 1, 1])
search = f0.text_input("Search activity", placeholder="Search by activity name…")
phases = f1.multiselect("Phase", ["Pre-Project", "Project", "Post-Project"])
owners = f2.multiselect("Task owner", sorted(acts["task_owner"].unique().tolist()))
statuses = f3.multiselect("Status", STATUS_ORDER)

view = acts
if search.strip():
    view = view[view["name"].str.lower().str.contains(search.strip().lower(), regex=False)]
if phases:
    view = view[view["phase"].isin(phases)]
if owners:
    view = view[view["task_owner"].isin(owners)]
if statuses:
    view = view[view["display_status"].isin(statuses)]
view = view.reset_index(drop=True)


def ca_summary(activity_id) -> str:
    c = cas_all[cas_all["activity_id"] == activity_id]
    if c.empty:
        return "—"
    open_n = int((c["status"] != "Resolved").sum())
    return f"{open_n} open" if open_n else f"{len(c)} resolved"


# ---------------- Pilihan aktivitas (dari klik tabel) ----------------
table_df = view.assign(
    No=view["seq"].map(lambda n: f"{n:02d}"),
    Activity=view.apply(lambda r: activity_label(r, multi_cycle)[4:], axis=1),
    Status=view["display_status"],
    CA=view["id"].map(ca_summary),
)[["No", "Activity", "Status", "CA"]].rename(columns={"CA": "Corrective Action"})


def status_style(value):
    fg, bg = PILL_COLORS.get(value, ("#282333", "#FFFFFF"))
    return f"color: {fg}; background-color: {bg}; font-weight: 600;"


def ca_style(value):
    return "color: #A32929; font-weight: 600;" if "open" in str(value) else ""


styler = table_df.style.map(status_style, subset=["Status"]).map(ca_style, subset=["Corrective Action"])

left, right = st.columns([1.55, 1], gap="medium")

with left:
    st.markdown("##### Activity List")
    st.caption("👆 **Click a row** (or its checkbox) to open that activity in the panel on the right. "
               "Dates, task owner and dependency are shown in the panel.")
    if view.empty:
        st.info("No activities match the search / filters.")
        event = None
    else:
        filter_key = abs(hash((search, tuple(phases), tuple(owners), tuple(statuses)))) % 10**8
        event = st.dataframe(
            styler, hide_index=True, height=min(38 + 35 * len(table_df), 640),
            on_select="rerun", selection_mode="single-row", key=f"acts_{project['id']}_{filter_key}",
            column_config={
                "No": st.column_config.TextColumn("No", width=45),
                "Activity": st.column_config.TextColumn("Activity", width="large"),
                "Status": st.column_config.TextColumn("Status", width=100),
                "Corrective Action": st.column_config.TextColumn("Corrective Action", width=125),
            },
        )

# Tentukan aktivitas yang dipilih: klik tabel > pilihan sebelumnya > aktivitas bermasalah pertama
selected_id = None
if event is not None and event.selection.rows:
    row_idx = event.selection.rows[0]
    if row_idx < len(view):
        selected_id = int(view.loc[row_idx, "id"])
if selected_id is None:
    remembered = st.session_state.get("activity_detail_id")
    if remembered in acts["id"].astype(int).tolist():
        selected_id = remembered
if selected_id is None:
    pool = view if not view.empty else acts
    issues = pool[pool["display_status"].isin(["Delayed", "At Risk"])]
    open_acts = pool[pool["status"] != sch.STATUS_COMPLETED]
    selected_id = int((issues if not issues.empty else open_acts if not open_acts.empty else pool)["id"].iloc[0])
st.session_state["activity_detail_id"] = selected_id
a = acts[acts["id"] == selected_id].iloc[0]
cas = cas_all[cas_all["activity_id"] == selected_id]

# ---------------- Panel aktivitas terpilih ----------------
with right:
    with st.container(border=True):
        html(f"<div class='cgi-info-label'>SELECTED ACTIVITY</div>"
             f"<div style='display:flex;justify-content:space-between;gap:10px;align-items:flex-start'>"
             f"<div class='cgi-card-title' style='margin:2px 0 6px'>{esc(activity_label(a, multi_cycle))}</div>"
             f"<div>{pill(a['display_status'])}</div></div>"
             f"<div class='cgi-item-meta' style='line-height:1.6'>"
             f"{esc(a['stage'])} · {esc(a['task_owner'])} · SLA {days(a['duration_days'])}<br>"
             f"Planned {fmt_date(a['planned_start'])} – {fmt_date(a['planned_finish'])} · "
             f"Actual {actual_range(a)} · Dependency {esc(a['predecessors'])}</div>")

        tab_ca, tab_status = st.tabs([f"🛠️ Corrective Action ({len(cas)})", "✏️ Update Status"])

        with tab_ca:
            if cas.empty:
                st.caption("No corrective action recorded for this activity yet.")
            for _, c in cas.iterrows():
                with st.container(border=True):
                    html(f"<div style='display:flex;justify-content:space-between;gap:8px'>"
                         f"<b>#{c['id']} · {esc(c['issue'])}</b><span>{pill(c['status'])}</span></div>"
                         f"<div style='margin-top:4px'>→ {esc(c['action'])}</div>"
                         f"<div class='cgi-item-meta' style='margin-top:4px'>PIC: {esc(c['pic'] or '-')} · Target: "
                         f"{fmt_date(db.to_date(c['due_date']))} · by {esc(c['created_by'] or '-')}</div>")
                    if can_edit:
                        with st.expander("Edit"):
                            with st.form(f"edit_ca_{c['id']}"):
                                issue = st.text_area("Issue / obstacle", value=c["issue"])
                                action = st.text_area("Corrective action / follow-up", value=c["action"])
                                e1, e2, e3 = st.columns(3)
                                pic = e1.text_input("PIC", value=c["pic"] or "")
                                due = e2.date_input("Target date", value=db.to_date(c["due_date"]) or today,
                                                    format="DD/MM/YYYY")
                                ca_status = e3.selectbox("Status", db.CA_STATUSES,
                                                         index=db.CA_STATUSES.index(c["status"]))
                                if st.form_submit_button("Save changes", type="primary"):
                                    if not issue.strip() or not action.strip():
                                        st.error("Issue and corrective action cannot be empty.")
                                    else:
                                        db.update_corrective_action(int(c["id"]), issue, action, pic, due,
                                                                    ca_status, user["id"])
                                        flash("Corrective action updated.")
                                        st.rerun()

            if can_edit:
                st.markdown("**Add a corrective action**")
                with st.form(f"add_ca_{selected_id}", clear_on_submit=True):
                    issue = st.text_area("Issue / obstacle *", placeholder="What happened? Why is it late?",
                                         height=80)
                    action = st.text_area("Corrective action / follow-up *",
                                          placeholder="What will be done, and by whom?", height=80)
                    e1, e2 = st.columns(2)
                    pic = e1.text_input("PIC", value=project["leader_name"] or "")
                    due = e2.date_input("Target date", value=today, format="DD/MM/YYYY")
                    if st.form_submit_button("Save corrective action", type="primary"):
                        if not issue.strip() or not action.strip():
                            st.error("Issue and corrective action are required.")
                        else:
                            db.add_corrective_action(project["id"], selected_id, issue, action, pic, due,
                                                     user["id"])
                            flash("Corrective action saved.")
                            st.rerun()

        with tab_status:
            if not can_edit:
                st.info("You do not have permission to update activities.")
            else:
                with st.form(f"update_activity_{selected_id}"):
                    status = st.radio("Status", sch.ACTIVITY_STATUSES,
                                      index=sch.ACTIVITY_STATUSES.index(a["status"]), horizontal=True)
                    assignee = st.text_input("Assigned to (person / team)", value=a["assignee"] or "")
                    d1, d2 = st.columns(2)
                    actual_start = d1.date_input("Actual start", value=a["actual_start"] or today,
                                                 max_value=today, format="DD/MM/YYYY")
                    actual_finish = d2.date_input("Actual finish", value=a["actual_finish"] or today,
                                                  max_value=today, format="DD/MM/YYYY")
                    notes = st.text_area("Progress notes", value=a["notes"] or "", height=80)
                    st.caption("In Progress → only actual start is saved. Not Started → actual dates are cleared.")
                    if st.form_submit_button("Save update", type="primary"):
                        ok, msg = db.update_activity(selected_id, status, assignee, actual_start, actual_finish,
                                                     notes, user["id"])
                        if ok:
                            flash(msg)
                            st.rerun()
                        else:
                            st.error(msg)

st.caption("**Delayed** = planned finish date has passed but the activity is not completed. "
           "**At Risk** = planned start date has passed but the activity has not started. "
           "These flags are shown automatically; the status you chose is not changed.")

with st.expander(f"All corrective actions in this project ({len(cas_all)})"):
    rows = [[f"#{c['id']}", wrap(f"{int(c['seq']):02d}. {esc(c['activity'])}" if c["activity"] else "-"),
             wrap(esc(c["issue"])), wrap(esc(c["action"])), esc(c["pic"] or "-"),
             fmt_date(db.to_date(c["due_date"])), pill(c["status"])]
            for _, c in cas_all.iterrows()]
    html(table(["ID", "Activity", "Issue", "Corrective Action", "PIC", "Target", "Status"], rows,
               empty="No corrective actions recorded."))
