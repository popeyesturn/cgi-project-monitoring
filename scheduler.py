"""
scheduler.py
============
"Otak" dari fitur Automated Project Scheduling.

Aturan penjadwalan (sesuai PRD):
- Setiap aktivitas punya durasi (SLA, dalam hari).
- Hubungan antar aktivitas adalah FINISH-TO-START (FS):
  aktivitas baru boleh mulai SETELAH semua predecessor-nya selesai.
- Kalender: 7 hari penuh (tidak ada hari libur).
- Input utama: tanggal mulai proyek (project start date).

Rumus (metode "forward pass"):
    Start  = project start date                      (jika tidak punya predecessor)
    Start  = finish terakhir dari predecessor + 1 hari  (jika punya predecessor)
    Finish = Start + durasi - 1 hari

Contoh: aktivitas 1 hari yang mulai 1 Des, selesai 1 Des.
        Aktivitas berikutnya mulai 2 Des.

File ini TIDAK bergantung pada Streamlit atau database, sehingga mudah diuji
(lihat tests/test_scheduler.py).
"""

from datetime import date, timedelta

# Status yang bisa dipilih user untuk sebuah aktivitas
STATUS_NOT_STARTED = "Not Started"
STATUS_IN_PROGRESS = "In Progress"
STATUS_COMPLETED = "Completed"
ACTIVITY_STATUSES = [STATUS_NOT_STARTED, STATUS_IN_PROGRESS, STATUS_COMPLETED]


def finish_date(start: date, duration_days: int) -> date:
    """Tanggal selesai = tanggal mulai + durasi - 1 (hari pertama ikut dihitung)."""
    return start + timedelta(days=int(duration_days) - 1)


def topological_order(activity_ids, dependencies):
    """
    Mengurutkan aktivitas sehingga setiap predecessor selalu diproses lebih dulu
    (algoritma Kahn). Dengan begitu penjadwalan tetap benar walaupun nanti
    ada aktivitas yang berjalan paralel.

    activity_ids : list id aktivitas
    dependencies : dict {id_aktivitas: [id_predecessor, ...]}
    """
    remaining_preds = {a: set(dependencies.get(a, [])) for a in activity_ids}
    ordered = []
    ready = [a for a in activity_ids if not remaining_preds[a]]
    while ready:
        current = ready.pop(0)
        ordered.append(current)
        for a in activity_ids:
            if current in remaining_preds[a]:
                remaining_preds[a].remove(current)
                if not remaining_preds[a] and a not in ordered and a not in ready:
                    ready.append(a)
    if len(ordered) != len(activity_ids):
        raise ValueError("Dependensi aktivitas membentuk lingkaran (circular dependency).")
    return ordered


def expand_cycles(template_ids, phase_of, dependencies, repeated_phase="Project", cycles=1):
    """
    Membuat daftar aktivitas proyek dari template SOP, dengan opsi mengulang
    fase tertentu beberapa kali (mis. kontrak 3 bulan = fase "Project" diulang 3x).

    Contoh untuk cycles = 3:
        Pre-Project (sekali) -> Project ke-1 -> Project ke-2 -> Project ke-3 -> Post-Project (sekali)

    template_ids : id template berurutan (1..28)
    phase_of     : dict {id_template: nama fase}
    dependencies : dict {id_template: [id_predecessor, ...]}

    Return:
        instances : list (id_template, siklus) berurutan
        deps      : dict {(id_template, siklus): [(id_pred, siklus_pred), ...]}
    """
    template_ids = list(template_ids)
    repeated = [t for t in template_ids if phase_of[t] == repeated_phase]
    if cycles <= 1 or not repeated:
        instances = [(t, 1) for t in template_ids]
        deps = {(t, 1): [(p, 1) for p in dependencies.get(t, [])] for t in template_ids}
        return instances, deps

    rep = set(repeated)
    first_rep = min(rep)
    before = [t for t in template_ids if t not in rep and t < first_rep]
    after = [t for t in template_ids if t not in rep and t > first_rep]

    instances = [(t, 1) for t in before]
    for c in range(1, cycles + 1):
        instances += [(t, c) for t in repeated]
    instances += [(t, 1) for t in after]

    # Aktivitas "penutup" satu siklus = aktivitas berulang yang tidak menjadi predecessor aktivitas berulang lain
    rep_ends = [t for t in repeated if not any(t in dependencies.get(o, []) for o in repeated)]

    deps = {}
    for t, c in instances:
        preds = []
        for p in dependencies.get(t, []):
            if t in rep and p in rep:
                preds.append((p, c))                      # di dalam siklus yang sama
            elif t in rep:
                if c == 1:
                    preds.append((p, 1))                  # siklus 1 menunggu Pre-Project
            elif p in rep:
                preds.append((p, cycles))                 # Post-Project menunggu siklus terakhir
            else:
                preds.append((p, 1))
        if t in rep and c > 1 and not any(p in rep for p in dependencies.get(t, [])):
            preds += [(e, c - 1) for e in rep_ends]       # siklus berikutnya mulai setelah siklus sebelumnya selesai
        deps[(t, c)] = preds
    return instances, deps


