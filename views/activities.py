"""Activities — monitoring & update status aktivitas + corrective action (PRD: Activity Monitoring & Corrective Action Documentation)."""

import streamlit as st

import database as db
import scheduler as sch
from ui import badge, current_user, flash, fmt_date, page_header, select_project

user = current_user()
page_header("Activities", "Monitor activity progress, update statuses, and document corrective actions.")

project = select_project()
if project is None:
    st.stop()

today = db.today()
acts = db.get_project_activities(project["id"], today)
can_edit = db.can_edit_project(user, project)


def cycle_tag(r):
    """Penanda siklus untuk proyek kontrak 3 bulan, mis. ' (Cycle 2)'."""
    return f" (Cycle {r['cycle']})" if project["cycles"] > 1 and r["phase"] == db.REPEATED_PHASE else ""

# ---------------- Ringkasan ----------------
counts = acts["flag"].value_counts()
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Activities", len(acts))
c2.metric("Completed", int((acts["status"] == sch.STATUS_COMPLETED).sum()))
c3.metric("In Progress", int((acts["status"] == sch.STATUS_IN_PROGRESS).sum()))
c4.metric("At Risk", int(counts.get("At Risk", 0)))
c5.metric("Delayed", int(counts.get("Delayed", 0)))

tab_monitor, tab_update, tab_ca = st.tabs(["📋 Activity Monitoring", "✏️ Update Status", "🛠️ Corrective Actions"])

# ---------------- Tab 1: Monitoring ----------------
with tab_monitor:
    f1, f2 = st.columns(2)
    status_filter = f1.multiselect("Status", sch.ACTIVITY_STATUSES)
    flag_filter = f2.multiselect("Schedule", ["On Track", "At Risk", "Delayed", "Completed", "Completed Late"])
    view = acts.copy()
    if status_filter:
        view = view[view["status"].isin(status_filter)]
    if flag_filter:
        view = view[view["flag"].isin(flag_filter)]
    view["flag"] = view["flag"].apply(badge)
    st.dataframe(
        view[["seq", "cycle", "stage", "name", "assignee", "duration_days", "predecessors", "planned_start",
              "planned_finish", "actual_start", "actual_finish", "status", "flag", "notes"]].rename(columns={
            "seq": "No", "cycle": "Cycle", "stage": "Stage", "name": "Activity", "assignee": "Assigned To",
            "duration_days": "Duration", "predecessors": "Predecessor", "planned_start": "Planned Start",
            "planned_finish": "Planned Finish", "actual_start": "Actual Start", "actual_finish": "Actual Finish",
            "status": "Status", "flag": "Schedule", "notes": "Notes",
        }),
        hide_index=True,
        height=500,
    )
    st.caption("**At Risk** = should have started but not started yet. "
               "**Delayed** = planned finish date has passed but the activity is not completed.")

# ---------------- Tab 2: Update status ----------------
with tab_update:
    if not can_edit:
        st.info("You do not have permission to update activities.")
    else:
        # Default: aktivitas pertama yang belum selesai
        open_ids = acts[acts["status"] != sch.STATUS_COMPLETED]["id"].tolist()
        ids = acts["id"].astype(int).tolist()
        default_id = open_ids[0] if open_ids else ids[0]
        labels = {int(r["id"]): f"#{r['seq']} {r['name']}{cycle_tag(r)}  ·  {r['status']}" for _, r in acts.iterrows()}
        activity_id = st.selectbox("Activity", ids, index=ids.index(default_id), format_func=labels.get)
        a = acts[acts["id"] == activity_id].iloc[0]

        st.markdown(
            f"Planned: **{fmt_date(a['planned_start'])} – {fmt_date(a['planned_finish'])}** "
            f"({a['duration_days']} days) · Predecessor: **{a['predecessors']}** · {badge(a['flag'])}"
        )

        with st.form(f"update_activity_{activity_id}"):
            status = st.radio("Status", sch.ACTIVITY_STATUSES,
                              index=sch.ACTIVITY_STATUSES.index(a["status"]), horizontal=True)
            assignee = st.text_input("Assigned to (person / team)", value=a["assignee"] or "")
            d1, d2 = st.columns(2)
            actual_start = d1.date_input("Actual start", value=a["actual_start"] or today,
                                         max_value=today, format="DD/MM/YYYY")
            actual_finish = d2.date_input("Actual finish (for Completed)", value=a["actual_finish"] or today,
                                          max_value=today, format="DD/MM/YYYY")
            notes = st.text_area("Progress notes", value=a["notes"] or "")
            st.caption("Not Started → actual dates are cleared. In Progress → only actual start is saved.")
            if st.form_submit_button("Save update", type="primary"):
                ok, msg = db.update_activity(activity_id, status, assignee, actual_start, actual_finish,
                                             notes, user["id"])
                if ok:
                    flash(msg)
                    st.rerun()
                else:
                    st.error(msg)

