"""
database.py
===========
Semua yang berhubungan dengan DATABASE ada di sini:
1. Membuat tabel (schema)          -> init_db()
2. Mengisi data awal (seed)        -> user, 28 aktivitas SOP, proyek contoh
3. Fungsi CRUD yang dipakai halaman (project, activity, corrective action, log)

Database yang dipakai: SQLite (satu file: data/cgi_pm.db).
SQLite sudah bawaan Python, jadi tidak perlu install server database apa pun.
"""

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

import scheduler as sch
from auth import hash_password, verify_password
from sop_data import SOP_ACTIVITIES, SOP_DEPENDENCIES

DB_PATH = Path(__file__).parent / "data" / "cgi_pm.db"
TZ = ZoneInfo("Asia/Jakarta")

# Role pengguna (sesuai Target Users di PRD)
ROLE_CEO = "CEO"
ROLE_HR = "Head of HR"
ROLE_PL = "Project Leader"
ROLES = [ROLE_CEO, ROLE_HR, ROLE_PL]

CA_STATUSES = ["Open", "In Progress", "Resolved"]


# ---------------------------------------------------------------------------
# Utilitas
# ---------------------------------------------------------------------------
def today() -> date:
    """Tanggal hari ini menurut zona waktu Jakarta (WIB)."""
    return datetime.now(TZ).date()


def now_str() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")


def to_date(value):
    """Mengubah teks 'YYYY-MM-DD' dari database menjadi objek date."""
    if value is None or value == "" or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def get_conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ---------------------------------------------------------------------------
# 1. SCHEMA
# ---------------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    email           TEXT NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    role            TEXT NOT NULL CHECK (role IN ('CEO', 'Head of HR', 'Project Leader')),
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS activity_templates (
    id              INTEGER PRIMARY KEY,          -- = nomor aktivitas di SOP
    phase           TEXT NOT NULL,                -- Pre-Project / Project / Post-Project
    stage           TEXT NOT NULL,                -- mis. Administration & Agreement
    name            TEXT NOT NULL,
    task_owner      TEXT NOT NULL,
    duration_days   INTEGER NOT NULL CHECK (duration_days > 0)
);

CREATE TABLE IF NOT EXISTS template_dependencies (
    template_id     INTEGER NOT NULL REFERENCES activity_templates(id),
    predecessor_id  INTEGER NOT NULL REFERENCES activity_templates(id),
    PRIMARY KEY (template_id, predecessor_id)
);

