"""
ui.py
=====
Komponen tampilan yang dipakai berulang di beberapa halaman
(warna status, pemilih proyek, format tanggal, CSS).
"""

import streamlit as st

import database as db

# Warna tiap status (dipakai di tabel & Gantt Chart)
STATUS_COLORS = {
    "Completed": "#16a34a",
    "Completed Late": "#65a30d",
    "On Track": "#2563eb",
    "Ongoing": "#2563eb",
    "In Progress": "#2563eb",
    "At Risk": "#f59e0b",
    "Delayed": "#dc2626",
    "Not Started": "#9ca3af",
}

STATUS_ICONS = {
    "Completed": "🟢",
    "Completed Late": "🟢",
    "On Track": "🔵",
    "Ongoing": "🔵",
    "In Progress": "🔵",
    "At Risk": "🟠",
    "Delayed": "🔴",
    "Not Started": "⚪",
    "Open": "🔴",
    "Resolved": "🟢",
}


def badge(status: str) -> str:
    """Teks status dengan ikon warna, mis. '🔴 Delayed'."""
    return f"{STATUS_ICONS.get(status, '')} {status}".strip()


def fmt_date(d) -> str:
    return d.strftime("%d %b %Y") if d else "-"


def inject_css():
    st.markdown(
        """
        <style>
        .block-container {padding-top: 2rem;}
        div[data-testid="stMetric"] {
            background: #f8fafc; border: 1px solid #e2e8f0;
            border-radius: 12px; padding: 14px 16px;
        }
        .muted {color: #64748b; font-size: 0.9rem;}
        </style>
        """,
        unsafe_allow_html=True,
    )


def current_user():
    return st.session_state.get("user")


def flash(message: str):
    """Simpan pesan sukses agar tetap tampil setelah halaman di-refresh (st.rerun)."""
    st.session_state["flash"] = message


def page_header(title: str, subtitle: str = ""):
    inject_css()
    if "flash" in st.session_state:
        st.toast(st.session_state.pop("flash"), icon="✅")
    st.title(title)
    if subtitle:
        st.markdown(f"<span class='muted'>{subtitle}</span>", unsafe_allow_html=True)
    if current_user() and current_user()["role"] == db.ROLE_CEO:
        st.caption("👁️ You have view-only access (CEO).")


def select_project(label: str = "Select project"):
    """
    Dropdown pemilih proyek. Proyek yang dipilih disimpan di session_state
    sehingga tetap terpilih saat pindah halaman (Projects → Gantt → Activities).
    Return: dict proyek atau None.
    """
    overview = db.get_projects_overview()
    if overview.empty:
        st.info("No projects yet. Create one on the **Projects** page.")
        return None

    ids = overview["id"].astype(int).tolist()
    names = dict(zip(ids, overview["Project"]))
    status = dict(zip(ids, overview["Status"]))
    selected = st.session_state.get("selected_project_id")
    index = ids.index(selected) if selected in ids else 0

    project_id = st.selectbox(
        label, ids, index=index,
        format_func=lambda i: f"{names[i]}  ·  {badge(status[i])}",
    )
    st.session_state["selected_project_id"] = project_id
    return db.get_project(project_id)
