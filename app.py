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
from ui import inject_css

st.set_page_config(page_title="CGI Project Scheduling & Monitoring", page_icon="📊", layout="wide")


# Naikkan angka versi ini setiap kali struktur database berubah,
# supaya database online otomatis diperbarui setelah upload ke GitHub.
SCHEMA_VERSION = 2


@st.cache_resource
def setup_database(version: int):
    db.init_db()
    return version


setup_database(SCHEMA_VERSION)


def login_page():
    inject_css()
    _, center, _ = st.columns([1, 1.3, 1])
    with center:
        st.markdown("## 📊 CGI Creative Lab")
        st.markdown("#### Project Scheduling & Monitoring System")
        st.write("")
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
| CEO | ceo@cgi.id | ceo123 |
| Head of HR | hr@cgi.id | hr123 |
| Project Leader | andi@cgi.id | pl123 |
| Project Leader | dewi@cgi.id | pl123 |
"""
            )


def logout():
    st.session_state.clear()
    st.rerun()


user = st.session_state.get("user")

if user is None:
    navigation = st.navigation([st.Page(login_page, title="Login", icon=":material/login:")])
else:
    with st.sidebar:
        st.markdown(f"**{user['name']}**  \n{user['role']}")
        if st.button("Log out", icon=":material/logout:"):
            logout()
    navigation = st.navigation([
        st.Page("views/dashboard.py", title="Dashboard", icon=":material/dashboard:", default=True),
        st.Page("views/projects.py", title="Projects", icon=":material/folder_open:"),
        st.Page("views/gantt.py", title="Gantt Chart", icon=":material/view_timeline:"),
        st.Page("views/activities.py", title="Activities", icon=":material/task_alt:"),
        st.Page("views/settings.py", title="Settings", icon=":material/settings:"),
    ])

navigation.run()