CREATE TABLE IF NOT EXISTS projects (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    name                 TEXT NOT NULL,
    client_name          TEXT NOT NULL,
    description          TEXT,
    leader_id            INTEGER REFERENCES users(id),     -- (versi lama, tidak dipakai lagi)
    leader_name          TEXT,                             -- nama Project Leader (diketik bebas)
    team_members         TEXT,
    start_date           TEXT NOT NULL,
    planned_finish_date  TEXT,
    cycles               INTEGER NOT NULL DEFAULT 1,   -- 1 = satu siklus, 3 = kontrak 3 bulan
    created_by           INTEGER REFERENCES users(id),
    created_at           TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS project_activities (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id      INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    template_id     INTEGER REFERENCES activity_templates(id),
    seq             INTEGER NOT NULL,                  -- urutan aktivitas di proyek (1..N)
    cycle           INTEGER NOT NULL DEFAULT 1,        -- siklus ke- (untuk fase Project yang diulang)
    phase           TEXT NOT NULL,
    stage           TEXT NOT NULL,
    name            TEXT NOT NULL,
    task_owner      TEXT NOT NULL,
    assignee        TEXT,
    duration_days   INTEGER NOT NULL,
    planned_start   TEXT NOT NULL,
    planned_finish  TEXT NOT NULL,
    actual_start    TEXT,
    actual_finish   TEXT,
    status          TEXT NOT NULL DEFAULT 'Not Started'
                    CHECK (status IN ('Not Started', 'In Progress', 'Completed')),
    notes           TEXT,
    updated_at      TEXT
);

CREATE TABLE IF NOT EXISTS activity_dependencies (
    activity_id     INTEGER NOT NULL REFERENCES project_activities(id) ON DELETE CASCADE,
    predecessor_id  INTEGER NOT NULL REFERENCES project_activities(id) ON DELETE CASCADE,
    PRIMARY KEY (activity_id, predecessor_id)
);

CREATE TABLE IF NOT EXISTS corrective_actions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id      INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    activity_id     INTEGER REFERENCES project_activities(id) ON DELETE CASCADE,
    issue           TEXT NOT NULL,
    action          TEXT NOT NULL,
    pic             TEXT,
    due_date        TEXT,
    status          TEXT NOT NULL DEFAULT 'Open'
                    CHECK (status IN ('Open', 'In Progress', 'Resolved')),
    created_by      INTEGER REFERENCES users(id),
    created_at      TEXT NOT NULL,
    resolved_at     TEXT
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id      INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    user_id         INTEGER REFERENCES users(id),
    message         TEXT NOT NULL,
    created_at      TEXT NOT NULL
);
"""

# Akun demo (bisa diganti lewat halaman Settings)
# Nama sengaja dibuat umum (bukan nama orang fiktif); bisa diganti di halaman Settings.
DEMO_USERS = [
    ("Chief Executive Officer", "ceo@cgi.id", "ceo2026", ROLE_CEO),
    ("Head of HR", "hr@cgi.id", "hr2026", ROLE_HR),
    ("Project Leader", "leader@cgi.id", "leader2026", ROLE_PL),   # satu akun bersama untuk semua Project Leader
]
# Akun demo versi lama -> diganti otomatis ke akun baru di atas
# (email lama, password lama) -> email baru. Akun Project Leader lama digabung menjadi satu.
OLD_DEMO_ACCOUNTS = [
    ("ceo@cgi.id", "ceo123", "ceo@cgi.id"),
    ("hr@cgi.id", "hr123", "hr@cgi.id"),
    ("andi@cgi.id", "pl123", "leader@cgi.id"),
    ("leader1@cgi.id", "leader1-2026", "leader@cgi.id"),
    ("dewi@cgi.id", "pl123", "leader@cgi.id"),
    ("leader2@cgi.id", "leader2-2026", "leader@cgi.id"),
]


def _migrate(conn):
    """
    Menambahkan kolom baru ke database lama (versi sebelumnya) tanpa menghapus data.
    """
    def columns(table):
        return {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}

    if "cycles" not in columns("projects"):
        conn.execute("ALTER TABLE projects ADD COLUMN cycles INTEGER NOT NULL DEFAULT 1")
    if "cycle" not in columns("project_activities"):
        conn.execute("ALTER TABLE project_activities ADD COLUMN cycle INTEGER NOT NULL DEFAULT 1")
    if "leader_name" not in columns("projects"):
        conn.execute("ALTER TABLE projects ADD COLUMN leader_name TEXT")
        conn.execute("""UPDATE projects SET leader_name =
                        (SELECT name FROM users WHERE users.id = projects.leader_id)""")

    # Perbarui akun demo lama (email & password lama) ke akun demo baru
    new_by_email = {email: (name, pwd) for name, email, pwd, _ in DEMO_USERS}
    for old_email, old_pwd, new_email in OLD_DEMO_ACCOUNTS:
        row = conn.execute("SELECT id, password_hash FROM users WHERE email = ?", (old_email,)).fetchone()
        if not row or not verify_password(old_pwd, row["password_hash"]):
            continue
        target = conn.execute("SELECT id FROM users WHERE email = ?", (new_email,)).fetchone()
        if target and target["id"] != row["id"]:
            # Akun tujuan sudah ada -> pindahkan riwayat ke akun tujuan, lalu hapus akun lama
            for table, col in [("projects", "created_by"), ("projects", "leader_id"),
                               ("corrective_actions", "created_by"), ("activity_logs", "user_id")]:
                conn.execute(f"UPDATE {table} SET {col} = ? WHERE {col} = ?", (target["id"], row["id"]))
            conn.execute("DELETE FROM users WHERE id = ?", (row["id"],))
        else:
            name, pwd = new_by_email[new_email]
            conn.execute("UPDATE users SET email = ?, name = CASE WHEN ? = 'leader@cgi.id' THEN ? ELSE name END, "
                         "password_hash = ? WHERE id = ?",
                         (new_email, new_email, name, hash_password(pwd), row["id"]))


def init_db(with_demo_projects: bool = True):
    """Membuat tabel + mengisi data awal jika database masih kosong."""
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)

        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            for name, email, pwd, role in DEMO_USERS:
                conn.execute(
                    "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (?,?,?,?,?)",
                    (name, email, hash_password(pwd), role, now_str()),
                )

        if conn.execute("SELECT COUNT(*) FROM activity_templates").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO activity_templates (id, phase, stage, name, task_owner, duration_days) VALUES (?,?,?,?,?,?)",
                SOP_ACTIVITIES,
            )
            for template_id, preds in SOP_DEPENDENCIES.items():
                for p in preds:
                    conn.execute(
                        "INSERT INTO template_dependencies (template_id, predecessor_id) VALUES (?,?)",
                        (template_id, p),
                    )

    if with_demo_projects and count_projects() == 0:
        seed_demo_projects()


# ---------------------------------------------------------------------------
# 2. USERS
# ---------------------------------------------------------------------------
def authenticate(email: str, password: str):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE lower(email) = lower(?)", (email.strip(),)).fetchone()
    if row and verify_password(password, row["password_hash"]):
        return {k: row[k] for k in ("id", "name", "email", "role")}
    return None


def get_user(user_id: int):
    with get_conn() as conn:
        row = conn.execute("SELECT id, name, email, role FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def get_users(role: str | None = None) -> pd.DataFrame:
    sql = "SELECT id, name, email, role FROM users"
    params = ()
    if role:
        sql += " WHERE role = ?"
        params = (role,)
    with get_conn() as conn:
        return pd.read_sql_query(sql + " ORDER BY name", conn, params=params)


def update_profile(user_id: int, name: str, email: str):
    with get_conn() as conn:
        conn.execute("UPDATE users SET name = ?, email = ? WHERE id = ?", (name.strip(), email.strip(), user_id))


def change_password(user_id: int, old_password: str, new_password: str) -> tuple[bool, str]:
    with get_conn() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row or not verify_password(old_password, row["password_hash"]):
            return False, "Current password is incorrect."
        if len(new_password) < 6:
            return False, "New password must be at least 6 characters."
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new_password), user_id))
    return True, "Password updated."


# ---------------------------------------------------------------------------
# Hak akses (role-based access)
# ---------------------------------------------------------------------------
# Saat ini SEMUA role (CEO, Head of HR, Project Leader) mendapat akses penuh.
# Jika nanti ingin dibatasi, cukup ubah dua fungsi di bawah ini.
def can_create_project(user) -> bool:
    return user["role"] in ROLES


def can_edit_project(user, project) -> bool:
    return user["role"] in ROLES


# ---------------------------------------------------------------------------
# 3. LOG AKTIVITAS (untuk "Recent Activity" di dashboard)
# ---------------------------------------------------------------------------
def add_log(conn, project_id, user_id, message):
    conn.execute(
        "INSERT INTO activity_logs (project_id, user_id, message, created_at) VALUES (?,?,?,?)",
        (project_id, user_id, message, now_str()),
    )


def get_recent_logs(limit: int = 10, project_id: int | None = None) -> pd.DataFrame:
    sql = """
        SELECT l.created_at AS "Time", u.name AS "User", p.name AS "Project", l.message AS "Activity"
        FROM activity_logs l
        LEFT JOIN users u ON u.id = l.user_id
        LEFT JOIN projects p ON p.id = l.project_id
    """
    params = []
    if project_id:
        sql += " WHERE l.project_id = ?"
        params.append(project_id)
    sql += " ORDER BY l.id DESC LIMIT ?"
    params.append(limit)
    with get_conn() as conn:
        return pd.read_sql_query(sql, conn, params=params)


# ---------------------------------------------------------------------------
# 4. TEMPLATE AKTIVITAS SOP
# ---------------------------------------------------------------------------
def get_templates() -> pd.DataFrame:
    with get_conn() as conn:
        df = pd.read_sql_query("SELECT * FROM activity_templates ORDER BY id", conn)
        deps = pd.read_sql_query("SELECT * FROM template_dependencies", conn)
    pred_map = deps.groupby("template_id")["predecessor_id"].apply(lambda s: ", ".join(map(str, sorted(s))))
    df["predecessors"] = df["id"].map(pred_map).fillna("-")
    return df


# ---------------------------------------------------------------------------
# 5. PROJECTS
# ---------------------------------------------------------------------------
def count_projects() -> int:
    with get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]


REPEATED_PHASE = "Project"   # fase yang diulang pada kontrak 3 bulan
CYCLE_OPTIONS = {1: "1 cycle", 3: "3-month contract (Project phase × 3)"}


def estimate_duration(cycles: int = 1) -> int:
    """Total durasi (hari) proyek untuk jumlah siklus tertentu, dihitung dari template SOP."""
    templates = get_templates()
    durations = dict(zip(templates["id"], templates["duration_days"]))
    phase_of = dict(zip(templates["id"], templates["phase"]))
    with get_conn() as conn:
        dependencies = {}
        for d in conn.execute("SELECT * FROM template_dependencies").fetchall():
            dependencies.setdefault(d["template_id"], []).append(d["predecessor_id"])
    instances, deps = sch.expand_cycles(list(durations), phase_of, dependencies, REPEATED_PHASE, cycles)
    schedule = sch.compute_schedule({k: durations[k[0]] for k in instances}, deps, date(2000, 1, 1))
    return (max(f for _, f in schedule.values()) - date(2000, 1, 1)).days + 1


def create_project(name, client_name, description, leader_name, team_members, start_date: date, created_by,
                   cycles: int = 1) -> int:
    """
    Membuat proyek baru DAN langsung membuat jadwal otomatis:
    1. Simpan data proyek.
    2. Salin aktivitas SOP menjadi aktivitas proyek
       (cycles = 3 -> fase Project diulang 3x, Pre- & Post-Project sekali).
    3. Hitung planned start & finish dengan scheduler (forward pass).
    4. Simpan dependensi + estimasi tanggal selesai proyek.
    """
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO projects (name, client_name, description, leader_name, team_members,
                                     start_date, cycles, created_by, created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (name.strip(), client_name.strip(), description, (leader_name or "").strip(), team_members,
             start_date.isoformat(), cycles, created_by, now_str()),
        )
        project_id = cur.lastrowid

        templates = conn.execute("SELECT * FROM activity_templates ORDER BY id").fetchall()
        tdeps = conn.execute("SELECT * FROM template_dependencies").fetchall()
        dependencies = {}
        for d in tdeps:
            dependencies.setdefault(d["template_id"], []).append(d["predecessor_id"])
        by_id = {t["id"]: t for t in templates}
        phase_of = {t["id"]: t["phase"] for t in templates}

        # (id_template, siklus) -> daftar aktivitas proyek + dependensinya
        instances, inst_deps = sch.expand_cycles(list(by_id), phase_of, dependencies, REPEATED_PHASE, cycles)
        durations = {k: by_id[k[0]]["duration_days"] for k in instances}
        schedule = sch.compute_schedule(durations, inst_deps, start_date)

        leader_name = (leader_name or "").strip() or "Project Leader"

        key_to_activity = {}
        for seq, key in enumerate(instances, start=1):
            t = by_id[key[0]]
            start, finish = schedule[key]
            assignee = leader_name if t["task_owner"] == "Project Leader" else t["task_owner"]
            cur = conn.execute(
                """INSERT INTO project_activities
                   (project_id, template_id, seq, cycle, phase, stage, name, task_owner, assignee,
                    duration_days, planned_start, planned_finish, status, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (project_id, t["id"], seq, key[1], t["phase"], t["stage"], t["name"], t["task_owner"], assignee,
                 t["duration_days"], start.isoformat(), finish.isoformat(), sch.STATUS_NOT_STARTED, now_str()),
            )
            key_to_activity[key] = cur.lastrowid

        for key, preds in inst_deps.items():
            for p in preds:
                conn.execute(
                    "INSERT INTO activity_dependencies (activity_id, predecessor_id) VALUES (?,?)",
                    (key_to_activity[key], key_to_activity[p]),
                )

        project_finish = max(f for _, f in schedule.values())
        conn.execute("UPDATE projects SET planned_finish_date = ? WHERE id = ?",
                     (project_finish.isoformat(), project_id))
        add_log(conn, project_id, created_by,
                f"Created project '{name}' — schedule generated ({len(instances)} activities, "
                f"est. finish {project_finish:%d %b %Y})")
    return project_id


