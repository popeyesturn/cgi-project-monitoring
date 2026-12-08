# CGI Project Scheduling & Monitoring System

Aplikasi web untuk penjadwalan dan monitoring proyek di **CGI Creative Lab, PT Citra Gema Indonesia**.
Dibangun dengan **Python + Streamlit**. Data disimpan di database **SQLite**, dan kodenya dikelola di **GitHub**.

Fitur (sesuai PRD):

| Modul PRD | Halaman | Isi |
|---|---|---|
| Dashboard | Dashboard | Total / ongoing / completed / delayed project, ringkasan proyek, upcoming deadlines, recent activity |
| Project Management | Projects | Membuat, melihat, mengedit, dan menghapus proyek |
| Automated Project Scheduling | Projects | Jadwal aktivitas SOP dibuat otomatis dari tanggal mulai proyek; pilihan kontrak 1 siklus atau 3 bulan |
| Gantt Chart Visualization | Gantt Chart | Timeline yang bisa digeser ke samping (kolom aktivitas tetap di kiri), skala Day/Week/Month, baseline & forecast, tanggal mulai proyek |
| Activity Monitoring | Activities | Status aktivitas, PIC, tanggal aktual, indikator *At Risk* / *Delayed* |
| Corrective Action Documentation | Activities (klik baris aktivitas) | Mencatat dan mengedit masalah, tindakan perbaikan, PIC, target, serta status, langsung di panel aktivitas yang dipilih |
| Settings | Settings | Profil, ganti password, preferensi tampilan, master data SOP |

---

## 1. Menjalankan aplikasi di laptop (pertama kali)

### a. Install Python
1. Download Python 3.12 dari https://www.python.org/downloads/
2. Saat instalasi, **centang "Add Python to PATH"**, lalu klik *Install Now*.

### b. Buka folder proyek di terminal
- **Windows:** buka folder `cgi-project-monitoring` di File Explorer, klik address bar, ketik `cmd`, lalu tekan Enter.
- **Mac:** klik kanan folder → *New Terminal at Folder*.

### c. Install library (cukup satu kali)
```bash
pip install -r requirements.txt
```

### d. Jalankan aplikasi
```bash
streamlit run app.py
```
Browser akan terbuka otomatis di `http://localhost:8501`.
Saat pertama dijalankan, database `data/cgi_pm.db` dibuat otomatis dan diisi akun demo, 28 aktivitas SOP, dan 4 proyek contoh.

### Akun demo
| Role | Email | Password |
|---|---|---|
| CEO | ceo@cgi.id | ceo2026 |
| Head of HR | hr@cgi.id | hr2026 |
| Project Leader (semua) | leader@cgi.id | leader2026 |

Email memakai jabatan, bukan nama orang. Semua Project Leader memakai **satu akun bersama** karena hak aksesnya sama. Nama pribadi Project Leader dibedakan lewat isian *Project Leader* saat membuat atau mengedit proyek. Password bisa diubah di **Settings**.
Semua role mendapat **akses penuh**. Nama **Project Leader** pada setiap proyek diketik bebas di form proyek, dan tidak terikat dengan akun login.

Kalau nanti hak akses ingin dibatasi, ubah fungsi `can_create_project` dan `can_edit_project` di `database.py`.

---

## 2. Upload ke GitHub (cara paling mudah, tanpa perintah git)

1. Buat akun di https://github.com.
2. Klik **New repository**, beri nama `cgi-project-monitoring`, pilih **Public**, lalu klik **Create repository**.
3. Klik link **"uploading an existing file"**.
4. Drag & drop **seluruh isi** folder `cgi-project-monitoring` (file `app.py`, `database.py`, folder `views`, `tests`, `.streamlit`, dan seterusnya).
   **Jangan** ikut upload file `data/cgi_pm.db` atau folder `__pycache__`.
5. Klik **Commit changes**.

> Kalau folder `.streamlit` tidak terlihat (folder berawalan titik disembunyikan), aplikasi tetap jalan. Folder itu hanya mengatur warna tema.

## 3. Online-kan aplikasi dengan Streamlit Community Cloud (gratis)

1. Buka https://share.streamlit.io dan login dengan akun GitHub.
2. Klik **Create app** → **Deploy a public app from GitHub**.
3. Isi: Repository = `username/cgi-project-monitoring`, Branch = `main`, Main file path = `app.py`.
4. Klik **Deploy**. Tunggu beberapa menit sampai aplikasi muncul. Link-nya (`https://....streamlit.app`) bisa dibuka oleh dosen penguji.
5. Setiap kali kamu mengubah file di GitHub, aplikasi online akan ikut ter-update.

