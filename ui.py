"""
ui.py
=====
"Design system" aplikasi: warna, status pill, kartu, tabel HTML, header halaman,
breadcrumb, notifikasi, dan pemilih proyek. Semua halaman memakai komponen dari sini
supaya tampilannya konsisten (mengikuti panduan desain prototype Figma).
"""

from html import escape
from pathlib import Path

import streamlit as st

import database as db

ASSETS = Path(__file__).parent / "assets"

# ---------------- Palet warna (dari prompt Figma) ----------------
PLUM = "#342756"        # primary
PURPLE = "#7963A6"      # secondary
LAVENDER = "#B7A7D9"    # accent
SOFT = "#F2EEFA"        # soft background
BG = "#FAF9FC"          # main background
BORDER = "#E5E0ED"
TEXT = "#282333"
MUTED = "#70677F"

# (warna teks, warna latar) untuk status pill
PILL_COLORS = {
    "Completed": ("#17663A", "#DDF5E5"),
    "Completed Late": ("#17663A", "#DDF5E5"),
    "Resolved": ("#17663A", "#DDF5E5"),
    "In Progress": ("#855300", "#FCECCB"),
    "Not Started": ("#49366F", "#EAE4F5"),
    "Delayed": ("#A32929", "#FCE4E4"),
    "Open": ("#A32929", "#FCE4E4"),
    "At Risk": ("#9A3412", "#FFEDD5"),
    "On Track": ("#49366F", "#EAE4F5"),
}

# Warna batang Gantt Chart
BAR_COLORS = {
    "Completed": "#3FA86B",
    "In Progress": "#E3A008",
    "Not Started": LAVENDER,
    "At Risk": "#F08A3C",
    "Delayed": "#D64545",
}

CSS = f"""
<style>
[data-testid="stAppViewContainer"], [data-testid="stMain"] {{ background: {BG}; }}
[data-testid="stSidebar"] {{ background: #FFFFFF; border-right: 1px solid {BORDER}; }}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 1.2rem; max-width: 1400px; }}
h1, h2, h3, h4 {{ color: {TEXT}; }}
h1 {{ font-size: 1.9rem !important; font-weight: 700 !important; padding-top: 0.2rem !important; }}
button[kind="primary"], [data-testid="stBaseButton-primary"],
button[kind="primaryFormSubmit"], [data-testid="stBaseButton-primaryFormSubmit"] {{
    background: {PLUM} !important; border-color: {PLUM} !important; color: #fff !important; }}
[data-testid="stExpander"] details {{ background: #fff; border: 1px solid {BORDER}; border-radius: 12px; }}
[data-testid="stVerticalBlockBorderWrapper"] {{ border-color: {BORDER} !important; }}
div[data-testid="stTabs"] button[aria-selected="true"] p {{ color: {PLUM}; font-weight: 600; }}

.cgi-crumb {{ color: {MUTED}; font-size: 0.85rem; }}
.cgi-crumb b {{ color: {PLUM}; font-weight: 600; }}
.cgi-sub {{ color: {MUTED}; font-size: 0.95rem; margin-top: -0.6rem; margin-bottom: 0.6rem; }}
.cgi-user {{ display: flex; align-items: center; justify-content: flex-end; gap: 10px; }}
.cgi-avatar {{ width: 34px; height: 34px; border-radius: 50%; background: {PLUM}; color: #fff;
    display: inline-flex; align-items: center; justify-content: center; font-weight: 600; font-size: 0.8rem; }}
.cgi-user-name {{ font-weight: 600; color: {TEXT}; font-size: 0.9rem; line-height: 1.1; }}
.cgi-user-role {{ color: {MUTED}; font-size: 0.78rem; }}

.cgi-card {{ background: #fff; border: 1px solid {BORDER}; border-radius: 14px; padding: 18px 20px;
    margin-bottom: 14px; }}
.cgi-card-title {{ font-weight: 650; color: {TEXT}; font-size: 1.02rem; margin-bottom: 10px; }}
.cgi-stat {{ background: #fff; border: 1px solid {BORDER}; border-radius: 14px; padding: 16px 18px;
    border-left: 5px solid {PLUM}; margin-bottom: 12px; }}
.cgi-stat-label {{ color: {MUTED}; font-size: 0.85rem; }}
.cgi-stat-value {{ color: {TEXT}; font-size: 1.7rem; font-weight: 700; line-height: 1.3; }}
.cgi-stat-note {{ color: {MUTED}; font-size: 0.78rem; }}

.pill {{ display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 0.74rem; max-width: 100%;
    font-weight: 600; white-space: nowrap; }}
.cgi-bar {{ background: {SOFT}; border-radius: 999px; height: 8px; width: 100%; min-width: 70px; }}
.cgi-bar > div {{ background: {PLUM}; height: 8px; border-radius: 999px; }}
.cgi-bar-wrap {{ display: flex; align-items: center; gap: 8px; }}
.cgi-bar-wrap span {{ font-size: 0.8rem; color: {MUTED}; min-width: 34px; }}

.cgi-table-wrap {{ width: 100%; overflow-x: auto; }}
.cgi-table {{ width: 100%; border-collapse: collapse; font-size: 0.86rem; border: none !important; margin: 0; }}
.cgi-table th, .cgi-table td {{ border-left: none !important; border-right: none !important; border-top: none !important; }}
.cgi-table th {{ text-align: left; color: {MUTED}; font-weight: 600; font-size: 0.78rem; text-transform: uppercase;
    letter-spacing: 0.02em; padding: 9px 10px; border-bottom: 1px solid {BORDER}; background: {SOFT}; }}
.cgi-table td {{ padding: 9px 10px; border-bottom: 1px solid {BORDER}; color: {TEXT}; vertical-align: middle;
    white-space: nowrap; }}
.cgi-table td .wrap {{ white-space: normal; min-width: 200px; }}
.cgi-table tr.group td {{ background: {SOFT}; color: {PLUM}; font-weight: 650; font-size: 0.8rem;
    text-transform: uppercase; letter-spacing: 0.03em; }}
.cgi-table tr.subgroup td {{ background: #FCFBFE; color: {PURPLE}; font-weight: 600; font-size: 0.82rem; }}
.cgi-table .muted {{ color: {MUTED}; }}
.cgi-table .overdue {{ color: #A32929; font-size: 0.75rem; }}

.cgi-list-item {{ display: flex; gap: 12px; padding: 9px 0; border-bottom: 1px solid {BORDER}; }}
.cgi-list-item:last-child {{ border-bottom: none; }}
.cgi-date {{ min-width: 48px; text-align: center; background: {SOFT}; border-radius: 10px; padding: 4px 6px;
    color: {PLUM}; font-weight: 700; line-height: 1.1; }}
.cgi-date small {{ display: block; font-weight: 500; font-size: 0.7rem; color: {PURPLE}; }}
.cgi-dot {{ width: 10px; height: 10px; border-radius: 50%; background: {PURPLE}; margin-top: 6px; flex-shrink: 0; }}
.cgi-item-title {{ color: {TEXT}; font-weight: 600; font-size: 0.88rem; }}
.cgi-item-meta {{ color: {MUTED}; font-size: 0.78rem; }}
.cgi-info-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px 22px; }}
.cgi-info-label {{ color: {MUTED}; font-size: 0.78rem; }}
.cgi-info-value {{ color: {TEXT}; font-weight: 600; font-size: 0.92rem; }}
.cgi-table-head {{ color: {MUTED}; font-weight: 600; font-size: 0.78rem; text-transform: uppercase; }}
.muted {{ color: {MUTED}; }}
</style>
"""