def get_project(project_id: int):
    with get_conn() as conn:
        row = conn.execute(
            """SELECT p.*, COALESCE(NULLIF(p.leader_name, ''), u.name) AS leader_display FROM projects p
               LEFT JOIN users u ON u.id = p.leader_id WHERE p.id = ?""",
            (project_id,),
        ).fetchone()
    if not row:
        return None
    project = dict(row)
    project["leader_name"] = project.pop("leader_display")
    project["start_date"] = to_date(project["start_date"])
    project["planned_finish_date"] = to_date(project["planned_finish_date"])
    return project


def update_project_info(project_id, name, client_name, description, leader_name, team_members, user_id):
    leader_name = (leader_name or "").strip()
    with get_conn() as conn:
        conn.execute(
            """UPDATE projects SET name=?, client_name=?, description=?, leader_name=?, team_members=?
               WHERE id=?""",
            (name.strip(), client_name.strip(), description, leader_name, team_members, project_id),
        )
        if leader_name:
            # Aktivitas milik "Project Leader" ikut memakai nama yang baru
            conn.execute(
                "UPDATE project_activities SET assignee = ? WHERE project_id = ? AND task_owner = 'Project Leader'",
                (leader_name, project_id),
            )
        add_log(conn, project_id, user_id, f"Updated project information of '{name}'")


