"""Activities — monitoring & update status aktivitas + corrective action
(PRD: Activity Monitoring & Corrective Action Documentation)."""

import streamlit as st

import database as db
import scheduler as sch
from ui import (BAR_COLORS, PHASE_TITLES, activity_label, actual_range, card, current_user, days, esc, flash,
                fmt_date, html, wrap,
                page_header, pill, progress_bar, select_project, stage_header, stat_card, table)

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


def ca_cell(activity_id):
    c = cas_all[cas_all["activity_id"] == activity_id]
    if c.empty:
        return "<span class='muted'>—</span>"
    latest = c.iloc[0]
    text = latest["action"] if len(latest["action"]) <= 40 else latest["action"][:40] + "…"
    return wrap(f"{pill(latest['status'])}<br><span class='muted' style='font-size:0.78rem'>{esc(text)}</span>")


# ---------------- Tabel per fase (bisa dibuka/tutup) ----------------
if view.empty:
    st.info("No activities match the search / filters.")
for phase in ["Pre-Project", "Project", "Post-Project"]:
    part = view[view["phase"] == phase]
    if part.empty:
        continue
    done = int((part["status"] == sch.STATUS_COMPLETED).sum())
    with st.expander(f"**{PHASE_TITLES[phase]}** · {done}/{len(part)} completed", expanded=True):
        rows, stage = [], None
        for _, r in part.iterrows():
            sh = stage_header(r, multi_cycle)
            if sh != stage:
                stage = sh
                rows.append(("subgroup", sh))
            rows.append([
                f"{r['seq']:02d}", wrap(f"<b>{esc(r['name'])}</b>" + (
                    f"<br><span class='muted' style='font-size:0.78rem'>{esc(r['assignee'])}</span>"
                    if r["assignee"] and r["assignee"] != r["task_owner"] else "")),
                esc(r["task_owner"]), f"{r['duration_days']} d", fmt_date(r["planned_start"]),
                fmt_date(r["planned_finish"]), esc(r["predecessors"]), pill(r["display_status"]),
                ca_cell(r["id"]),
            ])
        html(table(["No", "Activity", "Task Owner", "SLA", "Start Date", "Finish Date", "Dependency", "Status",
                    "Corrective Action"], rows))

st.caption("Status **Delayed** = planned finish date has passed but the activity is not completed. "
           "**At Risk** = planned start date has passed but the activity has not started. "
           "These flags are shown automatically; the status you chose is not changed.")

# ---------------- Panel detail aktivitas ----------------
st.markdown("#### Activity Detail")
pool = view if not view.empty else acts
ids = pool["id"].astype(int).tolist()
labels = {int(r["id"]): activity_label(r, multi_cycle) + f"  ·  {r['display_status']}" for _, r in pool.iterrows()}
open_ids = pool[pool["status"] != sch.STATUS_COMPLETED]["id"].astype(int).tolist()
default_id = st.session_state.get("activity_detail_id")
if default_id not in ids:
    default_id = open_ids[0] if open_ids else ids[0]
activity_id = st.selectbox("Select an activity", ids, index=ids.index(default_id), format_func=labels.get)
st.session_state["activity_detail_id"] = activity_id
a = acts[acts["id"] == activity_id].iloc[0]

left, right = st.columns([1.1, 1])
with left:
    info = [
        ("Phase / Stage", f"{esc(a['phase'])} · {esc(a['stage'])}"), ("Task Owner", esc(a["task_owner"])),
        ("SLA", days(a["duration_days"])), ("Dependency", esc(a["predecessors"])),
        ("Planned", f"{fmt_date(a['planned_start'])} – {fmt_date(a['planned_finish'])}"),
        ("Forecast", f"{fmt_date(a['forecast_start'])} – {fmt_date(a['forecast_finish'])}"),
        ("Actual", actual_range(a)),
        ("Status", pill(a["display_status"])),
    ]
    grid = "".join(f"<div><div class='cgi-info-label'>{k}</div><div class='cgi-info-value'>{v}</div></div>"
                   for k, v in info)
    card(activity_label(a, multi_cycle), f"<div class='cgi-info-grid' style='grid-template-columns:repeat(2,1fr)'>"
                                         f"{grid}</div>")

