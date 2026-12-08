"""Settings — profil pengguna & preferensi tampilan (PRD: Settings)."""

import streamlit as st

import database as db
from ui import (PHASE_TITLES, card, current_user, esc, flash, html, initials, page_header, stage_header, wrap,
                table)

user = current_user()
page_header("Settings", "User profile and interface preferences.", ["Settings"])

tab_profile, tab_pref, tab_data = st.tabs(["User Profile", "Preferences", "Data"])

with tab_profile:
    left, right = st.columns([1, 2])
    with left:
        html(f"<div class='cgi-card' style='text-align:center'><span class='cgi-avatar' style='width:72px;"
             f"height:72px;font-size:1.5rem'>{esc(initials(user['name']))}</span>"
             f"<div class='cgi-user-name' style='margin-top:10px;font-size:1.05rem'>{esc(user['name'])}</div>"
             f"<div class='cgi-user-role'>{esc(user['role'])}</div>"
             f"<div class='muted' style='font-size:0.8rem;margin-top:6px'>{esc(user['email'])}</div></div>")
    with right:
        with st.container(border=True):
            st.markdown("**Profile**")
            with st.form("profile"):
                name = st.text_input("Display name", value=user["name"])
                email = st.text_input("Email", value=user["email"])
                st.text_input("Role", value=user["role"], disabled=True)
                if st.form_submit_button("Save profile", type="primary"):
                    try:
                        db.update_profile(user["id"], name, email)
                    except Exception:
                        st.error("This email is already used by another account.")
                    else:
                        st.session_state["user"] = db.get_user(user["id"])
                        flash("Profile updated.")
                        st.rerun()
        with st.container(border=True):
            st.markdown("**Change password**")
            with st.form("password", clear_on_submit=True):
                old = st.text_input("Current password", type="password")
                new = st.text_input("New password", type="password")
                confirm = st.text_input("Confirm new password", type="password")
                if st.form_submit_button("Change password", type="primary"):
                    if new != confirm:
                        st.error("New passwords do not match.")
                    else:
                        ok, msg = db.change_password(user["id"], old, new)
                        (st.success if ok else st.error)(msg)

with tab_pref:
    with st.container(border=True):
        st.markdown("**Gantt Chart defaults**")
        scales = ["Day", "Week", "Month"]
        scale = st.radio("Default timeline view", scales,
                         index=scales.index(st.session_state.get("pref_gantt_scale", "Week")), horizontal=True)
        views = ["Planned", "Forecast"]
        view = st.radio("Default schedule", views,
                        index=views.index(st.session_state.get("pref_gantt_view", "Planned")), horizontal=True)
        st.session_state["pref_gantt_scale"] = scale
        st.session_state["pref_gantt_view"] = view
        st.caption("Preferences are kept until you log out.")

with tab_data:
    templates = db.get_templates()
    rows, phase, stage = [], None, None
    for _, r in templates.iterrows():
        if r["phase"] != phase:
            phase, stage = r["phase"], None
            rows.append(("group", PHASE_TITLES.get(phase, phase)))
        sh = stage_header({"stage": r["stage"], "phase": r["phase"], "cycle": 1}, False)
        if sh != stage:
            stage = sh
            rows.append(("subgroup", sh))
        rows.append([f"{r['id']:02d}", wrap(esc(r["name"])), esc(r["task_owner"]), f"{r['duration_days']} d",
                     esc(r["predecessors"])])
    card("Workflow Template — CGI Social Media Management SOP",
         table(["No", "Activity", "Task Owner", "SLA", "Dependency"], rows))

    users = db.get_users()
    card("Users", table(["Name", "Email", "Role"],
                        [[esc(u["name"]), esc(u["email"]), esc(u["role"])] for _, u in users.iterrows()]))

    with st.container(border=True):
        st.markdown("**Reset demo data**")
        st.caption("Deletes ALL projects and restores the demo accounts and sample projects.")
        sure = st.checkbox("I understand that all data will be reset.")
        if st.button("Reset database", disabled=not sure):
            db.reset_database()
            st.session_state.clear()
            st.rerun()
