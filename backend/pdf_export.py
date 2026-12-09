"""
SDMCET Official Timetable PDF Generator (Pure Python, Zero External Dependencies)
Replicates the exact official SDMCET Landscape A4 timetable structure:
- Official Header (Institution, Department, TIME TABLE, Academic Year, W.e.f., Division, Semester, Hall No.)
- Main Grid (Mon-Sat rows, 8:00 AM - 5:00 PM columns, vertical TEA BREAK & LUNCH BREAK columns, merged 2-hr lab cells)
- Course Details Table (Course Code, Course Title, Credits, L-T-P, Course Instructor, Total row)
- Signature Section (HOD CSE on left, Principal on right)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


PAGE_W = 841.89  # A4 Landscape width in points
PAGE_H = 595.28  # A4 Landscape height in points
MARGIN_L = 28.0
MARGIN_R = 28.0
MARGIN_T = 22.0
MARGIN_B = 20.0
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R  # 785.89 pt

DAY_SHORT = {
    "Monday": "Mon",
    "Tuesday": "Tue",
    "Wednesday": "Wed",
    "Thursday": "Thu",
    "Friday": "Fri",
    "Saturday": "Sat",
}
DAYS_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
SEM_ROMAN = {1: "I", 3: "III", 5: "V", 7: "VII"}

TIME_COLUMNS = [
    {"id": 1, "top": "8:00 to", "bot": "9:00 AM", "width": 82.0, "break": None},
    {"id": 2, "top": "9:00 to", "bot": "10:00 AM", "width": 82.0, "break": None},
    {"id": 3, "top": "10:00 AM", "bot": "10:30 AM", "width": 28.0, "break": "TEA"},
    {"id": 4, "top": "10:30 to", "bot": "11:30 AM", "width": 82.0, "break": None},
    {"id": 5, "top": "11:30 to", "bot": "12:30 PM", "width": 82.0, "break": None},
    {"id": 6, "top": "12:30 to", "bot": "1:30 PM", "width": 76.0, "break": None},
    {"id": 7, "top": "1:30 to", "bot": "2:30 PM", "width": 28.0, "break": "LUNCH"},
    {"id": 8, "top": "2:30 to", "bot": "3:30 PM", "width": 102.0, "break": None},
    {"id": 9, "top": "3:30 to", "bot": "4:30 PM", "width": 102.0, "break": None},
    {"id": 10, "top": "4:30 to", "bot": "5:00 PM", "width": 85.89, "break": None},
]
DAYS_COL_W = 36.0


def _pdf_escape(text: str) -> str:
    # Normalize unicode dashes/symbols to WinAnsi-safe ASCII equivalents
    s = (
        str(text or "")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u00b7", "-")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )
    s = s.encode("latin-1", errors="replace").decode("latin-1")
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _approx_width(text: str, font_size: float, bold: bool = False) -> float:
    # Conservative Helvetica average glyph width factor
    factor = 0.56 if bold else 0.52
    wide = sum(1 for ch in text if ch in "MWQGODHKNUBR")
    narrow = sum(1 for ch in text if ch in "il1.,:;!|/-()[] ")
    rest = max(0, len(text) - wide - narrow)
    units = wide * 0.72 + narrow * 0.30 + rest * factor
    return units * font_size


def _wrap_text(text: str, max_w: float, font_size: float, bold: bool = False) -> List[str]:
    if not text:
        return []
    out: List[str] = []
    for raw_line in str(text).split("\n"):
        raw_line = raw_line.strip()
        if not raw_line:
            continue
        words = raw_line.split(" ")
        cur = ""
        for w in words:
            cand = (cur + " " + w).strip()
            if _approx_width(cand, font_size, bold) <= max_w:
                cur = cand
            else:
                if cur:
                    out.append(cur)
                if _approx_width(w, font_size, bold) <= max_w:
                    cur = w
                else:
                    # Hard-split very long token
                    chunk = ""
                    for ch in w:
                        if _approx_width(chunk + ch, font_size, bold) <= max_w:
                            chunk += ch
                        else:
                            if chunk:
                                out.append(chunk)
                            chunk = ch
                    cur = chunk
        if cur:
            out.append(cur)
    return out


def _format_room_short(room_name: str) -> str:
    r = str(room_name or "").strip()
    if r.lower().startswith("hall no."):
        return "R No - " + r.split(".", 1)[1].strip()
    if r.lower().startswith("room no."):
        return "R No - " + r.split(".", 1)[1].strip()
    return r


class _Canvas:
    def __init__(self) -> None:
        self.cmds: List[str] = []

    def _y(self, top_y: float) -> float:
        return PAGE_H - top_y

    def line(self, x1: float, y1_top: float, x2: float, y2_top: float, width: float = 0.6) -> None:
        self.cmds.append(f"{width:.2f} w {x1:.2f} {self._y(y1_top):.2f} m {x2:.2f} {self._y(y2_top):.2f} l S")

    def rect(self, x: float, y_top: float, w: float, h: float, width: float = 0.6, fill_gray: Optional[float] = None) -> None:
        y_bot = self._y(y_top + h)
        if fill_gray is not None:
            self.cmds.append(f"{fill_gray:.2f} g {x:.2f} {y_bot:.2f} {w:.2f} {h:.2f} re f 0 g")
        self.cmds.append(f"{width:.2f} w {x:.2f} {y_bot:.2f} {w:.2f} {h:.2f} re S")

    def text(self, x: float, y_top: float, txt: str, size: float = 8.0, bold: bool = False, align: str = "left") -> None:
        font = "F2" if bold else "F1"
        safe = _pdf_escape(txt)
        w = _approx_width(txt, size, bold)
        if align == "center":
            tx = x - w / 2.0
        elif align == "right":
            tx = x - w
        else:
            tx = x
        ty = self._y(y_top)
        self.cmds.append(f"BT /{font} {size:.2f} Tf 0 g {tx:.2f} {ty:.2f} Td ({safe}) Tj ET")


def _cell_lines_for_entries(entries: List[Dict[str, Any]], is_lab_merged: bool, default_room_id: str) -> List[str]:
    if not entries:
        return []
    if is_lab_merged:
        parts = []
        for e in entries:
            b = e.get("batch_name") or ""
            code = e.get("course_code") or ""
            if b and b != "Full Class":
                parts.append(f"{code} ({b})")
            else:
                parts.append(code)
        # Format 2-3 batch labs cleanly like "22UCSL503 (A1) / 22UCSL504 (A2)"
        if len(parts) <= 2:
            return [" / ".join(parts)]
        return [" / ".join(parts[:2]), " / ".join(parts[2:])]

    # Single-slot cell (regular theory or parallel electives)
    electives = [
        e for e in entries
        if e.get("elective_group_name") or e.get("elective_group_id") or e.get("subject_category") in ("open_elective", "department_elective")
    ]
    if electives or len(entries) > 1:
        lines = []
        for idx, e in enumerate(entries):
            code = e.get("course_code") or ""
            grp = e.get("student_group") or e.get("elective_group_name") or (e.get("batch_name") if e.get("batch_name") != "Full Class" else "")
            shared_divs = e.get("shared_divisions") or []
            div_label = ""
            if len(shared_divs) > 1:
                div_parts = [f"Div {str(d).split('_')[-1]}" for d in shared_divs]
                div_label = " + ".join(div_parts)
            rm = _format_room_short(e.get("room_name") or "")
            seg = code
            if grp:
                seg += f" ({grp})"
            if div_label:
                seg += f" [{div_label}]"
            if rm:
                seg += f" {rm}"
            if idx < len(entries) - 1:
                seg += " /"
            lines.append(seg)
        return lines

    e = entries[0]
    code = e.get("course_code") or ""
    if e.get("room_id") and default_room_id and e.get("room_id") != default_room_id and e.get("type") != "theory":
        return [f"{code} ({_format_room_short(e.get('room_name') or '')})"]
    return [code]


def build_official_sdmcet_pdf(
    timetable_payload: Dict[str, Any],
    data_request: Any,
    division_id: str,
    academic_year: str = "ODD AY 2026-27",
    wef_date: Optional[str] = None,
) -> bytes:
    divisions = {d.id: d for d in data_request.divisions}
    rooms = {r.id: r for r in data_request.rooms}
    courses = list(data_request.courses or [])

    division = divisions.get(division_id)
    if not division:
        raise ValueError(f"Division {division_id} not found")

    sem_roman = SEM_ROMAN.get(division.semester, str(division.semester))
    div_label = f"Div-{division.section}"
    hall_room = rooms.get(division.default_room_id)
    hall_text = hall_room.name if hall_room else division.default_room_id
    if hall_text.lower().startswith("hall no."):
        hall_display = "Hall No.:" + hall_text.split(".", 1)[1].strip()
    else:
        hall_display = f"Hall No.: {hall_text}"

    effective_wef = wef_date or ("03-08-2026" if division.semester == 1 else "12-08-2026")

    div_entries = list((timetable_payload.get("division_view") or {}).get(division_id) or [])
    if not div_entries:
        div_entries = [
            e for e in (timetable_payload.get("schedule") or [])
            if e.get("division_id") == division_id or division_id in (e.get("shared_divisions") or [])
        ]

    # Organize entries by day and slot_id
    by_day: Dict[str, Dict[int, List[Dict[str, Any]]]] = {d: {} for d in DAYS_ORDER}
    for e in div_entries:
        d = e.get("day")
        if d in by_day:
            sid = int(e.get("slot_id") or 0)
            by_day[d].setdefault(sid, []).append(e)

    cv = _Canvas()

    # ------------------------------------------------------------------
    # 1. OFFICIAL HEADER
    # ------------------------------------------------------------------
    center_x = PAGE_W / 2.0
    cv.text(center_x, MARGIN_T + 10, "SDM College of Engineering and Technology, Dharwad", size=11.0, bold=True, align="center")
    cv.text(center_x, MARGIN_T + 23, "Department of Computer Science & Engineering", size=9.5, bold=True, align="center")
    cv.text(center_x, MARGIN_T + 37, "TIME TABLE", size=9.5, bold=True, align="center")

    right_x = PAGE_W - MARGIN_R
    cv.text(right_x, MARGIN_T + 14, f"{academic_year}    {div_label}", size=8.5, bold=True, align="right")
    cv.text(right_x, MARGIN_T + 27, f"w.e.f {effective_wef}", size=8.0, bold=False, align="right")

    cv.text(MARGIN_L, MARGIN_T + 44, f"SEM: {sem_roman}", size=8.5, bold=True, align="left")
    cv.text(MARGIN_L, MARGIN_T + 56, hall_display, size=8.5, bold=True, align="left")

    # ------------------------------------------------------------------
    # 2. MAIN TIMETABLE GRID
    # ------------------------------------------------------------------
    grid_top = MARGIN_T + 63.0
    head_h = 22.0

    # Pre-compute cell text and row heights for Mon-Sat
    row_cells: List[List[Dict[str, Any]]] = []
    row_heights: List[float] = []

    for day in DAYS_ORDER:
        cells_for_day: List[Dict[str, Any]] = []
        max_lines = 1
        i = 0
        while i < len(TIME_COLUMNS):
            col = TIME_COLUMNS[i]
            sid = col["id"]
            if col["break"]:
                cells_for_day.append({"col_idx": i, "span": 1, "break": col["break"], "lines": []})
                i += 1
                continue

            entries = by_day[day].get(sid, [])
            is_lab_pair_start = sid in (1, 4, 8) and any(
                e.get("is_lab") and int(e.get("consecutive_index", 1)) == 1 for e in entries
            )
            # Also check 2-hr consecutive project at (4,5) or (8,9)
            if not is_lab_pair_start and sid in (1, 4, 8) and entries:
                next_entries = by_day[day].get(sid + 1, [])
                if (
                    len(entries) == 1 and len(next_entries) == 1
                    and entries[0].get("course_code") == next_entries[0].get("course_code")
                    and int(next_entries[0].get("consecutive_index", 1)) == 2
                ):
                    is_lab_pair_start = True

            if is_lab_pair_start and i + 1 < len(TIME_COLUMNS) and not TIME_COLUMNS[i + 1]["break"]:
                span_w = col["width"] + TIME_COLUMNS[i + 1]["width"]
                lab_entries = [e for e in entries if int(e.get("consecutive_index", 1)) == 1]
                raw_lines = _cell_lines_for_entries(lab_entries, True, division.default_room_id)
                wrapped: List[str] = []
                for ln in raw_lines:
                    wrapped.extend(_wrap_text(ln, span_w - 6, 7.2, bold=False))
                max_lines = max(max_lines, len(wrapped))
                cells_for_day.append({"col_idx": i, "span": 2, "break": None, "lines": wrapped, "width": span_w})
                i += 2
                continue

            if day == "Saturday" and sid >= 6:
                raw_lines = []
            else:
                raw_lines = _cell_lines_for_entries(entries, False, division.default_room_id)
            wrapped = []
            for ln in raw_lines:
                wrapped.extend(_wrap_text(ln, col["width"] - 6, 7.0, bold=False))
            max_lines = max(max_lines, len(wrapped))
            cells_for_day.append({"col_idx": i, "span": 1, "break": None, "lines": wrapped, "width": col["width"]})
            i += 1

        row_cells.append(cells_for_day)
        row_heights.append(max(24.0, max_lines * 9.0 + 8.0))

    # Draw Main Grid Header
    x = MARGIN_L
    cv.rect(x, grid_top, DAYS_COL_W, head_h, fill_gray=0.95)
    cv.text(x + DAYS_COL_W / 2.0, grid_top + 13.5, "Days", size=8.0, bold=True, align="center")
    x += DAYS_COL_W

    col_x_starts: List[float] = []
    for col in TIME_COLUMNS:
        col_x_starts.append(x)
        cv.rect(x, grid_top, col["width"], head_h, fill_gray=0.95)
        if col["break"]:
            cv.text(x + col["width"] / 2.0, grid_top + 9.0, col["top"], size=5.7, bold=True, align="center")
            cv.text(x + col["width"] / 2.0, grid_top + 18.0, col["bot"], size=5.7, bold=True, align="center")
        else:
            cv.text(x + col["width"] / 2.0, grid_top + 9.0, col["top"], size=7.2, bold=True, align="center")
            cv.text(x + col["width"] / 2.0, grid_top + 18.0, col["bot"], size=7.2, bold=True, align="center")
        x += col["width"]

    # Draw Day Rows
    cur_y = grid_top + head_h
    total_grid_body_h = sum(row_heights)
    for d_idx, day in enumerate(DAYS_ORDER):
        rh = row_heights[d_idx]
        # Day label cell
        cv.rect(MARGIN_L, cur_y, DAYS_COL_W, rh)
        cv.text(MARGIN_L + DAYS_COL_W / 2.0, cur_y + rh / 2.0 + 2.5, DAY_SHORT[day], size=8.0, bold=True, align="center")

        for cell in row_cells[d_idx]:
            if cell["break"]:
                continue
            cx = col_x_starts[cell["col_idx"]]
            cw = cell["width"]
            cv.rect(cx, cur_y, cw, rh)
            lines = cell["lines"]
            if lines:
                line_h = 8.6
                block_h = len(lines) * line_h
                start_ty = cur_y + (rh - block_h) / 2.0 + 6.8
                for li, txt in enumerate(lines):
                    cv.text(cx + cw / 2.0, start_ty + li * line_h, txt, size=7.0, bold=False, align="center")
        cur_y += rh

    # Draw vertical TEA BREAK and LUNCH BREAK columns spanning all 6 day rows
    for c_idx, col in enumerate(TIME_COLUMNS):
        if not col["break"]:
            continue
        bx = col_x_starts[c_idx]
        bw = col["width"]
        by = grid_top + head_h
        cv.rect(bx, by, bw, total_grid_body_h)
        words = ("TEA", "BREAK") if col["break"] == "TEA" else ("LUNCH", "BREAK")
        letters = list(words[0]) + [" "] + list(words[1])
        step = min(11.0, (total_grid_body_h - 14.0) / max(1, len(letters)))
        start_ly = by + (total_grid_body_h - (len(letters) - 1) * step) / 2.0 + 2.5
        for li, ch in enumerate(letters):
            if ch.strip():
                cv.text(bx + bw / 2.0, start_ly + li * step, ch, size=7.2, bold=True, align="center")

    # ------------------------------------------------------------------
    # 3. COURSE DETAILS TABLE (Sorted Descending by Credits, Stable Syllabus Order)
    # ------------------------------------------------------------------
    course_rows_map: Dict[str, Dict[str, Any]] = {}
    div_catalog: Dict[str, Any] = {}
    for c in courses:
        if c.division_id != division_id:
            continue
        existing = div_catalog.get(c.code)
        # Prefer primary/integrated course definition (theory / lecture_hours > 0) over lab helper with same code
        if existing is None or (existing.type == "lab" and c.type != "lab"):
            div_catalog[c.code] = c

    # Track whether a code has an explicit elective group entry so non-grouped rows merge cleanly
    elective_group_for_code: Dict[str, str] = {}
    for e in div_entries:
        c_code = e.get("course_code") or ""
        grp_val = e.get("student_group") or e.get("elective_group_name") or ""
        if grp_val and grp_val != "Full Class" and (
            e.get("elective_group_name") or e.get("subject_category") in ("open_elective", "department_elective")
        ):
            elective_group_for_code.setdefault(c_code, grp_val)

    for seq_idx, e in enumerate(div_entries):
        code = e.get("course_code") or ""
        is_elec = bool(
            e.get("elective_group_name")
            or e.get("elective_group_id")
            or e.get("subject_category") in ("open_elective", "department_elective")
        )
        grp = (e.get("student_group") or e.get("elective_group_name") or "") if is_elec else ""
        if not grp and code in elective_group_for_code:
            grp = elective_group_for_code[code]
        key = f"{code}|{grp}"

        src = div_catalog.get(code)
        is_lab_entry = bool(e.get("is_lab") or e.get("type") == "lab" or (src and src.type == "lab"))
        # Requirement 5: Display ONLY main Course Instructor name for laboratory subjects
        fac_list: List[str] = []
        raw_fac_names = (
            [e.get("primary_teacher_name") or ""]
            if is_lab_entry
            else [e.get("primary_teacher_name") or ""] + list(e.get("secondary_teacher_names") or [])
        )
        for fname in raw_fac_names:
            if fname and fname not in fac_list:
                fac_list.append(fname)

        shared_divs = e.get("shared_divisions") or []
        div_label = " + ".join([f"Div {str(d).split('_')[-1]}" for d in shared_divs]) if len(shared_divs) > 1 else ""
        comb_cnt = int(e.get("combined_student_count") or 0)

        if key in course_rows_map:
            row = course_rows_map[key]
            existing_facs = [x.strip() for x in row["instructor"].split("/") if x.strip()]
            for fn in fac_list:
                if fn not in existing_facs:
                    existing_facs.append(fn)
            row["instructor"] = " / ".join(existing_facs)
            if is_elec and grp and grp != "Full Class":
                allocs = e.get("student_allocations") or []
                alloc_parts = []
                if div_label:
                    alloc_parts.append(div_label)
                if comb_cnt > 0 and len(shared_divs) > 1:
                    alloc_parts.append(f"{comb_cnt} students")
                if allocs:
                    alloc_parts.append(", ".join(allocs))
                alloc_str = f" ({grp}: {' | '.join(alloc_parts)})" if alloc_parts else f" ({grp})"
                base_title = src.name if src else (e.get("course_name") or code)
                row["title"] = f"{base_title}{alloc_str}"
            continue

        if src and (src.type != "lab" or (src.lecture_hours or 0) > 0):
            title = src.name
            cr_val = int(src.credits or 0)
            ltp = f"{src.lecture_hours or 0}-{src.tutorial_hours or 0}-{src.practical_hours or 0}"
            is_audit = src.type == "audit" or cr_val == 0
        else:
            title = e.get("course_name") or (src.name if src else code)
            if src:
                cr_val = 1 if src.type == "lab" else int(src.credits or 0)
                ltp = f"{src.lecture_hours or 0}-{src.tutorial_hours or 0}-{src.practical_hours or 0}"
                is_audit = src.type == "audit" or cr_val == 0
            else:
                cr_val = 1 if is_lab_entry else int(e.get("credits") or 3)
                ltp = "0-0-2" if is_lab_entry else "3-0-0"
                is_audit = cr_val == 0

        if grp and grp != "Full Class" and (is_elec or code in elective_group_for_code):
            allocs = e.get("student_allocations") or []
            alloc_parts = []
            if div_label:
                alloc_parts.append(div_label)
            if comb_cnt > 0 and len(shared_divs) > 1:
                alloc_parts.append(f"{comb_cnt} students")
            if allocs:
                alloc_parts.append(", ".join(allocs))
            alloc_str = f" ({grp}: {' | '.join(alloc_parts)})" if alloc_parts else f" ({grp})"
            title = f"{title}{alloc_str}"

        syl_ord = int(getattr(src, "syllabus_order", 0) or 0) if src else 0
        course_rows_map[key] = {
            "code": code,
            "title": title,
            "credits": cr_val,
            "credits_str": "Audit" if is_audit else str(cr_val),
            "ltp": ltp,
            "instructor": " / ".join(fac_list),
            "_syllabus_order": syl_ord if syl_ord > 0 else 10000 + seq_idx,
            "_seq": seq_idx,
        }

    # Include catalog courses not yet placed (if schedule only covers part of semester) unless div_entries exists for partial manual views
    if not div_entries and div_catalog:
        for idx_c, src in enumerate(div_catalog.values()):
            cr_val = 1 if src.type == "lab" else int(src.credits or 0)
            syl_ord = int(getattr(src, "syllabus_order", 0) or 0)
            course_rows_map[f"{src.code}|"] = {
                "code": src.code,
                "title": src.name,
                "credits": cr_val,
                "credits_str": "Audit" if (cr_val == 0 or src.type == "audit") else str(cr_val),
                "ltp": f"{src.lecture_hours or 0}-{src.tutorial_hours or 0}-{src.practical_hours or 0}",
                "instructor": "",
                "_syllabus_order": syl_ord if syl_ord > 0 else 10000 + idx_c,
                "_seq": idx_c,
            }

    # Stable descending sort by Credits, preserving original syllabus order for ties
    course_list = sorted(
        course_rows_map.values(),
        key=lambda r: (-int(r["credits"] if isinstance(r["credits"], int) else 0), r["_syllabus_order"], r["_seq"]),
    )
    total_credits = sum(r["credits"] for r in course_list if isinstance(r["credits"], int))

    ct_top = cur_y + 10.0
    sig_reserve = 56.0
    avail_h = (PAGE_H - MARGIN_B - sig_reserve) - ct_top
    ct_cols = [
        ("Course Code", 92.0, "left"),
        ("Course Title", 295.0, "left"),
        ("Credits", 52.0, "center"),
        ("L-T-P", 62.0, "center"),
        ("Course Instructor", 284.89, "left"),
    ]
    ct_head_h = 15.0
    ct_total_h = 14.0
    n_rows = max(1, len(course_list))
    row_h = min(14.5, max(10.5, (avail_h - ct_head_h - ct_total_h) / n_rows))
    ct_font = 7.2 if row_h >= 12.5 else 6.4

    # Header
    cx = MARGIN_L
    for title, w, align in ct_cols:
        cv.rect(cx, ct_top, w, ct_head_h, fill_gray=0.95)
        tx = cx + w / 2.0 if align == "center" else cx + 4.0
        cv.text(tx, ct_top + 10.5, title, size=7.6, bold=True, align="center" if align == "center" else "left")
        cx += w

    cy = ct_top + ct_head_h
    if not course_list:
        cv.rect(MARGIN_L, cy, CONTENT_W, row_h)
        cv.text(MARGIN_L + CONTENT_W / 2.0, cy + row_h / 2.0 + 2.2, "No classes scheduled for this division.", size=7.5, align="center")
        cy += row_h
    else:
        for row in course_list:
            vals = [row["code"], row["title"], row["credits_str"], row["ltp"], row["instructor"]]
            cx = MARGIN_L
            for (title, w, align), val in zip(ct_cols, vals):
                cv.rect(cx, cy, w, row_h)
                clipped = _wrap_text(str(val), w - 7, ct_font, bold=False)
                line_txt = clipped[0] if clipped else ""
                tx = cx + w / 2.0 if align == "center" else cx + 4.0
                cv.text(tx, cy + row_h / 2.0 + 2.3, line_txt, size=ct_font, bold=False, align="center" if align == "center" else "left")
                cx += w
            cy += row_h

    # Total row
    w_total_label = ct_cols[0][1] + ct_cols[1][1]
    cv.rect(MARGIN_L, cy, w_total_label, ct_total_h)
    cv.text(MARGIN_L + w_total_label / 2.0, cy + 10.0, "Total", size=7.6, bold=True, align="center")
    cx = MARGIN_L + w_total_label
    cv.rect(cx, cy, ct_cols[2][1], ct_total_h)
    cv.text(cx + ct_cols[2][1] / 2.0, cy + 10.0, str(total_credits), size=7.6, bold=True, align="center")
    cx += ct_cols[2][1]
    cv.rect(cx, cy, ct_cols[3][1], ct_total_h)
    cx += ct_cols[3][1]
    cv.rect(cx, cy, ct_cols[4][1], ct_total_h)
    cy += ct_total_h

    # ------------------------------------------------------------------
    # 4. SIGNATURE SECTION (HOD CSE left, Principal right)
    # ------------------------------------------------------------------
    sig_y = max(cy + 34.0, PAGE_H - MARGIN_B - 10.0)
    cv.text(MARGIN_L + 70.0, sig_y, "HOD CSE", size=8.5, bold=True, align="center")
    cv.text(PAGE_W - MARGIN_R - 70.0, sig_y, "Principal", size=8.5, bold=True, align="center")

    # Assemble valid single-page PDF 1.4 binary
    stream_data = "\n".join(cv.cmds).encode("latin-1")
    objects: List[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            f"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W:.2f} {PAGE_H:.2f}] "
            f"/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>\nendobj\n"
        ).encode("latin-1"),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>\nendobj\n",
        (
            f"6 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("latin-1")
            + stream_data
            + b"\nendstream\nendobj\n"
        ),
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets: List[int] = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(pdf)