def reschedule_project(project_id: int, new_start: date, user_id) -> tuple[bool, str]:
    """Mengganti tanggal mulai proyek -> jadwal dihitung ulang (hanya jika belum ada aktivitas berjalan)."""
    with get_conn() as conn:
        acts = conn.execute(
            "SELECT id, duration_days, status FROM project_activities WHERE project_id = ?", (project_id,)
        ).fetchall()
        if any(a["status"] != sch.STATUS_NOT_STARTED for a in acts):
            return False, "Start date can only be changed while all activities are still 'Not Started'."
        deps = conn.execute(
            """SELECT d.activity_id, d.predecessor_id FROM activity_dependencies d
               JOIN project_activities a ON a.id = d.activity_id WHERE a.project_id = ?""",
            (project_id,),
        ).fetchall()
        dependencies = {}
        for d in deps:
            dependencies.setdefault(d["activity_id"], []).append(d["predecessor_id"])
        schedule = sch.compute_schedule({a["id"]: a["duration_days"] for a in acts}, dependencies, new_start)
        for activity_id, (s, f) in schedule.items():
            conn.execute("UPDATE project_activities SET planned_start=?, planned_finish=? WHERE id=?",
                         (s.isoformat(), f.isoformat(), activity_id))
        finish = max(f for _, f in schedule.values())
        conn.execute("UPDATE projects SET start_date=?, planned_finish_date=? WHERE id=?",
                     (new_start.isoformat(), finish.isoformat(), project_id))
        add_log(conn, project_id, user_id,
                f"Rescheduled project start to {new_start:%d %b %Y} (est. finish {finish:%d %b %Y})")
    return True, f"Schedule regenerated. New estimated finish: {finish:%d %b %Y}."