def compute_schedule(durations, dependencies, project_start: date):
    """
    Menghitung jadwal BASELINE (rencana awal) seluruh aktivitas.

    durations    : dict {id_aktivitas: durasi_hari}
    dependencies : dict {id_aktivitas: [id_predecessor, ...]}
    project_start: tanggal mulai proyek

    Return: dict {id_aktivitas: (start, finish)}
    """
    schedule = {}
    for activity_id in topological_order(list(durations.keys()), dependencies):
        preds = dependencies.get(activity_id, [])
        if preds:
            start = max(schedule[p][1] for p in preds) + timedelta(days=1)
        else:
            start = project_start
        schedule[activity_id] = (start, finish_date(start, durations[activity_id]))
    return schedule


def compute_forecast(activities, dependencies, today: date):
    """
    Menghitung PERKIRAAN (forecast) jadwal berdasarkan progres nyata.
    Berguna untuk melihat dampak keterlambatan terhadap tanggal selesai proyek.

    activities: dict {id: {"duration", "status", "planned_start",
                           "actual_start", "actual_finish"}}
    Aturan:
    - Completed   : pakai tanggal aktual.
    - In Progress : mulai = actual start; selesai = start + durasi - 1,
                    tetapi tidak mungkin sebelum hari ini (karena belum selesai).
    - Not Started : mulai = setelah predecessor selesai (atau planned start jika
                    tidak ada predecessor), tetapi tidak mungkin sebelum hari ini.
    """
    forecast = {}
    for activity_id in topological_order(list(activities.keys()), dependencies):
        a = activities[activity_id]
        preds = dependencies.get(activity_id, [])

        if a["status"] == STATUS_COMPLETED and a.get("actual_finish"):
            start = a.get("actual_start") or a["planned_start"]
            finish = a["actual_finish"]
        elif a["status"] == STATUS_IN_PROGRESS and a.get("actual_start"):
            start = a["actual_start"]
            finish = max(finish_date(start, a["duration"]), today)
        else:
            if preds:
                start = max(forecast[p][1] for p in preds) + timedelta(days=1)
            else:
                start = a["planned_start"]
            start = max(start, today)
            finish = finish_date(start, a["duration"])
        forecast[activity_id] = (start, finish)
    return forecast


def schedule_flag(status, planned_start, planned_finish, actual_finish, today: date):
    """
    Indikator monitoring untuk satu aktivitas:
    - "Completed"        : selesai tepat waktu
    - "Completed Late"   : selesai tapi melewati planned finish
    - "Delayed"          : belum selesai padahal planned finish sudah lewat
    - "At Risk"          : belum dimulai padahal planned start sudah lewat
    - "On Track"         : sesuai jadwal
    """
    if status == STATUS_COMPLETED:
        if actual_finish and actual_finish > planned_finish:
            return "Completed Late"
        return "Completed"
    if today > planned_finish:
        return "Delayed"
    if status == STATUS_NOT_STARTED and today > planned_start:
        return "At Risk"
    return "On Track"


def project_status(flags, statuses, project_start: date, today: date):
    """Status proyek diturunkan dari status seluruh aktivitasnya."""
    if statuses and all(s == STATUS_COMPLETED for s in statuses):
        return "Completed"
    if "Delayed" in flags:
        return "Delayed"
    if "At Risk" in flags:
        return "At Risk"
    if today < project_start and all(s == STATUS_NOT_STARTED for s in statuses):
        return "Not Started"
    return "In Progress"


def display_status(status, flag):
    """
    Status yang ditampilkan di tabel & Gantt:
    status pilihan user (Not Started / In Progress / Completed),
    tetapi ditandai "Delayed" atau "At Risk" bila jadwalnya terlewat.
    Status asli user TIDAK diubah otomatis.
    """
    if flag in ("Delayed", "At Risk"):
        return flag
    return status


def progress_percent(durations, statuses):
    """
    Progres proyek (%) = total durasi aktivitas yang sudah Completed
                         / total durasi seluruh aktivitas x 100.
    Dibobot dengan durasi supaya aktivitas 10 hari lebih berpengaruh
    daripada aktivitas 1 hari.
    """
    total = sum(durations)
    if total == 0:
        return 0.0
    done = sum(d for d, s in zip(durations, statuses) if s == STATUS_COMPLETED)
    return round(done / total * 100, 1)