# ---------------- Tab 3: Corrective actions ----------------
with tab_ca:
    cas = db.get_corrective_actions(project["id"])

    problem = acts[acts["flag"].isin(["Delayed", "At Risk", "Completed Late"])]
    without_ca = problem[~problem["seq"].isin(cas["seq"].dropna().astype(int))] if not cas.empty else problem
    if not without_ca.empty:
        st.warning("Activities with schedule issues and no corrective action yet: " +
                   ", ".join(f"#{s} {n}" for s, n in zip(without_ca["seq"], without_ca["name"])))

    if cas.empty:
        st.caption("No corrective actions recorded for this project.")
    else:
        show = cas.copy()
        show["status"] = show["status"].apply(badge)
        st.dataframe(
            show[["id", "seq", "activity", "issue", "action", "pic", "due_date", "status", "created_by",
                  "created_at"]].rename(columns={
                "id": "ID", "seq": "No", "activity": "Activity", "issue": "Issue", "action": "Corrective Action",
                "pic": "PIC", "due_date": "Due Date", "status": "Status", "created_by": "Recorded By",
                "created_at": "Recorded At",
            }),
            hide_index=True,
        )

    if can_edit:
        left, right = st.columns(2)
        with left:
            st.markdown("##### Add corrective action")
            ids = acts["id"].astype(int).tolist()
            priority = problem["id"].astype(int).tolist()
            default_id = priority[0] if priority else ids[0]
            labels = {int(r["id"]): f"#{r['seq']} {r['name']}{cycle_tag(r)}  ·  {r['flag']}" for _, r in acts.iterrows()}
            with st.form("add_ca", clear_on_submit=True):
                activity_id = st.selectbox("Related activity", ids, index=ids.index(default_id),
                                           format_func=labels.get)
                issue = st.text_area("Issue / obstacle *", placeholder="What happened? Why is it late?")
                action = st.text_area("Corrective action / follow-up *", placeholder="What will be done?")
                pic = st.text_input("PIC", value=project["leader_name"] or "")
                due = st.date_input("Target date", value=today, format="DD/MM/YYYY")
                if st.form_submit_button("Save corrective action", type="primary"):
                    if not issue.strip() or not action.strip():
                        st.error("Issue and corrective action are required.")
                    else:
                        db.add_corrective_action(project["id"], activity_id, issue, action, pic, due, user["id"])
                        flash("Corrective action saved.")
                        st.rerun()
        with right:
            if not cas.empty:
                st.markdown("##### Update corrective action status")
                with st.form("update_ca"):
                    ca_id = st.selectbox("Corrective action ID", cas["id"].astype(int).tolist(),
                                         format_func=lambda i: f"#{i} — " + cas.loc[cas['id'] == i, 'issue'].iloc[0][:50])
                    new_status = st.radio("Status", db.CA_STATUSES, horizontal=True)
                    if st.form_submit_button("Update status"):
                        db.update_corrective_action_status(ca_id, new_status, user["id"])
                        flash("Status updated.")
                        st.rerun()
    else:
        st.info("You do not have permission to add corrective actions.")