with right:
    with st.container(border=True):
        st.markdown("**Update Status**")
        if not can_edit:
            st.info("You do not have permission to update activities.")
        else:
            with st.form(f"update_activity_{activity_id}"):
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
                    ok, msg = db.update_activity(activity_id, status, assignee, actual_start, actual_finish,
                                                 notes, user["id"])
                    if ok:
                        flash(msg)
                        st.rerun()
                    else:
                        st.error(msg)

# ---------------- Corrective action untuk aktivitas ini ----------------
st.markdown("#### Corrective Action")
cas = cas_all[cas_all["activity_id"] == activity_id]
if cas.empty:
    st.caption("No corrective action recorded for this activity yet.")
for _, c in cas.iterrows():
    with st.container(border=True):
        h1, h2 = st.columns([4, 1])
        h1.markdown(f"**#{c['id']} · Issue:** {esc(c['issue'])}", unsafe_allow_html=True)
        h2.markdown(pill(c["status"]), unsafe_allow_html=True)
        html(f"<div><b>Corrective action / follow-up:</b> {esc(c['action'])}</div>"
             f"<div class='muted' style='font-size:0.8rem;margin-top:4px'>PIC: {esc(c['pic'] or '-')} · "
             f"Target: {fmt_date(db.to_date(c['due_date']))} · Recorded by {esc(c['created_by'] or '-')} "
             f"on {esc(c['created_at'][:16])}</div>")
        if can_edit:
            with st.expander("Edit"):
                with st.form(f"edit_ca_{c['id']}"):
                    issue = st.text_area("Issue / obstacle", value=c["issue"])
                    action = st.text_area("Corrective action / follow-up", value=c["action"])
                    e1, e2, e3 = st.columns(3)
                    pic = e1.text_input("PIC", value=c["pic"] or "")
                    due = e2.date_input("Target date", value=db.to_date(c["due_date"]) or today, format="DD/MM/YYYY")
                    ca_status = e3.selectbox("Status", db.CA_STATUSES, index=db.CA_STATUSES.index(c["status"]))
                    if st.form_submit_button("Save changes", type="primary"):
                        if not issue.strip() or not action.strip():
                            st.error("Issue and corrective action cannot be empty.")
                        else:
                            db.update_corrective_action(int(c["id"]), issue, action, pic, due, ca_status, user["id"])
                            flash("Corrective action updated.")
                            st.rerun()

if can_edit:
    with st.expander("➕ Add corrective action for this activity", expanded=cas.empty and
                     a["display_status"] in ("Delayed", "At Risk")):
        with st.form(f"add_ca_{activity_id}", clear_on_submit=True):
            issue = st.text_area("Issue / obstacle *", placeholder="What happened? Why is it late?")
            action = st.text_area("Corrective action / follow-up *", placeholder="What will be done, and by whom?")
            e1, e2 = st.columns(2)
            pic = e1.text_input("PIC", value=project["leader_name"] or "")
            due = e2.date_input("Target date", value=today, format="DD/MM/YYYY")
            if st.form_submit_button("Save corrective action", type="primary"):
                if not issue.strip() or not action.strip():
                    st.error("Issue and corrective action are required.")
                else:
                    db.add_corrective_action(project["id"], activity_id, issue, action, pic, due, user["id"])
                    flash("Corrective action saved.")
                    st.rerun()

with st.expander(f"All corrective actions in this project ({len(cas_all)})"):
    rows = [[f"#{c['id']}", wrap(f"{int(c['seq']):02d}. {esc(c['activity'])}" if c["activity"] else "-"),
             wrap(esc(c["issue"])), wrap(esc(c["action"])), esc(c["pic"] or "-"), fmt_date(db.to_date(c["due_date"])), pill(c["status"])]
            for _, c in cas_all.iterrows()]
    html(table(["ID", "Activity", "Issue", "Corrective Action", "PIC", "Target", "Status"], rows,
               empty="No corrective actions recorded."))
