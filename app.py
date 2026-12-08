"""
app.py — file utama aplikasi.
Jalankan dengan:   streamlit run app.py

Alur:
1. Database disiapkan (tabel + data awal) satu kali saat aplikasi start.
2. Jika belum login -> tampilkan halaman Login.
3. Jika sudah login -> tampilkan menu: Dashboard, Projects, Gantt Chart, Activities, Settings.
"""

import streamlit as st

import database as db
from ui import ASSETS, MUTED, PLUM, esc, html, initials, inject_css

st.set_page_config(page_title="CGI Project Scheduling & Monitoring", page_icon=str(ASSETS / "logo_icon.png"),
                   layout="wide")

# Naikkan angka versi ini setiap kali struktur database / data awal berubah,
# supaya database online otomatis diperbarui setelah upload ke GitHub.
SCHEMA_VERSION = 4


@st.cache_resource
def setup_database(version: int):
    db.init_db()
    return version


setup_database(SCHEMA_VERSION)
st.logo(str(ASSETS / "logo.png"), icon_image=str(ASSETS / "logo_icon.png"))


def login_page():
    inject_css()
    _, center, _ = st.columns([1, 1.15, 1])
    with center:
        st.write("")
        st.image(str(ASSETS / "logo.png"), width=300)
        html(f"<h3 style='margin-bottom:0;color:{PLUM}'>Project Scheduling & Monitoring</h3>"
             f"<p style='color:{MUTED};margin-top:4px'>Sign in to manage and monitor CGI Creative Lab projects.</p>")
        with st.container(border=True):
            with st.form("login_form"):
                email = st.text_input("Email", placeholder="name@cgi.id")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Sign in", type="primary")
            if submitted:
                user = db.authenticate(email, password)
                if user:
                    st.session_state["user"] = user
                    st.rerun()
                else:
                    st.error("Incorrect email or password.")

        with st.expander("Demo accounts"):
            st.markdown(
                """
| Role | Email | Password |
|---|---|---|
| CEO | ceo@cgi.id | ceo2026 |
| Head of HR | hr@cgi.id | hr2026 |
| Project Leader 1 | leader1@cgi.id | leader1-2026 |
| Project Leader 2 | leader2@cgi.id | leader2-2026 |
"""
            )


user = st.session_state.get("user")

if user is None:
    navigation = st.navigation([st.Page(login_page, title="Login", icon=":material/login:")])
else:
    navigation = st.navigation([
        st.Page("views/dashboard.py", title="Dashboard", icon=":material/dashboard:", default=True),
        st.Page("views/projects.py", title="Projects", icon=":material/folder_open:"),
        st.Page("views/gantt.py", title="Gantt Chart", icon=":material/view_timeline:"),
        st.Page("views/activities.py", title="Activities", icon=":material/task_alt:"),
        st.Page("views/settings.py", title="Settings", icon=":material/settings:"),
    ])
    with st.sidebar:
        st.divider()
        html(f"<div style='display:flex;gap:10px;align-items:center'><span class='cgi-avatar'>"
             f"{esc(initials(user['name']))}</span><div><div class='cgi-user-name'>{esc(user['name'])}</div>"
             f"<div class='cgi-user-role'>{esc(user['role'])}</div></div></div>")
        st.write("")
        if st.button("Log out", icon=":material/logout:"):
            st.session_state.clear()
            st.rerun()

navigation.run()
