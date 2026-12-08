"""
Pengujian otomatis untuk logika penjadwalan & database.
Jalankan dari folder proyek:  python -m pytest -q   (atau: python tests/test_scheduler.py)
Hasil pengujian ini bisa dijadikan bukti pengujian (black-box / unit test) di skripsi.
"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import scheduler as sch  # noqa: E402
from sop_data import SOP_ACTIVITIES, SOP_DEPENDENCIES  # noqa: E402


def test_finish_date_counts_first_day():
    assert sch.finish_date(date(2026, 12, 1), 1) == date(2026, 12, 1)
    assert sch.finish_date(date(2026, 12, 1), 7) == date(2026, 12, 7)


def test_sequential_schedule_for_sop():
    durations = {a[0]: a[5] for a in SOP_ACTIVITIES}
    schedule = sch.compute_schedule(durations, SOP_DEPENDENCIES, date(2026, 12, 1))
    assert schedule[1] == (date(2026, 12, 1), date(2026, 12, 1))
    assert schedule[3] == (date(2026, 12, 3), date(2026, 12, 4))       # durasi 2 hari
    assert schedule[10] == (date(2026, 12, 11), date(2026, 12, 17))    # audit 7 hari
    total = sum(durations.values())
    assert total == 59
    assert schedule[28][1] == date(2026, 12, 1) + timedelta(days=total - 1)


def test_parallel_activities_wait_for_latest_predecessor():
    durations = {"A": 2, "B": 5, "C": 1}
    deps = {"C": ["A", "B"]}
    s = sch.compute_schedule(durations, deps, date(2026, 1, 1))
    assert s["C"][0] == date(2026, 1, 6)  # B selesai 5 Jan -> C mulai 6 Jan


def test_circular_dependency_is_rejected():
    try:
        sch.compute_schedule({"A": 1, "B": 1}, {"A": ["B"], "B": ["A"]}, date(2026, 1, 1))
    except ValueError:
        return
    raise AssertionError("Circular dependency harus ditolak")


def test_three_cycle_expansion():
    ids = [a[0] for a in SOP_ACTIVITIES]
    phase_of = {a[0]: a[1] for a in SOP_ACTIVITIES}
    durations = {a[0]: a[5] for a in SOP_ACTIVITIES}
    instances, deps = sch.expand_cycles(ids, phase_of, SOP_DEPENDENCIES, "Project", 3)
    assert len(instances) == 9 + 16 * 3 + 3                      # 60 aktivitas
    assert deps[(10, 1)] == [(9, 1)]                            # siklus 1 menunggu Pre-Project
    assert deps[(10, 2)] == [(25, 1)]                           # siklus 2 menunggu siklus 1 selesai
    assert deps[(26, 1)] == [(25, 3)]                           # Post-Project menunggu siklus 3
    s = sch.compute_schedule({k: durations[k[0]] for k in instances}, deps, date(2026, 12, 1))
    assert max(f for _, f in s.values()) == date(2026, 12, 1) + timedelta(days=151 - 1)
    one, _ = sch.expand_cycles(ids, phase_of, SOP_DEPENDENCIES, "Project", 1)
    assert len(one) == 28


def test_flags():
    d = date(2026, 12, 10)
    assert sch.schedule_flag("Not Started", date(2026, 12, 9), date(2026, 12, 12), None, d) == "At Risk"
    assert sch.schedule_flag("In Progress", date(2026, 12, 1), date(2026, 12, 5), None, d) == "Delayed"
    assert sch.schedule_flag("Completed", date(2026, 12, 1), date(2026, 12, 5), date(2026, 12, 7), d) == "Completed Late"
    assert sch.schedule_flag("In Progress", date(2026, 12, 9), date(2026, 12, 12), None, d) == "On Track"


def test_forecast_shifts_successors_after_delay():
    today = date(2026, 12, 10)
    acts = {
        1: {"duration": 3, "status": "Completed", "planned_start": date(2026, 12, 1),
            "actual_start": date(2026, 12, 1), "actual_finish": date(2026, 12, 6)},  # rencana 3 Des, telat 3 hari
        2: {"duration": 2, "status": "Not Started", "planned_start": date(2026, 12, 4),
            "actual_start": None, "actual_finish": None},
    }
    f = sch.compute_forecast(acts, {2: [1]}, today)
    assert f[2] == (today, today + timedelta(days=1))  # belum dimulai -> paling cepat hari ini


def test_progress_weighted_by_duration():
    assert sch.progress_percent([1, 9], ["Completed", "Not Started"]) == 10.0


def test_database_end_to_end(tmp_path=None):
    import tempfile
    import database as db

    tmp = Path(tmp_path or tempfile.mkdtemp())
    db.DB_PATH = tmp / "test.db"
    db.init_db(with_demo_projects=True)

    assert db.count_projects() == 4
    overview = db.get_projects_overview()
    statuses = dict(zip(overview["Project"], overview["Status"]))
    assert statuses["Project 1"] == "Completed"
    assert statuses["Project 2"] == "Delayed"
    assert statuses["Project 3"] == "In Progress"
    assert statuses["Project 4"] == "Not Started"

    for email, pwd in [("ceo@cgi.id", "ceo2026"), ("leader1@cgi.id", "leader1-2026"),
                       ("leader2@cgi.id", "leader2-2026")]:
        assert db.authenticate(email, pwd), email
    user = db.authenticate("hr@cgi.id", "hr2026")
    assert user and user["role"] == db.ROLE_HR
    assert db.authenticate("hr@cgi.id", "wrong") is None
    assert db.authenticate("leader1@cgi.id", "leader2-2026") is None

    # Proyek baru -> 28 aktivitas terjadwal otomatis
    start = db.today()
    pid = db.create_project("Test", "Client X", "", "Budi", "", start, user["id"])
    acts = db.get_project_activities(pid)
    assert len(acts) == 28
    assert db.get_project(pid)["leader_name"] == "Budi"
    assert acts[acts["task_owner"] == "Project Leader"]["assignee"].eq("Budi").all()
    db.update_project_info(pid, "Test", "Client X", "", "Rina", "", user["id"])
    assert db.get_project(pid)["leader_name"] == "Rina"
    assert db.get_project(pid)["planned_finish_date"] == start + timedelta(days=58)

    # Aturan finish-to-start: aktivitas #2 belum boleh dimulai
    a2 = int(acts[acts["seq"] == 2]["id"].iloc[0])
    ok, _ = db.update_activity(a2, "In Progress", "Marketing", start, None, "", user["id"])
    assert not ok
    a1 = int(acts[acts["seq"] == 1]["id"].iloc[0])
    ok, _ = db.update_activity(a1, "Completed", "Marketing", start, start, "", user["id"])
    assert ok
    ok, _ = db.update_activity(a2, "In Progress", "Marketing", start, None, "", user["id"])
    assert ok

    # Corrective action
    db.add_corrective_action(pid, a2, "Issue", "Action", "Andi", start, user["id"])
    assert len(db.get_corrective_actions(pid)) == 1

    # Kontrak 3 bulan
    pid3 = db.create_project("Test 3M", "Client Y", "", "Sari", "", start, user["id"], cycles=3)
    acts3 = db.get_project_activities(pid3)
    assert len(acts3) == 60 and sorted(acts3["cycle"].unique().tolist()) == [1, 2, 3]
    assert db.get_project(pid3)["planned_finish_date"] == start + timedelta(days=150)
    assert db.estimate_duration(1) == 59 and db.estimate_duration(3) == 151

    # Reschedule ditolak karena sudah ada aktivitas berjalan
    ok, _ = db.reschedule_project(pid, start + timedelta(days=3), user["id"])
    assert not ok
    assert len(db.get_recent_logs(50)) > 0


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"\n{len(tests)} tests passed.")