# ---------------- Komponen kecil ----------------
def esc(value) -> str:
    return escape("" if value is None else str(value))


def fmt_date(d) -> str:
    return d.strftime("%d %b %Y") if d else "-"


def pill(status: str) -> str:
    fg, bg = PILL_COLORS.get(status, (MUTED, SOFT))
    return f"<span class='pill' style='color:{fg};background:{bg}'>{esc(status)}</span>"


def progress_bar(pct) -> str:
    pct = max(0, min(100, float(pct or 0)))
    return (f"<div class='cgi-bar-wrap'><div class='cgi-bar'><div style='width:{pct:.0f}%'></div></div>"
            f"<span>{pct:.0f}%</span></div>")


def html(markup: str):
    """Menampilkan potongan HTML (satu baris, supaya tidak dibaca sebagai blok kode oleh Markdown)."""
    st.markdown(markup.replace("\n", " "), unsafe_allow_html=True)


def card(title: str, body: str):
    html(f"<div class='cgi-card'><div class='cgi-card-title'>{esc(title)}</div>{body}</div>")


def stat_card(label: str, value, note: str = "", color: str = PLUM):
    html(f"<div class='cgi-stat' style='border-left-color:{color}'><div class='cgi-stat-label'>{esc(label)}</div>"
         f"<div class='cgi-stat-value'>{esc(value)}</div><div class='cgi-stat-note'>{esc(note)}</div></div>")


def table(headers, rows, empty="No data.") -> str:
    """
    headers: list judul kolom
    rows   : list baris; tiap baris = list sel HTML, ATAU ("group"/"subgroup", teks) untuk baris judul grup
    """
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = []
    for r in rows:
        if isinstance(r, tuple):
            body.append(f"<tr class='{r[0]}'><td colspan='{len(headers)}'>{esc(r[1])}</td></tr>")
        else:
            body.append("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>")
    if not rows:
        body.append(f"<tr><td colspan='{len(headers)}' class='muted'>{esc(empty)}</td></tr>")
    return (f"<div class='cgi-table-wrap'><table class='cgi-table'><thead><tr>{head}</tr></thead>"
            f"<tbody>{''.join(body)}</tbody></table></div>")


def initials(name: str) -> str:
    words = [w for w in (name or "?").split() if w[:1].isalnum()]
    caps = [w for w in words if w[0].isupper() or w[0].isdigit()] or words
    return "".join(w[0] for w in caps[:2]).upper() or "?"