def delete_project(project_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM activity_logs WHERE project_id = ?", (project_id,))
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))


# ---------------------------------------------------------------------------
# 6. ACTIVITIES (+ perhitungan monitoring)
# ---------------------------------------------------------------------------
def _load_activities(conn, project_id=None) -> pd.DataFrame:
    sql = "SELECT * FROM project_activities"
    params = ()
    if project_id is not None:
        sql += " WHERE project_id = ?"
        params = (project_id,)
    df = pd.read_sql_query(sql + " ORDER BY project_id, seq", conn, params=params)
    for col in ("planned_start", "planned_finish", "actual_start", "actual_finish"):
        df[col] = df[col].apply(to_date)
    return df


def _load_dependencies(conn, project_id=None) -> dict:
    sql = """SELECT d.activity_id, d.predecessor_id FROM activity_dependencies d
             JOIN project_activities a ON a.id = d.activity_id"""
    params = ()
    if project_id is not None:
        sql += " WHERE a.project_id = ?"
        params = (project_id,)
    dependencies = {}
    for row in conn.execute(sql, params).fetchall():
        dependencies.setdefault(row["activity_id"], []).append(row["predecessor_id"])
    return dependencies


def _enrich(df: pd.DataFrame, dependencies: dict, ref_date: date) -> pd.DataFrame:
    """Menambahkan kolom monitoring: flag, forecast, predecessor (nomor)."""
    if df.empty:
        for col in ("flag", "display_status", "forecast_start", "forecast_finish", "predecessors"):
            df[col] = []
        return df
    seq_by_id = dict(zip(df["id"], df["seq"]))
    df["predecessors"] = df["id"].apply(
        lambda i: ", ".join(str(seq_by_id[p]) for p in sorted(dependencies.get(i, []), key=seq_by_id.get)) or "-"
    )
    df["flag"] = df.apply(
        lambda r: sch.schedule_flag(r["status"], r["planned_start"], r["planned_finish"], r["actual_finish"], ref_date),
        axis=1,
    )
    forecast = {}
    for _, group in df.groupby("project_id"):
        acts = {
            r["id"]: {
                "duration": r["duration_days"], "status": r["status"], "planned_start": r["planned_start"],
                "actual_start": r["actual_start"], "actual_finish": r["actual_finish"],
            }
            for _, r in group.iterrows()
        }
        deps = {a: [p for p in dependencies.get(a, []) if p in acts] for a in acts}
        forecast.update(sch.compute_forecast(acts, deps, ref_date))
    df["display_status"] = [sch.display_status(s, f) for s, f in zip(df["status"], df["flag"])]
    df["forecast_start"] = df["id"].map(lambda i: forecast[i][0])
    df["forecast_finish"] = df["id"].map(lambda i: forecast[i][1])
    return df


