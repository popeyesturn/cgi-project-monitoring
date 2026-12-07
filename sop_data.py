"""
sop_data.py
===========
Master data aktivitas dari SOP Business Project Management PT CGI (SLA Table).
Data ini dimasukkan ke tabel `activity_templates` saat database pertama kali dibuat.

Format: (no, phase, stage, nama aktivitas, task owner, SLA/durasi hari)

Dependensi: karena SLA Table tidak mencantumkan predecessor secara eksplisit,
diasumsikan setiap aktivitas bergantung pada aktivitas sebelumnya
(finish-to-start berurutan: 1 -> 2 -> 3 -> ... -> 28).
Jika ada aktivitas yang sebenarnya bisa berjalan paralel, ubah SOP_DEPENDENCIES di bawah.
"""

SOP_ACTIVITIES = [
    # ---------------- PRE-PROJECT ----------------
    (1, "Pre-Project", "Administration & Agreement", "Send Company Profile, Portfolio and Pricelist to client", "Marketing", 1),
    (2, "Pre-Project", "Administration & Agreement", "Submit Quotation creation to Finance", "Marketing", 1),
    (3, "Pre-Project", "Administration & Agreement", "Preparation and delivery of Quotation Letter", "Finance, Marketing", 2),
    (4, "Pre-Project", "Administration & Agreement", "Send invoice for initial payment / DP", "Marketing", 1),
    (5, "Pre-Project", "Administration & Agreement", "Receive payment confirmation", "Finance, Marketing", 1),
    (6, "Pre-Project", "Onboarding & Asset Collection", "Project Team assignment, appointment of Project Leader, and issuance of LoA", "HR", 1),
    (7, "Pre-Project", "Onboarding & Asset Collection", "Request social media credentials/access", "Project Leader", 1),
    (8, "Pre-Project", "Onboarding & Asset Collection", "Request brand assets from client", "Project Leader", 1),
    (9, "Pre-Project", "Onboarding & Asset Collection", "Collect client's brand information", "Project Leader", 1),
    # ---------------- PROJECT ----------------
    (10, "Project", "Strategy & Planning", "Audit existing social media account", "Project Team", 7),
    (11, "Project", "Strategy & Planning", "Create monthly content strategy", "Project Team", 2),
    (12, "Project", "Strategy & Planning", "Create content planner", "Project Team", 2),
    (13, "Project", "Content Brief & Approval", "Create content brief for feed, story, and reels", "Project Team", 1),
    (14, "Project", "Content Brief & Approval", "Create reels script / shot list (if needed)", "Project Team", 1),
    (15, "Project", "Content Brief & Approval", "Internal review and brief finalization", "Project Team", 1),
    (16, "Project", "Content Brief & Approval", "Share content planner and brief to client", "Project Team", 1),
    (17, "Project", "Content Brief & Approval", "Client review and feedback", "Project Team", 1),
    (18, "Project", "Content Brief & Approval", "Revise and finalize content brief", "Project Team", 1),
    (19, "Project", "Production & Editing", "Edit visual design for stories, feeds and carousels", "Project Team", 10),
    (20, "Project", "Production & Editing", "Edit video for reels", "Project Team", 10),
    (21, "Project", "Production & Editing", "Prepare captions", "Project Team", 1),
    (22, "Project", "Production & Editing", "Prepare hashtags packages", "Project Team", 1),
    (23, "Project", "Preview, Revision & Posting", "Send content preview to client", "Project Team", 1),
    (24, "Project", "Preview, Revision & Posting", "Client approval or minor revision", "Project Team", 3),
    (25, "Project", "Preview, Revision & Posting", "Schedule and publish content", "Project Team", 3),
    # ---------------- POST-PROJECT ----------------
    (26, "Post-Project", "Reporting & Evaluation", "Monitor comments, messages, and engagement", "Project Team", 1),
    (27, "Post-Project", "Reporting & Evaluation", "Create weekly/monthly performance report", "Project Team", 1),
    (28, "Post-Project", "Reporting & Evaluation", "Monthly evaluation and next-month planning", "Project Team", 1),
]

# {no_aktivitas: [no_predecessor, ...]}  -> berurutan 1..28
SOP_DEPENDENCIES = {no: [no - 1] for no in range(2, 29)}
