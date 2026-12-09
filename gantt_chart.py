"""
gantt_chart.py
==============
Membuat Gantt Chart dalam bentuk HTML + CSS (tanpa library grafik).
- Kolom kiri (No, Activity, Task Owner, SLA) tetap di tempat (sticky).
- Timeline di kanan bisa digeser ke samping (horizontal scroll).
- Skala: Day (setiap tanggal), Week (setiap minggu), Month (setiap bulan).
- Saat dibuka, timeline otomatis bergeser ke posisi "hari ini".

File ini tidak bergantung pada Streamlit, sehingga bisa diuji/di-preview sendiri.
"""

from datetime import date, timedelta
from html import escape

ROW_H = 34          # tinggi baris aktivitas (px)
LEFT_W = 400        # lebar kolom kiri (px)
UNIT_PX = {"Day": 34, "Week": 14, "Month": 5}   # lebar 1 hari pada tiap skala

PLUM, PURPLE, SOFT, BORDER, TEXT, MUTED = "#342756", "#7963A6", "#F2EEFA", "#E5E0ED", "#282333", "#70677F"


def _e(v) -> str:
    return escape("" if v is None else str(v))


def month_start(d: date) -> date:
    return d.replace(day=1)


def next_month(d: date) -> date:
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1)


def timeline_range(starts, finishes, scale: str, today: date):
    """Menentukan tanggal awal & akhir timeline (dengan sedikit ruang di kiri/kanan)."""
    lo, hi = min(starts), max(finishes)
    if lo - timedelta(days=30) <= today < lo:       # proyek belum mulai: tampilkan juga "hari ini"
        lo = today
    if scale == "Day":
        return lo - timedelta(days=2), hi + timedelta(days=5)
    if scale == "Week":
        start = lo - timedelta(days=lo.weekday())                      # Senin
        end = hi + timedelta(days=6 - hi.weekday()) + timedelta(days=7)  # Minggu + 1 minggu
        return start, end
    return month_start(lo), next_month(hi) - timedelta(days=1)