def get_project_activities(project_id: int, ref_date: date | None = None) -> pd.DataFrame:
    ref_date = ref_date or today()
    with get_conn() as conn:
        df = _load_activities(conn, project_id)
        deps = _load_dependencies(conn, project_id)
    return _enrich(df, deps, ref_date)


def get_all_activities(ref_date: date | None = None) -> pd.DataFrame:
    """Semua aktivitas dari semua proyek + nama proyek (untuk dashboard)."""
    ref_date = ref_date or today()
    with get_conn() as conn:
        df = _load_activities(conn)
        deps = _load_dependencies(conn)
        names = dict(conn.execute("SELECT id, name FROM projects").fetchall())
    df = _enrich(df, deps, ref_date)
    df["project_name"] = df["project_id"].map(names)
    return df


def get_projects_overview(ref_date: date | None = None) -> pd.DataFrame:
    """Ringkasan semua proyek: progress, status, estimasi selesai, keterlambatan."""
    ref_date = ref_date or today()
    with get_conn() as conn:
        projects = pd.read_sql_query(
            """SELECT p.id, p.name, p.client_name, p.leader_id,
                      COALESCE(NULLIF(p.leader_name, ''), u.name) AS leader_name,
                      p.start_date, p.planned_finish_date, p.cycles
               FROM projects p LEFT JOIN users u ON u.id = p.leader_id ORDER BY p.id DESC""",
            conn,
        )
    if projects.empty:
        return projects
    acts = get_all_activities(ref_date)
    rows = []
    for _, p in projects.iterrows():
        a = acts[acts["project_id"] == p["id"]]
        start = to_date(p["start_date"])
        planned_finish = to_date(p["planned_finish_date"])
        forecast_finish = max(a["forecast_finish"]) if not a.empty else planned_finish
        current = a[a["status"] != sch.STATUS_COMPLETED].head(1)
        rows.append({
            "id": p["id"],
            "Project": p["name"],
            "Client": p["client_name"],
            "leader_id": p["leader_id"],
            "Project Leader": p["leader_name"],
            "Start": start,
            "Contract": "3 months" if p["cycles"] > 1 else "1 cycle",
            "Planned Finish": planned_finish,
            "Forecast Finish": forecast_finish,
            "Delay (days)": max((forecast_finish - planned_finish).days, 0) if planned_finish else 0,
            "Progress (%)": sch.progress_percent(list(a["duration_days"]), list(a["status"])),
            "Activities": len(a),
            "Completed Activities": int((a["status"] == sch.STATUS_COMPLETED).sum()),
            "Status": sch.project_status(list(a["flag"]), list(a["status"]), start, ref_date),
            "Current Activity": current["name"].iloc[0] if not current.empty else "All activities completed",
        })
    return pd.DataFrame(rows)


def _predecessors_completed(conn, activity_id) -> tuple[bool, list]:
    rows = conn.execute(
        """SELECT a.seq, a.name, a.status FROM activity_dependencies d
           JOIN project_activities a ON a.id = d.predecessor_id WHERE d.activity_id = ?""",
        (activity_id,),
    ).fetchall()
    pending = [f"#{r['seq']} {r['name']}" for r in rows if r["status"] != sch.STATUS_COMPLETED]
    return (len(pending) == 0), pending