> ⚠️ **Catatan penting tentang data:** di Streamlit Community Cloud, file SQLite **tidak permanen**. Data yang kamu input bisa hilang dan kembali ke data contoh saat aplikasi *restart*, misalnya setelah tidak dibuka beberapa hari atau setelah kode di-update. Untuk demo dan pengujian skripsi hal ini tidak masalah. Tuliskan sebagai *limitation* di skripsi. Kalau perlu data permanen, database bisa dipindah ke PostgreSQL online, misalnya Supabase.

---

## Tampilan
Desain mengikuti panduan prototype Figma: palet Deep Plum (#342756), Purple (#7963A6), dan Lavender (#B7A7D9); status berwarna (Completed hijau, In Progress kuning, Not Started ungu, Delayed merah); sidebar dengan logo; breadcrumb; notifikasi aktivitas terlambat; serta nama contoh yang umum (*Project 1*, *Client Name*, *Project Leader 1*).
Warna tema diatur di `.streamlit/config.toml` dan `ui.py`. Logo placeholder ada di folder `assets/`. Untuk memakai logo asli CGI, ganti file `assets/logo.png` dan `assets/logo_icon.png` dengan nama file yang sama.

## 4. Struktur kode (untuk dijelaskan saat sidang)

```
cgi-project-monitoring/
├── app.py            ← file utama: login + menu navigasi
├── database.py       ← schema database + semua fungsi simpan/ambil data (CRUD)
├── scheduler.py      ← logika penjadwalan otomatis (forward pass, finish-to-start)
├── gantt_chart.py    ← pembuat tampilan Gantt Chart (HTML, bisa digeser ke samping)
├── sop_data.py       ← 28 aktivitas SOP + durasi (SLA) + dependensi
├── auth.py           ← hashing password
├── ui.py             ← design system: warna, status pill, kartu, tabel, header halaman
├── assets/           ← logo (placeholder)
├── .streamlit/config.toml ← warna tema
├── views/
│   ├── dashboard.py  ← halaman Dashboard
│   ├── projects.py   ← halaman Projects (+ automated scheduling)
│   ├── gantt.py      ← halaman Gantt Chart
│   ├── activities.py ← Activity Monitoring + Corrective Action
│   └── settings.py   ← halaman Settings
├── tests/test_scheduler.py ← pengujian otomatis
├── requirements.txt  ← daftar library
└── data/cgi_pm.db    ← file database (dibuat otomatis)
```

Arsitekturnya tiga lapis:
**Tampilan (views/*.py)** → memanggil **logika (database.py, scheduler.py)** → membaca/menulis **database SQLite**.

## 5. Desain database (ERD)

GitHub otomatis menampilkan diagram di bawah sebagai gambar.

```mermaid
erDiagram
    USERS ||--o{ PROJECTS : "leads"
    USERS ||--o{ CORRECTIVE_ACTIONS : "records"
    USERS ||--o{ ACTIVITY_LOGS : "performs"
    ACTIVITY_TEMPLATES ||--o{ TEMPLATE_DEPENDENCIES : "has predecessor"
    ACTIVITY_TEMPLATES ||--o{ PROJECT_ACTIVITIES : "copied into"
    PROJECTS ||--|{ PROJECT_ACTIVITIES : "contains"
    PROJECT_ACTIVITIES ||--o{ ACTIVITY_DEPENDENCIES : "has predecessor"
    PROJECTS ||--o{ CORRECTIVE_ACTIONS : "has"
    PROJECT_ACTIVITIES ||--o{ CORRECTIVE_ACTIONS : "related to"
    PROJECTS ||--o{ ACTIVITY_LOGS : "has"

    USERS {
        int id PK
        text name
        text email UK
        text password_hash
        text role "CEO / Head of HR / Project Leader"
    }
    ACTIVITY_TEMPLATES {
        int id PK "nomor aktivitas SOP"
        text phase
        text stage
        text name
        text task_owner
        int duration_days "SLA"
    }
    TEMPLATE_DEPENDENCIES {
        int template_id FK
        int predecessor_id FK
    }
    PROJECTS {
        int id PK
        text name
        text client_name
        text description
        int leader_id FK
        text team_members
        date start_date
        date planned_finish_date
    }
    PROJECT_ACTIVITIES {
        int id PK
        int project_id FK
        int template_id FK
        int seq
        text name
        text assignee
        int duration_days
        date planned_start
        date planned_finish
        date actual_start
        date actual_finish
        text status "Not Started / In Progress / Completed"
        text notes
    }
    ACTIVITY_DEPENDENCIES {
        int activity_id FK
        int predecessor_id FK
    }
    CORRECTIVE_ACTIONS {
        int id PK
        int project_id FK
        int activity_id FK
        text issue
        text action
        text pic
        date due_date
        text status "Open / In Progress / Resolved"
    }
    ACTIVITY_LOGS {
        int id PK
        int project_id FK
        int user_id FK
        text message
        datetime created_at
    }
```

**Kenapa ada `activity_templates` dan `project_activities`?**
Template adalah aktivitas standar dari SOP. Saat proyek baru dibuat, template **disalin** menjadi aktivitas milik proyek itu, sehingga setiap proyek punya jadwal dan status sendiri tanpa mengubah SOP.

## 6. Logika automated scheduling

- Kalender: 7 hari penuh tanpa libur.
- Hubungan: finish-to-start (FS). Karena SLA Table tidak mencantumkan predecessor, diasumsikan berurutan 1 → 2 → … → 28.
- Rumus:
  - Start aktivitas pertama = tanggal mulai proyek
  - Start aktivitas berikutnya = Finish predecessor + 1 hari
  - Finish = Start + durasi − 1 hari

Contoh (mulai 1 Desember 2026): aktivitas 1 (1 hari) berlangsung 1–1 Des, aktivitas 3 (2 hari) 3–4 Des, aktivitas 10 *Audit* (7 hari) 11–17 Des. Total 59 hari, sehingga proyek selesai 28 Januari 2027.

**Kontrak 3 bulan:** saat membuat proyek, pilih *3 months*. Pre-Project (#1–9, 10 hari) dijalankan sekali, fase Project (#10–25, 46 hari) diulang 3 kali, lalu Post-Project (#26–28, 3 hari) sekali di akhir. Totalnya 60 aktivitas dan **151 hari**. Setiap siklus baru dimulai setelah siklus sebelumnya selesai.

**Gantt Chart:** dibuat dengan HTML/CSS (`gantt_chart.py`). Timeline bisa digeser ke samping dan otomatis dibuka di posisi *hari ini*. *Day* menampilkan setiap tanggal (Sabtu/Minggu diarsir), *Week* menampilkan setiap minggu, dan *Month* menampilkan setiap bulan. Pada mode *Forecast*, garis abu-abu tipis di bawah batang menunjukkan rencana awal (baseline).

**Indikator monitoring**
| Indikator | Arti |
|---|---|
| On Track | Sesuai jadwal |
| At Risk | Planned start sudah lewat, tapi aktivitas belum dimulai |
| Delayed | Planned finish sudah lewat, tapi aktivitas belum selesai |
| Completed / Completed Late | Selesai tepat waktu / terlambat |

**Forecast:** dihitung ulang dari tanggal aktual. Jika satu aktivitas terlambat 3 hari, aktivitas setelahnya ikut bergeser, sehingga terlihat perkiraan keterlambatan proyek (kolom *Delay (days)*). Fitur ini relevan untuk analisis *potential operational benefit*.

**Aturan bisnis yang divalidasi sistem:**
- Aktivitas tidak bisa dimulai sebelum predecessor-nya *Completed* (aturan FS).
- Tanggal aktual tidak boleh di masa depan, dan actual finish tidak boleh sebelum actual start.
- Tanggal mulai proyek hanya bisa diubah selama semua aktivitas masih *Not Started*.

Untuk mengubah urutan aktivitas atau membuat beberapa aktivitas berjalan paralel, edit `SOP_DEPENDENCIES` di `sop_data.py`, lalu reset database (Settings → Data → Reset database).

## 7. Pengujian

```bash
python tests/test_scheduler.py
```
Pengujian ini memeriksa rumus jadwal, aturan FS, indikator delay, progress, login, dan alur database.
Untuk skripsi, lengkapi dengan **black-box testing** (tabel skenario → hasil yang diharapkan → hasil aktual), contohnya:

| No | Skenario | Hasil yang diharapkan |
|---|---|---|
| 1 | Login dengan password salah | Muncul pesan "Incorrect email or password" |
| 2 | Buat proyek dengan start date 1 Des 2026 | 28 aktivitas terjadwal, estimasi selesai 28 Jan 2027 |
| 3 | Set aktivitas #2 *In Progress* sebelum #1 selesai | Ditolak dengan pesan aturan finish-to-start |
| 4 | Aktivitas melewati planned finish dan belum selesai | Ditandai 🔴 Delayed, status proyek menjadi Delayed |
| 5 | Tambah corrective action | Muncul di tabel dan di Recent Activity dashboard |
| 6 | Klik baris aktivitas di halaman Activities | Panel kanan menampilkan aktivitas itu beserta Corrective Action & Update Status |

## 8. Batasan (untuk bagian *limitations* skripsi)
- Database SQLite, sehingga data tidak permanen di Streamlit Community Cloud.
- Kalender 7 hari tanpa hari libur. Dependensi diasumsikan berurutan sesuai SLA Table.
- Belum ada notifikasi email, integrasi dengan platform perusahaan lain, ataupun optimasi resource.