def build_gantt_html(rows, range_start: date, range_end: date, scale: str, today: date,
                     project_start: date, colors: dict, max_height: int = 680) -> str:
    """
    rows: list dict. Jenis baris:
        {"kind": "phase", "label": "..."}
        {"kind": "stage", "label": "..."}
        {"kind": "act", "no": "10", "name": "...", "owner": "...", "sla": 7,
         "start": date, "finish": date, "status": "Completed",
         "base_start": date|None, "base_finish": date|None, "tooltip": "..."}
    """
    u = UNIT_PX[scale]
    n_days = (range_end - range_start).days + 1
    width = n_days * u

    def x(d: date) -> int:
        return (d - range_start).days * u

    # ---------- background grid ----------
    first_monday_off = ((7 - range_start.weekday()) % 7) * u          # posisi Senin pertama
    weekend = (f"linear-gradient(90deg, transparent {5 * u}px, rgba(183,167,217,0.16) {5 * u}px)")
    if scale == "Day":
        bg = (f"background-image: linear-gradient(90deg, {BORDER} 1px, transparent 1px), {weekend};"
              f"background-size: {u}px 100%, {7 * u}px 100%;"
              f"background-position: 0 0, {first_monday_off}px 0;")
    elif scale == "Week":
        bg = (f"background-image: linear-gradient(90deg, {BORDER} 1px, transparent 1px), {weekend};"
              f"background-size: {7 * u}px 100%, {7 * u}px 100%;"
              f"background-position: {first_monday_off}px 0, {first_monday_off}px 0;")
    else:
        bg = ""

    month_lines = ""
    if scale == "Month":
        m = next_month(range_start)
        while m <= range_end:
            month_lines += f"<div class='vline' style='left:{x(m)}px'></div>"
            m = next_month(m)

    def markers() -> str:
        out = ""
        if range_start <= project_start <= range_end:
            out += f"<div class='mark start' style='left:{x(project_start)}px'></div>"
        if range_start <= today <= range_end:
            off = u // 2 if scale == "Day" else 0
            out += f"<div class='mark today' style='left:{x(today) + off}px'></div>"
        return out

    # ---------- header ----------
    months_html = ""
    m = month_start(range_start)
    while m <= range_end:
        seg_start = max(m, range_start)
        seg_end = min(next_month(m) - timedelta(days=1), range_end)
        w = ((seg_end - seg_start).days + 1) * u
        label = m.strftime("%B %Y") if w >= 110 else (m.strftime("%b %y") if w >= 44 else "")
        months_html += (f"<div class='mseg' style='left:{x(seg_start)}px;width:{w}px'>"
                        f"<span>{label}</span></div>")
        m = next_month(m)

    lower = ""
    if scale == "Day":
        d = range_start
        while d <= range_end:
            cls = "dcell we" if d.weekday() >= 5 else "dcell"
            if d == today:
                cls += " td"
            lower += (f"<div class='{cls}' style='left:{x(d)}px;width:{u}px'><b>{d:%d}</b>"
                      f"<span>{d.strftime('%a')[:2]}</span></div>")
            d += timedelta(days=1)
    elif scale == "Week":
        d = range_start + timedelta(days=(7 - range_start.weekday()) % 7)
        while d <= range_end:
            lower += (f"<div class='wcell' style='left:{x(d)}px;width:{7 * u}px'><b>{d:%d %b}</b>"
                      f"<span>W{d.isocalendar()[1]}</span></div>")
            d += timedelta(days=7)

    header_h = 80 if scale != "Month" else 44
    today_tag = ""
    if range_start <= today <= range_end:
        off = u // 2 if scale == "Day" else 0
        today_tag = (f"<div class='todaytag' style='left:{x(today) + off}px;top:{header_h - 17}px'>"
                     f"Today</div>")

    head = (f"<thead><tr><th class='left' style='height:{header_h}px'><div class='lc head'>"
            f"<span class='no'>No</span><span class='nm'>Activity</span><span class='ow'>Task Owner</span>"
            f"<span class='sla'>SLA</span></div></th>"
            f"<th class='tl'><div class='hdr' style='width:{width}px;height:{header_h}px'>"
            f"<div class='mrow'>{months_html}</div><div class='lrow'>{lower}</div>{today_tag}</div></th></tr></thead>")

    # ---------- body ----------
    body = []
    for r in rows:
        if r["kind"] in ("phase", "stage"):
            body.append(
                f"<tr class='{r['kind']}'><td class='left'><div class='lc'>{_e(r['label'])}</div></td>"
                f"<td class='tl'><div class='track' style='width:{width}px'>{month_lines}{markers()}</div></td></tr>")
            continue
        color = colors.get(r["status"], "#B7A7D9")
        bars = ""
        if r.get("base_start") and r.get("base_finish"):
            bs, bf = max(r["base_start"], range_start), min(r["base_finish"], range_end)
            if bs <= bf:
                bars += (f"<div class='ghost' style='left:{x(bs)}px;width:{(bf - bs).days * u + u}px'"
                         f" title='Planned (baseline)'></div>")
        s, f = max(r["start"], range_start), min(r["finish"], range_end)
        if s <= f:
            w = max((f - s).days * u + u - 2, 4)
            txt = f"{r['sla']}d" if w >= 40 else ""
            bars += (f"<div class='bar' style='left:{x(s) + 1}px;width:{w}px;background:{color}'"
                     f" title='{_e(r['tooltip'])}'>{txt}</div>")
        body.append(
            f"<tr class='act'><td class='left'><div class='lc' title='{_e(r['tooltip'])}'>"
            f"<span class='no'>{_e(r['no'])}</span><span class='nm'>{_e(r['name'])}</span>"
            f"<span class='ow'>{_e(r['owner'])}</span><span class='sla'>{_e(r['sla'])}d</span></div></td>"
            f"<td class='tl'><div class='track' style='width:{width}px;{bg}'>{month_lines}{markers()}{bars}</div>"
            f"</td></tr>")

    scroll_to = x(today) if range_start <= today <= range_end else x(max(project_start, range_start))

    css = f"""
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: "Source Sans 3", "Source Sans Pro", -apple-system, "Segoe UI", Roboto, sans-serif;
           color: {TEXT}; background: transparent; }}
    .wrap {{ overflow: auto; max-height: {max_height}px; border: 1px solid {BORDER}; border-radius: 12px;
             background: #fff; }}
    table {{ border-collapse: separate; border-spacing: 0; }}
    th, td {{ padding: 0; margin: 0; }}
    thead th {{ position: sticky; top: 0; z-index: 3; background: #fff; border-bottom: 1px solid {BORDER};
                vertical-align: bottom; text-align: left; font-weight: normal; }}
    th.left, td.left {{ position: sticky; left: 0; z-index: 2; background: #fff; width: {LEFT_W}px;
                        min-width: {LEFT_W}px; max-width: {LEFT_W}px; border-right: 1px solid {BORDER}; }}
    thead th.left {{ z-index: 4; }}
    .lc {{ display: flex; align-items: center; gap: 8px; height: {ROW_H}px; padding: 0 12px; font-size: 13px; }}
    .lc .no {{ width: 24px; color: {MUTED}; font-variant-numeric: tabular-nums; }}
    .lc .nm {{ flex: 1; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }}
    .lc .ow {{ width: 92px; color: {MUTED}; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }}
    .lc .sla {{ width: 34px; text-align: right; color: {MUTED}; }}
    .lc.head {{ height: auto; padding-bottom: 8px; font-size: 11px; font-weight: 700; text-transform: uppercase;
                letter-spacing: .03em; color: {MUTED}; }}
    .lc.head span {{ color: {MUTED}; }}
    tr.act td {{ border-bottom: 1px solid #F1EEF6; }}
    tr.phase td {{ background: {SOFT}; }}
    tr.phase .lc {{ height: 30px; color: {PLUM}; font-weight: 700; font-size: 12px; text-transform: uppercase;
                    letter-spacing: .04em; background: {SOFT}; }}
    tr.stage td {{ background: #FCFBFE; }}
    tr.stage .lc {{ height: 28px; color: {PURPLE}; font-weight: 650; font-size: 12.5px; background: #FCFBFE; }}
    .track {{ position: relative; height: {ROW_H}px; }}
    tr.phase .track {{ height: 30px; }}
    tr.stage .track {{ height: 28px; }}
    .bar {{ position: absolute; top: 8px; height: 18px; border-radius: 5px; color: #fff; font-size: 11px;
            font-weight: 700; line-height: 18px; padding-left: 6px; overflow: hidden; white-space: nowrap;
            box-shadow: 0 1px 2px rgba(52,39,86,.18); cursor: default; }}
    .ghost {{ position: absolute; top: 27px; height: 4px; border-radius: 3px; background: #CFC6E3; }}
    .vline {{ position: absolute; top: 0; bottom: 0; width: 1px; background: {BORDER}; }}
    .mark {{ position: absolute; top: 0; bottom: 0; width: 0; border-left: 2px dotted; z-index: 1; }}
    .mark.today {{ border-color: #D64545; }}
    .mark.start {{ border-color: #3FA86B; }}
    .hdr {{ position: relative; }}
    .mrow {{ position: absolute; top: 0; left: 0; right: 0; height: 24px; }}
    .mseg {{ position: absolute; top: 0; height: 24px; line-height: 24px; font-size: 12px; font-weight: 700;
             color: {PLUM}; border-left: 1px solid {BORDER}; white-space: nowrap; }}
    .mseg span {{ position: sticky; left: {LEFT_W + 8}px; padding: 0 8px; background: #fff; }}
    .lrow {{ position: absolute; top: 26px; left: 0; right: 0; height: 36px; }}
    .dcell {{ position: absolute; top: 0; height: 36px; text-align: center; font-size: 12px; line-height: 1.15;
              padding-top: 3px; color: {TEXT}; border-left: 1px solid {BORDER}; }}
    .dcell b {{ display: block; font-weight: 650; }}
    .dcell span {{ display: block; font-size: 10px; color: {MUTED}; }}
    .dcell.we {{ background: rgba(183,167,217,0.16); }}
    .dcell.td {{ background: #D64545; color: #fff; border-radius: 6px; }}
    .dcell.td span {{ color: #fff; }}
    .wcell {{ position: absolute; top: 0; height: 36px; padding: 3px 0 0 6px; font-size: 12px; line-height: 1.15;
              border-left: 1px solid {BORDER}; white-space: nowrap; }}
    .wcell b {{ display: block; font-weight: 650; }}
    .wcell span {{ display: block; font-size: 10px; color: {MUTED}; }}
    .todaytag {{ position: absolute; transform: translateX(-50%); background: #D64545; color: #fff;
                 font-size: 10px; font-weight: 700; padding: 1px 6px; border-radius: 999px; z-index: 2; }}
    """
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{css}</style></head><body>"
            f"<div class='wrap' id='wrap'><table>{head}<tbody>{''.join(body)}</tbody></table></div>"
            f"<script>var w=document.getElementById('wrap');w.scrollLeft=Math.max(0,{scroll_to}-240);</script>"
            f"</body></html>")


def estimate_height(rows, scale: str, max_height: int = 680) -> int:
    """Tinggi iframe yang dibutuhkan (dibatasi max_height; sisanya bisa di-scroll)."""
    h = 80 if scale != "Month" else 44
    for r in rows:
        h += ROW_H + 1 if r["kind"] == "act" else (31 if r["kind"] == "phase" else 29)
    return min(h + 24, max_height + 4)