def update_activity(activity_id, status, assignee, actual_start, actual_finish, notes, user_id) -> tuple[bool, str]:
    """
    Update status aktivitas dengan validasi aturan finish-to-start:
    aktivitas tidak boleh dimulai / diselesaikan sebelum semua predecessor-nya Completed.
    """
    actual_start = to_date(actual_start)
    actual_finish = to_date(actual_finish)

    if status == sch.STATUS_NOT_STARTED:
        actual_start, actual_finish = None, None
    elif status == sch.STATUS_IN_PROGRESS:
        if not actual_start:
            return False, "Please fill in the actual start date."
        actual_finish = None
    elif status == sch.STATUS_COMPLETED:
        if not actual_start or not actual_finish:
            return False, "Please fill in both actual start and actual finish dates."
        if actual_finish < actual_start:
            return False, "Actual finish date cannot be earlier than actual start date."
    if actual_start and actual_start > today():
        return False, "Actual start date cannot be in the future."
    if actual_finish and actual_finish > today():
        return False, "Actual finish date cannot be in the future."

    with get_conn() as conn:
        act = conn.execute("SELECT * FROM project_activities WHERE id = ?", (activity_id,)).fetchone()
        if act is None:
            return False, "Activity not found."
        if status != sch.STATUS_NOT_STARTED:
            ok, pending = _predecessors_completed(conn, activity_id)
            if not ok:
                return False, ("Finish-to-start rule: this activity cannot start before its predecessor(s) "
                               "are completed: " + "; ".join(pending))
        if status != sch.STATUS_COMPLETED:
            # Jika aktivitas dibuka kembali, aktivitas penerusnya tidak boleh masih berstatus berjalan/selesai
            succ = conn.execute(
                """SELECT a.seq, a.name FROM activity_dependencies d
                   JOIN project_activities a ON a.id = d.activity_id
                   WHERE d.predecessor_id = ? AND a.status != 'Not Started'""",
                (activity_id,),
            ).fetchall()
            if succ:
                names = "; ".join(f"#{s['seq']} {s['name']}" for s in succ)
                return False, f"Cannot change: successor activity already started ({names})."

        conn.execute(
            """UPDATE project_activities
               SET status=?, assignee=?, actual_start=?, actual_finish=?, notes=?, updated_at=?
               WHERE id=?""",
            (status, assignee, actual_start.isoformat() if actual_start else None,
             actual_finish.isoformat() if actual_finish else None, notes, now_str(), activity_id),
        )
        if act["status"] != status:
            add_log(conn, act["project_id"], user_id, f"#{act['seq']} '{act['name']}' → {status}")
        else:
            add_log(conn, act["project_id"], user_id, f"Updated details of #{act['seq']} '{act['name']}'")
    return True, "Activity updated."


# ---------------------------------------------------------------------------
# 7. CORRECTIVE ACTIONS
# ---------------------------------------------------------------------------
def add_corrective_action(project_id, activity_id, issue, action, pic, due_date, user_id):
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO corrective_actions
               (project_id, activity_id, issue, action, pic, due_date, status, created_by, created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (project_id, activity_id, issue.strip(), action.strip(), pic,
             due_date.isoformat() if due_date else None, "Open", user_id, now_str()),
        )
        act = conn.execute("SELECT seq, name FROM project_activities WHERE id = ?", (activity_id,)).fetchone()
        label = f"#{act['seq']} '{act['name']}'" if act else "project"
        add_log(conn, project_id, user_id, f"Added corrective action for {label}")


def update_corrective_action_status(ca_id, status, user_id):
    with get_conn() as conn:
        resolved_at = now_str() if status == "Resolved" else None
        conn.execute("UPDATE corrective_actions SET status=?, resolved_at=? WHERE id=?", (status, resolved_at, ca_id))
        row = conn.execute("SELECT project_id FROM corrective_actions WHERE id = ?", (ca_id,)).fetchone()
        if row:
            add_log(conn, row["project_id"], user_id, f"Corrective action #{ca_id} → {status}")


def update_corrective_action(ca_id, issue, action, pic, due_date, status, user_id):
    """Mengedit isi corrective action yang sudah tercatat."""
    with get_conn() as conn:
        old = conn.execute("SELECT status, resolved_at, project_id FROM corrective_actions WHERE id = ?",
                           (ca_id,)).fetchone()
        if old is None:
            return
        resolved_at = (old["resolved_at"] or now_str()) if status == "Resolved" else None
        conn.execute(
            """UPDATE corrective_actions SET issue=?, action=?, pic=?, due_date=?, status=?, resolved_at=?
               WHERE id=?""",
            (issue.strip(), action.strip(), pic, due_date.isoformat() if due_date else None, status,
             resolved_at, ca_id),
        )
        add_log(conn, old["project_id"], user_id, f"Edited corrective action #{ca_id} ({status})")


