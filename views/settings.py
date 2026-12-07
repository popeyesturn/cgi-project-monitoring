"""Settings — profil pengguna & preferensi tampilan (PRD: Settings)."""

import streamlit as st

import database as db
from ui import current_user, flash, page_header

user = current_user()
page_header("Settings", "Profile, password, and interface preferences.")

tab_profile, tab_password, tab_pref, tab_admin = st.tabs(
    ["👤 Profile", "🔒 Password", "🎛️ Preferences", "🗄️ Data"]
)

with tab_profile:
    with st.form("profile"):
        name = st.text_input("Full name", value=user["name"])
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

with tab_password:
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
    views = ["Planned (baseline)", "Forecast (based on actual progress)"]
    current = st.session_state.get("pref_gantt_view", views[0])
    choice = st.radio("Default Gantt Chart view", views, index=views.index(current))
    st.session_state["pref_gantt_view"] = choice
    st.caption("Preferences are kept for the current session. "
               "Light/dark theme can be changed from the ⋮ menu (top right) → Settings.")

with tab_admin:
    st.markdown("##### SOP activity template (master data)")
    st.dataframe(db.get_templates(), hide_index=True)
    st.markdown("##### Users")
    st.dataframe(db.get_users(), hide_index=True)

    if user["role"] == db.ROLE_HR:
        st.markdown("##### Reset demo data")
        st.caption("Deletes ALL projects and restores the demo accounts and sample projects.")
        sure = st.checkbox("I understand that all data will be reset.")
        if st.button("Reset database", disabled=not sure):
            db.reset_database()
            st.session_state.clear()
            st.rerun()