def wrap(text_html: str) -> str:
    """Sel tabel yang boleh turun baris (untuk teks panjang)."""
    return f"<div class='wrap'>{text_html}</div>"


def days(n) -> str:
    return f"{n} day" if int(n) == 1 else f"{n} days"


def actual_range(r) -> str:
    if not r["actual_start"]:
        return "-"
    end = fmt_date(r["actual_finish"]) if r["actual_finish"] else "ongoing"
    return f"{fmt_date(r['actual_start'])} – {end}"


def current_user():
    return st.session_state.get("user")


def flash(message: str):
    """Simpan pesan sukses agar tetap tampil setelah halaman di-refresh (st.rerun)."""
    st.session_state["flash"] = message


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


# ---------------- Header halaman (breadcrumb + notifikasi + user) ----------------
def _notifications():
    acts = db.get_all_activities()
    issues = acts[acts["display_status"].isin(["Delayed", "At Risk"])]
    label = f"🔔 {len(issues)}" if len(issues) else "🔔"
    with st.popover(label):
        st.markdown("**Notifications**")
        if issues.empty:
            st.caption("All activities are on schedule.")
        for _, r in issues.head(12).iterrows():
            html(f"<div class='cgi-list-item'><div class='cgi-dot' style='background:"
                 f"{BAR_COLORS[r['display_status']]}'></div><div><div class='cgi-item-title'>{esc(r['name'])}</div>"
                 f"<div class='cgi-item-meta'>{esc(r['project_name'])} · planned finish "
                 f"{fmt_date(r['planned_finish'])}</div></div><div style='margin-left:auto'>"
                 f"{pill(r['display_status'])}</div></div>")


def page_header(title: str, subtitle: str = "", crumbs=None):
    """Bagian atas setiap halaman: breadcrumb, notifikasi, profil user, judul."""
    inject_css()
    if "flash" in st.session_state:
        st.toast(st.session_state.pop("flash"), icon="✅")
    user = current_user()
    crumbs = crumbs or [title]
    trail = " / ".join(["CGI Creative Lab"] + [esc(c) for c in crumbs[:-1]] + [f"<b>{esc(crumbs[-1])}</b>"])

    left, bell, right = st.columns([6, 0.8, 2.2], vertical_alignment="center")
    with left:
        html(f"<div class='cgi-crumb'>{trail}</div>")
    with bell:
        _notifications()
    with right:
        if user:
            html(f"<div class='cgi-user'><div style='text-align:right'><div class='cgi-user-name'>"
                 f"{esc(user['name'])}</div><div class='cgi-user-role'>{esc(user['role'])}</div></div>"
                 f"<span class='cgi-avatar'>{esc(initials(user['name']))}</span></div>")
    st.title(title)
    if subtitle:
        html(f"<div class='cgi-sub'>{esc(subtitle)}</div>")


def select_project(label: str = "Project"):
    """
    Dropdown pemilih proyek. Proyek yang dipilih disimpan di session_state
    sehingga tetap terpilih saat pindah halaman (Projects → Gantt → Activities).
    """
    overview = db.get_projects_overview()
    if overview.empty:
        st.info("No projects yet. Create one on the **Projects** page.")
        return None

    ids = overview["id"].astype(int).tolist()
    names = dict(zip(ids, overview["Project"]))
    clients = dict(zip(ids, overview["Client"]))
    status = dict(zip(ids, overview["Status"]))
    selected = st.session_state.get("selected_project_id")
    index = ids.index(selected) if selected in ids else 0

    project_id = st.selectbox(
        label, ids, index=index,
        format_func=lambda i: f"{names[i]}  ·  {clients[i]}  ·  {status[i]}",
    )
    st.session_state["selected_project_id"] = project_id
    return db.get_project(project_id)


def activity_label(r, multi_cycle: bool) -> str:
    tag = f" (Cycle {r['cycle']})" if multi_cycle and r["phase"] == db.REPEATED_PHASE else ""
    return f"{r['seq']:02d}. {r['name']}{tag}"


def stage_header(r, multi_cycle: bool) -> str:
    """Judul sub-bagian, mis. 'C. Strategy & Planning' (+ siklus untuk kontrak 3 bulan)."""
    letter = STAGE_LETTERS.get(r["stage"], "")
    tag = f" · Cycle {r['cycle']}" if multi_cycle and r["phase"] == db.REPEATED_PHASE else ""
    return f"{letter}. {r['stage']}{tag}" if letter else f"{r['stage']}{tag}"


STAGE_LETTERS = {
    "Administration & Agreement": "A",
    "Onboarding & Asset Collection": "B",
    "Strategy & Planning": "C",
    "Content Brief & Approval": "D",
    "Production & Editing": "E",
    "Preview, Revision & Posting": "F",
    "Reporting & Evaluation": "G",
}
PHASE_TITLES = {"Pre-Project": "Phase 1 — Pre-Project", "Project": "Phase 2 — Project",
                "Post-Project": "Phase 3 — Post-Project"}