def get_corrective_actions(project_id: int | None = None) -> pd.DataFrame:
    sql = """
        SELECT c.id, c.project_id, c.activity_id, p.name AS project, a.seq, a.name AS activity, c.issue, c.action,
               c.pic, c.due_date, c.status, u.name AS created_by, c.created_at, c.resolved_at
        FROM corrective_actions c
        JOIN projects p ON p.id = c.project_id
        LEFT JOIN project_activities a ON a.id = c.activity_id
        LEFT JOIN users u ON u.id = c.created_by
    """
    params = ()
    if project_id:
        sql += " WHERE c.project_id = ?"
        params = (project_id,)
    with get_conn() as conn:
        return pd.read_sql_query(sql + " ORDER BY c.id DESC", conn, params=params)


# ---------------------------------------------------------------------------
# 8. DATA CONTOH (supaya dashboard tidak kosong saat demo)
# ---------------------------------------------------------------------------
def _simulate_progress(project_id, user_id, ref_date, delays=None):
    """
    Mengisi progres proyek contoh: aktivitas yang (menurut jadwal) sudah lewat
    dianggap selesai. `delays` = {seq: hari_terlambat} untuk mensimulasikan keterlambatan.
    """
    delays = delays or {}
    shift = 0
    with get_conn() as conn:
        acts = conn.execute(
            "SELECT * FROM project_activities WHERE project_id = ? ORDER BY seq", (project_id,)
        ).fetchall()
        for a in acts:
            start = to_date(a["planned_start"]) + timedelta(days=shift)
            extra = delays.get(a["seq"], 0)
            finish = to_date(a["planned_finish"]) + timedelta(days=shift + extra)
            if start > ref_date:
                break
            if finish < ref_date:
                conn.execute(
                    "UPDATE project_activities SET status='Completed', actual_start=?, actual_finish=? WHERE id=?",
                    (start.isoformat(), finish.isoformat(), a["id"]),
                )
                shift += extra
            else:
                conn.execute(
                    "UPDATE project_activities SET status='In Progress', actual_start=? WHERE id=?",
                    (start.isoformat(), a["id"]),
                )
                break
        add_log(conn, project_id, user_id, "Progress updated (demo data)")


def seed_demo_projects():
    t = today()
    users = get_users()
    hr = int(users[users["role"] == ROLE_HR]["id"].iloc[0])
    pls = users[users["role"] == ROLE_PL]["id"].astype(int).tolist()

    p1 = create_project("Project 1", "Client Name",
                        "Monthly social media management (feed, story, reels).",
                        "Project Leader 1", "Designer, Video Editor, Copywriter",
                        t - timedelta(days=75), hr)
    _simulate_progress(p1, pls[0], t)

    p2 = create_project("Project 2", "Client Name",
                        "Brand awareness campaign for the new collection.",
                        "Project Leader 2", "Designer, Copywriter",
                        t - timedelta(days=30), hr)
    _simulate_progress(p2, pls[0], t, delays={10: 3, 13: 1})
    acts = get_project_activities(p2)
    late = acts[acts["seq"] == 10].iloc[0]
    add_corrective_action(
        p2, int(late["id"]),
        "Audit took longer because the client sent account access 3 days late.",
        "Request access on day 1 of onboarding with a reminder; run the audit in parallel with brand data collection.",
        "Project Leader 2", t + timedelta(days=3), pls[0],
    )

    p3 = create_project("Project 3", "Client Name",
                        "Educational short-video content.",
                        "Project Leader 1", "Video Editor, Copywriter",
                        t - timedelta(days=12), hr, cycles=3)
    _simulate_progress(p3, pls[0], t)

    create_project("Project 4", "Client Name",
                   "Rebranding of the Instagram account.",
                   "Project Leader 2", "Designer",
                   t + timedelta(days=5), hr)


def reset_database():
    """Menghapus seluruh data lalu membuat ulang data awal (dipakai dari halaman Settings)."""
    if DB_PATH.exists():
        DB_PATH.unlink()
    init_db()
