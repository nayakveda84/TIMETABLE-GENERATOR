"""
SDMCET CampusFlow - Centralized Global Clash Detection & Agentic AI Resolution Engine

Provides:
1. Unified ingestion of all saved weekly assignments across:
   - Day-wise assignments (Monday - Saturday)
   - Dynamic elective groups (Open Elective / Department Elective)
   - Batch-wise manual laboratory assignments
   - Faculty availability & workload limits
2. Deterministic global clash validation across ALL semesters, divisions,
   batches, rooms, all three laboratory faculty members, and elective student groups.
3. Agentic AI resolution planner that inspects every conflict, searches real
   availability and faculty workloads, runs counterfactual re-validation on every
   candidate fix, and returns verified non-destructive resolution proposals for
   administrator approval.
"""

from __future__ import annotations

import copy
import math
import uuid
from collections import defaultdict
from typing import Any, Dict, List, Optional, Set, Tuple

import advanced_features as adv


def _slot_map(data) -> Dict[int, Any]:
    return {int(s.id): s for s in data.config.slots}


def _valid_lab_pairs(day: str) -> List[Tuple[int, int]]:
    if str(day).lower() == "saturday":
        return [(1, 2), (4, 5)]
    return [(1, 2), (4, 5), (8, 9)]


def _normalize_student_tokens(
    division_id: str,
    shared_divisions: List[str],
    student_group: str,
    student_allocations: List[str],
    is_elective: bool,
    batch_name: str,
) -> Tuple[bool, Set[str], Set[str]]:
    """
    Compute (is_full_class, participating_divisions, normalized_student_tokens).
    Used for accurate student-group clash detection across divisions and electives.
    """
    part_divs: Set[str] = set(d for d in (shared_divisions or []) if d)
    if division_id:
        part_divs.add(division_id)

    clean_allocs = [str(x).strip().upper() for x in (student_allocations or []) if str(x).strip()]
    for tok in clean_allocs:
        if ":" in tok:
            part_divs.add(tok.split(":", 1)[0])

    if not is_elective:
        b_upper = (batch_name or "Full Class").strip().upper()
        if b_upper in ("FULL CLASS", "ALL", ""):
            return True, part_divs, {f"DIV_FULL:{division_id}".upper()}
        sub_batches = [b.strip() for b in str(batch_name).split(",") if b.strip()]
        return False, part_divs, {f"{division_id}:{b}".upper() for b in (sub_batches or [batch_name])}

    # Elective session
    tokens: Set[str] = set(clean_allocs)
    sgroup = (student_group or batch_name or "").strip()
    is_full = sgroup.upper() in ("FULL CLASS", "ALL") and not tokens
    if not tokens:
        if is_full:
            for d in part_divs:
                tokens.add(f"DIV_FULL:{d}".upper())
        elif sgroup:
            for d in part_divs:
                tokens.add(f"{d}:{sgroup}".upper())
    return is_full, part_divs, tokens


def collect_global_records(
    data,
    day_assignments: Optional[List[Dict[str, Any]]] = None,
    elective_groups: Optional[List[Dict[str, Any]]] = None,
    lab_assignments: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """
    Collect and normalize all saved assignments from SQLite (or explicit inputs)
    across all semesters, divisions, batches, and elective groups.
    """
    days_list = day_assignments if day_assignments is not None else adv.list_day_assignments()
    eg_list = elective_groups if elective_groups is not None else adv.list_elective_groups()
    lab_list = lab_assignments if lab_assignments is not None else adv.list_lab_assignments()

    slots = _slot_map(data)
    divisions = {d.id: d for d in data.divisions}
    teachers = {t.id: t for t in data.teachers}
    rooms = {r.id: r for r in data.rooms}

    records: List[Dict[str, Any]] = []

    # 1. Day-wise assignments (Monday - Saturday)
    for item in days_list:
        day = item.get("day") or ""
        div_id = item.get("division_id") or ""
        div = divisions.get(div_id)
        raw_stype = str(item.get("subject_category") or item.get("session_type") or item.get("type") or "theory").lower()
        if raw_stype in ("lab", "laboratory"):
            stype = "lab"
        elif raw_stype in ("open_elective", "open"):
            stype = "open_elective"
        elif raw_stype in ("department_elective", "professional_elective", "dept_elective", "dept"):
            stype = "department_elective"
        elif raw_stype == "project":
            stype = "project"
        else:
            stype = "theory"

        is_lab = stype == "lab"
        is_elective = stype in ("open_elective", "department_elective") or bool(item.get("elective_group_id") or item.get("elective_group"))

        slot_ids = [int(s) for s in (item.get("slot_ids") or []) if str(s).isdigit()]
        if not slot_ids and item.get("start_slot") is not None:
            s0 = int(item["start_slot"])
            slot_ids = [s0, s0 + 1] if is_lab else [s0]

        start_t = item.get("start_time") or (slots[slot_ids[0]].start_time if slot_ids and slot_ids[0] in slots else "")
        end_t = item.get("end_time") or (slots[slot_ids[-1]].end_time if slot_ids and slot_ids[-1] in slots else "")

        p_tid = item.get("primary_teacher_id") or ""
        sec_ids = [x for x in (item.get("secondary_teacher_ids") or []) if x]
        if not sec_ids and is_lab:
            a1 = item.get("additional_teacher_1_id") or ""
            a2 = item.get("additional_teacher_2_id") or ""
            sec_ids = [x for x in (a1, a2) if x]

        room_id = item.get("room_id") or ""
        batch_name = item.get("batch_name") or ("Full Class" if not is_lab else "")
        student_group = item.get("student_group") or (batch_name if is_elective else "")
        shared_divs = list(item.get("shared_divisions") or ([div_id] if div_id else []))
        student_allocs = list(item.get("student_allocations") or [])

        records.append({
            "uid": f"DAY:{item.get('id')}",
            "source_type": "day_assignment",
            "source_id": str(item.get("id") or ""),
            "day": day,
            "slot_ids": slot_ids,
            "start_slot": slot_ids[0] if slot_ids else 0,
            "start_time": start_t,
            "end_time": end_t,
            "time_range": f"{start_t} – {end_t}" if start_t and end_t else "",
            "semester": int(item.get("semester") or (div.semester if div else 0)),
            "division_id": div_id,
            "division_name": item.get("division_name") or (div.name if div else div_id),
            "shared_divisions": shared_divs,
            "session_type": stype,
            "subject_category": "regular_theory" if stype == "theory" else stype,
            "is_lab": is_lab,
            "is_elective": is_elective,
            "course_id": item.get("course_id") or "",
            "subject_code": item.get("subject_code") or "",
            "subject_name": item.get("subject_name") or "",
            "batch_name": student_group if is_elective and student_group else batch_name,
            "elective_group_id": item.get("elective_group_id") or "",
            "elective_group_name": item.get("elective_group_name") or item.get("elective_group") or "",
            "student_group": student_group,
            "student_allocations": student_allocs,
            "primary_teacher_id": p_tid,
            "primary_teacher_name": teachers[p_tid].name if p_tid in teachers else (item.get("primary_teacher_name") or p_tid),
            "additional_teacher_1_id": sec_ids[0] if len(sec_ids) > 0 else (item.get("additional_teacher_1_id") or ""),
            "additional_teacher_2_id": sec_ids[1] if len(sec_ids) > 1 else (item.get("additional_teacher_2_id") or ""),
            "secondary_teacher_ids": sec_ids,
            "secondary_teacher_names": [teachers[tid].name if tid in teachers else tid for tid in sec_ids],
            "room_id": room_id,
            "room_name": rooms[room_id].name if room_id in rooms else (item.get("room_name") or room_id),
            "credits": int(item.get("credits") or (1 if is_lab else 3)),
            "duration_hours": len(slot_ids) or (2 if is_lab else 1),
            "combined_student_count": int(item.get("combined_student_count") or 0),
            "combined_group_id": str(item.get("combined_group_id") or item.get("elective_group_id") or ""),
        })

    # 2. Dynamic Elective Groups
    for eg in eg_list:
        day = eg.get("day") or ""
        slot_ids = [int(s) for s in (eg.get("slot_ids") or []) if str(s).isdigit()]
        if not slot_ids and eg.get("start_slot") is not None and str(eg.get("start_slot")).isdigit():
            slot_ids = [int(eg["start_slot"])]
        if not day or not slot_ids:
            # Skip unscheduled elective group templates without day/time
            continue
        div_id = eg.get("division_id") or ""
        div = divisions.get(div_id)
        etype = str(eg.get("elective_type") or "open_elective").lower()
        if etype in ("open", "open_elective"):
            stype = "open_elective"
        else:
            stype = "department_elective"

        start_t = eg.get("start_time") or (slots[slot_ids[0]].start_time if slot_ids[0] in slots else "")
        end_t = eg.get("end_time") or (slots[slot_ids[-1]].end_time if slot_ids[-1] in slots else "")
        p_tid = eg.get("teacher_id") or eg.get("primary_teacher_id") or ""
        room_id = eg.get("room_id") or ""
        sgroup = eg.get("student_group") or eg.get("group_name") or "Elective Group"
        shared_divs = list(eg.get("shared_divisions") or ([div_id] if div_id else []))
        student_allocs = list(eg.get("student_allocations") or [])

        records.append({
            "uid": f"ELEC:{eg.get('id')}",
            "source_type": "elective_group",
            "source_id": str(eg.get("id") or ""),
            "day": day,
            "slot_ids": slot_ids,
            "start_slot": slot_ids[0],
            "start_time": start_t,
            "end_time": end_t,
            "time_range": f"{start_t} – {end_t}" if start_t and end_t else "",
            "semester": int(eg.get("semester") or (div.semester if div else 0)),
            "division_id": div_id,
            "division_name": eg.get("division_name") or (div.name if div else div_id),
            "shared_divisions": shared_divs,
            "session_type": stype,
            "subject_category": stype,
            "is_lab": False,
            "is_elective": True,
            "course_id": eg.get("course_id") or f"EG_{eg.get('id')}",
            "subject_code": eg.get("subject_code") or "",
            "subject_name": eg.get("subject_name") or "",
            "batch_name": sgroup,
            "elective_group_id": str(eg.get("id") or ""),
            "elective_group_name": eg.get("group_name") or sgroup,
            "student_group": sgroup,
            "student_allocations": student_allocs,
            "primary_teacher_id": p_tid,
            "primary_teacher_name": teachers[p_tid].name if p_tid in teachers else (eg.get("teacher_name") or p_tid),
            "additional_teacher_1_id": "",
            "additional_teacher_2_id": "",
            "secondary_teacher_ids": [],
            "secondary_teacher_names": [],
            "room_id": room_id,
            "room_name": rooms[room_id].name if room_id in rooms else (eg.get("room_name") or room_id),
            "credits": int(eg.get("credits") or 3),
            "duration_hours": len(slot_ids),
            "combined_student_count": int(eg.get("combined_student_count") or 0),
            "combined_group_id": str(eg.get("combined_group_id") or eg.get("id") or ""),
        })

    # 3. Manual batch-wise laboratory assignments
    for la in lab_list:
        day = la.get("day") or ""
        slot_ids = [int(s) for s in (la.get("slot_ids") or []) if str(s).isdigit()]
        if not day or not slot_ids:
            continue
        div_id = la.get("division_id") or ""
        div = divisions.get(div_id)
        start_t = slots[slot_ids[0]].start_time if slot_ids[0] in slots else ""
        end_t = slots[slot_ids[-1]].end_time if slot_ids[-1] in slots else ""
        p_tid = la.get("primary_teacher_id") or ""
        sec_ids = [x for x in (la.get("secondary_teacher_ids") or []) if x]
        room_id = la.get("room_id") or ""
        records.append({
            "uid": f"LAB:{la.get('id')}",
            "source_type": "lab_assignment",
            "source_id": str(la.get("id") or ""),
            "day": day,
            "slot_ids": slot_ids,
            "start_slot": slot_ids[0],
            "start_time": start_t,
            "end_time": end_t,
            "time_range": la.get("time") or (f"{start_t} – {end_t}" if start_t and end_t else ""),
            "semester": int(div.semester if div else 0),
            "division_id": div_id,
            "division_name": la.get("division_name") or (div.name if div else div_id),
            "shared_divisions": [div_id] if div_id else [],
            "session_type": "lab",
            "subject_category": "lab",
            "is_lab": True,
            "is_elective": False,
            "course_id": la.get("course_id") or "",
            "subject_code": la.get("course_code") or "",
            "subject_name": la.get("course_name") or "",
            "batch_name": la.get("batch_name") or "",
            "elective_group_id": "",
            "elective_group_name": "",
            "student_group": "",
            "student_allocations": [],
            "primary_teacher_id": p_tid,
            "primary_teacher_name": teachers[p_tid].name if p_tid in teachers else (la.get("primary_teacher_name") or p_tid),
            "additional_teacher_1_id": sec_ids[0] if len(sec_ids) > 0 else "",
            "additional_teacher_2_id": sec_ids[1] if len(sec_ids) > 1 else "",
            "secondary_teacher_ids": sec_ids,
            "secondary_teacher_names": [teachers[tid].name if tid in teachers else tid for tid in sec_ids],
            "room_id": room_id,
            "room_name": rooms[room_id].name if room_id in rooms else (la.get("room_name") or room_id),
            "credits": 1,
            "duration_hours": len(slot_ids),
        })

    return records


def _record_faculty_roles(rec: Dict[str, Any]) -> List[Tuple[str, str]]:
    """Return list of (teacher_id, role_label) for a record."""
    roles: List[Tuple[str, str]] = []
    if rec.get("primary_teacher_id"):
        roles.append((rec["primary_teacher_id"], "Course Instructor"))
    sec = rec.get("secondary_teacher_ids") or []
    if len(sec) >= 1 and sec[0]:
        roles.append((sec[0], "Additional Faculty 1"))
    if len(sec) >= 2 and sec[1]:
        roles.append((sec[1], "Additional Faculty 2"))
    for idx in range(2, len(sec)):
        if sec[idx]:
            roles.append((sec[idx], f"Additional Faculty {idx+1}"))
    return roles


def _short_rec(rec: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "uid": rec["uid"],
        "source_type": rec["source_type"],
        "source_id": rec["source_id"],
        "semester": rec["semester"],
        "division_id": rec["division_id"],
        "division_name": rec["division_name"],
        "session_type": rec["session_type"],
        "subject_code": rec["subject_code"],
        "subject_name": rec["subject_name"],
        "batch_name": rec["batch_name"],
        "elective_group_name": rec.get("elective_group_name", ""),
        "day": rec["day"],
        "slot_ids": rec["slot_ids"],
        "time_range": rec["time_range"],
        "room_id": rec["room_id"],
        "room_name": rec["room_name"],
        "primary_teacher_id": rec["primary_teacher_id"],
        "primary_teacher_name": rec["primary_teacher_name"],
        "secondary_teacher_ids": rec["secondary_teacher_ids"],
        "secondary_teacher_names": rec["secondary_teacher_names"],
    }


def compute_faculty_workload(data, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    weekly: Dict[str, int] = defaultdict(int)
    daily: Dict[Tuple[str, str], int] = defaultdict(int)
    sessions: Dict[str, int] = defaultdict(int)

    for rec in records:
        hrs = len(rec.get("slot_ids") or []) or (2 if rec.get("is_lab") else 1)
        seen_tids = set()
        for tid, _ in _record_faculty_roles(rec):
            if tid in seen_tids:
                continue
            seen_tids.add(tid)
            weekly[tid] += hrs
            daily[(rec["day"], tid)] += hrs
            sessions[tid] += 1

    out = []
    for t in data.teachers:
        w = weekly.get(t.id, 0)
        out.append({
            "teacher_id": t.id,
            "faculty": t.name,
            "department": t.department,
            "hours": w,
            "sessions": sessions.get(t.id, 0),
            "max_weekly_hours": t.max_weekly_hours,
            "max_daily_hours": t.max_daily_hours,
            "remaining_weekly_hours": max(0, t.max_weekly_hours - w),
            "overloaded": w > t.max_weekly_hours,
        })
    out.sort(key=lambda x: (x["hours"], x["faculty"]))
    return out


def detect_global_clashes(
    data,
    records: Optional[List[Dict[str, Any]]] = None,
    availability: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Deterministic global clash detector checking ALL semesters, divisions,
    batches, rooms, all 3 laboratory faculty, and elective student groups.
    """
    if records is None:
        records = collect_global_records(data)
    if availability is None:
        availability = adv.get_availability()

    slots = _slot_map(data)
    teachers = {t.id: t for t in data.teachers}
    rooms = {r.id: r for r in data.rooms}
    divisions = {d.id: d for d in data.divisions}
    unavailable = {(x["teacher_id"], x["day"], int(x["slot_id"])) for x in availability if x["unavailable"]}

    clashes: List[Dict[str, Any]] = []
    summary = {
        "faculty_clashes": 0,
        "room_clashes": 0,
        "batch_clashes": 0,
        "division_clashes": 0,
        "elective_student_clashes": 0,
        "availability_clashes": 0,
        "workload_overloads": 0,
        "lab_structure_errors": 0,
    }

    def add_clash(ctype: str, summary_key: str, title: str, description: str, rec_a: Dict[str, Any], rec_b: Optional[Dict[str, Any]] = None, extra: Optional[Dict[str, Any]] = None):
        entity = ""
        if extra:
            entity = extra.get("teacher_name") or extra.get("room_name") or ", ".join(extra.get("overlapping_students") or []) or ""
        if not entity:
            entity = rec_a.get("division_name") or ""
        item = {
            "id": f"CLASH_{len(clashes) + 1:03d}",
            "clash_type": ctype,
            "severity": "hard",
            "title": title,
            "description": description,
            "involved_entity": entity,
            "semester": rec_a["semester"],
            "division": rec_a["division_name"],
            "division_name": rec_a["division_name"],
            "subject_code": rec_a["subject_code"],
            "subject_name": rec_a["subject_name"],
            "day": rec_a["day"],
            "start_time": rec_a.get("start_time") or "",
            "end_time": rec_a.get("end_time") or "",
            "time_range": rec_a["time_range"],
            "existing_assignment": _short_rec(rec_a),
            "new_conflicting_assignment": _short_rec(rec_b) if rec_b else None,
            "involved_records": [_short_rec(rec_a)] + ([_short_rec(rec_b)] if rec_b else []),
        }
        if extra:
            item.update(extra)
        clashes.append(item)
        summary[summary_key] = summary.get(summary_key, 0) + 1

    # 1. Per-record structural, lab faculty & availability checks
    daily_hours: Dict[Tuple[str, str], int] = defaultdict(int)
    daily_records: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    weekly_hours: Dict[str, int] = defaultdict(int)
    weekly_records: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    for rec in records:
        day = rec["day"]
        sids = rec.get("slot_ids") or []
        roles = _record_faculty_roles(rec)

        # Saturday strict 12:30 PM closing time check
        sat_err = adv.validate_saturday_cutoff(rec, slots)
        if sat_err:
            add_clash(
                "saturday_closing_time_violation",
                "lab_structure_errors",
                f"Saturday 12:30 PM closing restriction violated ({rec['subject_code']})",
                f"{rec['division_name']} · {rec['subject_name']}: {sat_err}",
                rec,
            )

        # Room active status, type suitability & capacity validation
        rm_obj = rooms.get(rec.get("room_id"))
        div_obj = divisions.get(rec.get("division_id"))
        if rm_obj:
            if not getattr(rm_obj, "active", True):
                add_clash(
                    "room_inactive",
                    "room_clashes",
                    f"Inactive Room Allocated: {rm_obj.name}",
                    f"{rm_obj.name} is inactive and cannot be allocated to {rec['division_name']} ({rec['subject_code']}).",
                    rec,
                    extra={"room_id": rm_obj.id, "room_name": rm_obj.name},
                )
            rm_is_lab = rm_obj.type.lower() == "lab"
            if rec["is_lab"] and not rm_is_lab:
                add_clash(
                    "room_type_mismatch",
                    "room_clashes",
                    f"Invalid Room Type for Lab: {rm_obj.name}",
                    f"{rec['subject_name']} is a laboratory session and must use a laboratory room instead of {rm_obj.name} ({rm_obj.type}).",
                    rec,
                    extra={"room_id": rm_obj.id, "room_name": rm_obj.name},
                )
            elif (not rec["is_lab"]) and rec["session_type"] not in ("project",) and rm_is_lab:
                add_clash(
                    "room_type_mismatch",
                    "room_clashes",
                    f"Invalid Room Type: {rm_obj.name}",
                    f"{rec['subject_name']} ({rec['session_type']}) cannot be scheduled in laboratory room {rm_obj.name}.",
                    rec,
                    extra={"room_id": rm_obj.id, "room_name": rm_obj.name},
                )
        if rm_obj and div_obj and rm_obj.capacity > 0:
            full_rec, part_divs_rec, _ = _normalize_student_tokens(
                rec["division_id"], rec.get("shared_divisions", []), rec.get("student_group", ""),
                rec.get("student_allocations", []), rec["is_elective"], rec.get("batch_name", ""),
            )
            explicit_count = int(rec.get("combined_student_count") or 0)
            if explicit_count > 0:
                req_cap = explicit_count
            elif rec["is_elective"]:
                allocs = rec.get("student_allocations") or []
                req_cap = len(allocs) if len(allocs) > 10 else max(1, math.ceil(div_obj.strength / max(1, len(div_obj.batches or ["A1", "A2", "A3"])))) * max(1, len(part_divs_rec))
            elif full_rec:
                req_cap = sum(divisions[d].strength for d in part_divs_rec if d in divisions) or div_obj.strength
            else:
                sub_cnt = max(1, len([b for b in str(rec.get("batch_name") or "").split(",") if b.strip()]))
                per_batch = math.ceil(div_obj.strength / max(1, len(div_obj.batches or ["A1", "A2", "A3"])))
                req_cap = per_batch * sub_cnt
            if rm_obj.capacity < req_cap:
                add_clash(
                    "room_capacity_exceeded",
                    "room_clashes",
                    f"Room Capacity Exceeded: {rm_obj.name}",
                    (
                        f"{rm_obj.name} capacity ({rm_obj.capacity}) is insufficient for "
                        f"{rec['division_name']} ({rec['batch_name']}: requires {req_cap} seats) for {rec['subject_code']}."
                    ),
                    rec,
                    extra={"room_id": rm_obj.id, "room_name": rm_obj.name, "required_capacity": req_cap, "room_capacity": rm_obj.capacity},
                )

        # Lab structure & 3-faculty check
        if rec["is_lab"]:
            valid_pairs = _valid_lab_pairs(day)
            dur = int(rec.get("duration_hours") or len(sids) or 2)
            st_lab, et_lab = adv.parse_entry_time_range(rec, slots)
            custom_3hr_ok = (dur == 3 and st_lab is not None and et_lab is not None and (et_lab - st_lab) >= 150)
            if not custom_3hr_ok and (len(sids) != 2 or tuple(sids) not in valid_pairs):
                add_clash(
                    "non_consecutive_lab",
                    "lab_structure_errors",
                    f"Invalid laboratory time block ({rec['subject_code']})",
                    f"{rec['division_name']} Batch {rec['batch_name']} lab must use a continuous block without crossing breaks.",
                    rec,
                )
            tids_only = [tid for tid, _ in roles]
            if len(tids_only) != len(set(tids_only)):
                add_clash(
                    "duplicate_faculty_in_session",
                    "faculty_clashes",
                    f"Duplicate faculty in laboratory ({rec['subject_code']})",
                    f"{rec['division_name']} Batch {rec['batch_name']} assigns the same faculty member more than once.",
                    rec,
                )
            elif len(set(tids_only)) < 3:
                add_clash(
                    "incomplete_lab_faculty",
                    "lab_structure_errors",
                    f"Laboratory requires 3 distinct faculty ({rec['subject_code']})",
                    f"{rec['division_name']} Batch {rec['batch_name']} currently has {len(set(tids_only))} faculty; Course Instructor, Additional Faculty 1, and Additional Faculty 2 are all required.",
                    rec,
                )

        # Availability & workload accounting
        seen_tids = set()
        for tid, role in roles:
            for sid in sids:
                if (tid, day, sid) in unavailable:
                    tname = teachers[tid].name if tid in teachers else tid
                    add_clash(
                        "faculty_unavailable",
                        "availability_clashes",
                        f"Unavailable faculty assigned ({tname})",
                        f"{tname} ({role}) is marked unavailable on {day} during Period {sid} ({slots[sid].start_time if sid in slots else ''}).",
                        rec,
                        extra={"teacher_id": tid, "teacher_name": tname, "role": role},
                    )
                    break
            if tid not in seen_tids:
                seen_tids.add(tid)
                hrs = len(sids) or (2 if rec["is_lab"] else 1)
                daily_hours[(day, tid)] += hrs
                daily_records[(day, tid)].append(rec)
                weekly_hours[tid] += hrs
                weekly_records[tid].append(rec)

    # 2. Pairwise overlap checks across ALL semesters, divisions, rooms, batches, electives
    n = len(records)
    for i in range(n):
        ra = records[i]
        slots_a = set(ra.get("slot_ids") or [])
        if not slots_a:
            continue
        roles_a = _record_faculty_roles(ra)
        full_a, divs_a, toks_a = _normalize_student_tokens(
            ra["division_id"], ra["shared_divisions"], ra.get("student_group", ""),
            ra.get("student_allocations", []), ra["is_elective"], ra["batch_name"],
        )

        for j in range(i + 1, n):
            rb = records[j]
            if ra["day"] != rb["day"]:
                continue
            slots_b = set(rb.get("slot_ids") or [])
            overlap_slots = sorted(slots_a & slots_b)
            st_a, et_a = adv.parse_entry_time_range(ra, slots)
            st_b, et_b = adv.parse_entry_time_range(rb, slots)
            time_overlap = (
                st_a is not None and et_a is not None and st_b is not None and et_b is not None
                and st_a < et_b and st_b < et_a
            )
            if not overlap_slots and not time_overlap:
                continue

            # Combined elective session guard: two projections sharing the same combined_group_id,
            # subject code, instructor, room, and time represent ONE combined session (never self-clash).
            if (
                ra.get("is_elective")
                and rb.get("is_elective")
                and ra.get("combined_group_id")
                and ra.get("combined_group_id") == rb.get("combined_group_id")
                and str(ra.get("subject_code") or "").strip().upper() == str(rb.get("subject_code") or "").strip().upper()
                and ra.get("primary_teacher_id") == rb.get("primary_teacher_id")
                and ra.get("room_id") == rb.get("room_id")
            ):
                continue

            overlap_time = (
                ", ".join(
                    f"{slots[s].start_time}–{slots[s].end_time}" if s in slots else f"Period {s}"
                    for s in overlap_slots
                )
                if overlap_slots
                else f"{ra.get('time_range') or ''} / {rb.get('time_range') or ''}"
            )

            # A. Global Faculty Clash (all semesters, theory/lab, all 3 lab faculty)
            roles_b = _record_faculty_roles(rb)
            map_b: Dict[str, str] = {}
            for tid, role in roles_b:
                map_b.setdefault(tid, role)
            checked_tids = set()
            for tid, role_a in roles_a:
                if tid in map_b and tid not in checked_tids:
                    checked_tids.add(tid)
                    role_b = map_b[tid]
                    tname = teachers[tid].name if tid in teachers else tid
                    add_clash(
                        "faculty_clash",
                        "faculty_clashes",
                        f"Global Faculty Clash: {tname}",
                        (
                            f"{tname} is double-booked on {ra['day']} ({overlap_time}): "
                            f"[{ra['division_name']} · {ra['subject_name']} ({ra['time_range']}) as {role_a}] "
                            f"conflicts with [{rb['division_name']} · {rb['subject_name']} ({rb['time_range']}) as {role_b}]."
                        ),
                        ra,
                        rb,
                        extra={
                            "teacher_id": tid,
                            "teacher_name": tname,
                            "role_a": role_a,
                            "role_b": role_b,
                            "overlapping_slots": overlap_slots,
                            "overlapping_time": overlap_time,
                        },
                    )

            # B. Global Room Clash
            if ra.get("room_id") and ra["room_id"] == rb.get("room_id"):
                add_clash(
                    "room_clash",
                    "room_clashes",
                    f"Room Clash: {ra['room_name']}",
                    (
                        f"{ra['room_name']} is booked twice on {ra['day']} ({overlap_time}): "
                        f"{ra['division_name']} ({ra['subject_code']}) vs {rb['division_name']} ({rb['subject_code']})."
                    ),
                    ra,
                    rb,
                    extra={"room_id": ra["room_id"], "room_name": ra["room_name"], "overlapping_slots": overlap_slots},
                )

            # C. Division / Batch / Elective Student-Group Clash
            full_b, divs_b, toks_b = _normalize_student_tokens(
                rb["division_id"], rb["shared_divisions"], rb.get("student_group", ""),
                rb.get("student_allocations", []), rb["is_elective"], rb["batch_name"],
            )
            common_divs = sorted(divs_a & divs_b)
            common_tokens = sorted(toks_a & toks_b)

            if ra["is_elective"] or rb["is_elective"]:
                # Case 1: One is Full Class in a division that also participates in the elective
                if (full_a or full_b) and common_divs:
                    add_clash(
                        "elective_student_clash",
                        "elective_student_clashes",
                        f"Elective vs Full-Class Student Clash ({', '.join(common_divs)})",
                        (
                            f"Students in {', '.join(common_divs)} have overlapping classes on {ra['day']} ({overlap_time}): "
                            f"{ra['subject_name']} ({ra['batch_name']}) overlaps with {rb['subject_name']} ({rb['batch_name']})."
                        ),
                        ra,
                        rb,
                        extra={"overlapping_divisions": common_divs, "overlapping_students": common_tokens or common_divs, "overlapping_slots": overlap_slots},
                    )
                # Case 2: Overlapping student allocations or same student group in same division
                elif common_tokens:
                    add_clash(
                        "elective_student_clash",
                        "elective_student_clashes",
                        f"Elective Student-Group Clash ({', '.join(common_tokens[:4])})",
                        (
                            f"Overlapping student allocation ({', '.join(common_tokens)}) on {ra['day']} ({overlap_time}) between "
                            f"{ra.get('elective_group_name') or ra['subject_name']} and {rb.get('elective_group_name') or rb['subject_name']}."
                        ),
                        ra,
                        rb,
                        extra={"overlapping_students": common_tokens, "overlapping_slots": overlap_slots},
                    )
                elif ra["division_id"] == rb["division_id"] and (
                    (ra.get("student_group") or ra["batch_name"]).upper() == (rb.get("student_group") or rb["batch_name"]).upper()
                ):
                    grp = ra.get("student_group") or ra["batch_name"]
                    add_clash(
                        "elective_student_clash",
                        "elective_student_clashes",
                        f"Elective Student-Group Clash ({ra['division_name']} · {grp})",
                        (
                            f"Student group '{grp}' in {ra['division_name']} is scheduled for both "
                            f"{ra['subject_name']} and {rb['subject_name']} on {ra['day']} ({overlap_time})."
                        ),
                        ra,
                        rb,
                        extra={"overlapping_students": [grp], "overlapping_slots": overlap_slots},
                    )
            else:
                # Non-elective vs non-elective in the same division
                if ra["division_id"] == rb["division_id"]:
                    if full_a or full_b:
                        ctype = "division_clash" if (full_a and full_b) else "division_batch_clash"
                        skey = "division_clashes" if (full_a and full_b) else "batch_clashes"
                        add_clash(
                            ctype,
                            skey,
                            f"Division/Batch Clash: {ra['division_name']}",
                            (
                                f"{ra['division_name']} has overlapping sessions on {ra['day']} ({overlap_time}): "
                                f"{ra['subject_code']} ({ra['batch_name']}) vs {rb['subject_code']} ({rb['batch_name']})."
                            ),
                            ra,
                            rb,
                            extra={"overlapping_slots": overlap_slots},
                        )
                    elif (toks_a & toks_b) or ra["batch_name"] == rb["batch_name"]:
                        add_clash(
                            "batch_clash",
                            "batch_clashes",
                            f"Batch Clash: {ra['division_name']} Batch {ra['batch_name']}",
                            (
                                f"Batch {ra['batch_name']} of {ra['division_name']} overlaps with {rb['batch_name']} on {ra['day']} ({overlap_time}): "
                                f"{ra['subject_code']} and {rb['subject_code']}."
                            ),
                            ra,
                            rb,
                            extra={"overlapping_slots": overlap_slots},
                        )

    # 3. Daily & Weekly faculty workload limits
    for (day, tid), hrs in daily_hours.items():
        if tid in teachers and hrs > teachers[tid].max_daily_hours:
            recs = daily_records[(day, tid)]
            add_clash(
                "faculty_daily_overload",
                "workload_overloads",
                f"Daily Workload Exceeded: {teachers[tid].name}",
                f"{teachers[tid].name} is assigned {hrs} hrs on {day}, exceeding daily limit of {teachers[tid].max_daily_hours} hrs.",
                recs[0],
                recs[-1] if len(recs) > 1 else None,
                extra={"teacher_id": tid, "teacher_name": teachers[tid].name, "hours": hrs, "limit": teachers[tid].max_daily_hours},
            )

    for tid, hrs in weekly_hours.items():
        if tid in teachers and hrs > teachers[tid].max_weekly_hours:
            recs = weekly_records[tid]
            add_clash(
                "faculty_weekly_overload",
                "workload_overloads",
                f"Weekly Workload Exceeded: {teachers[tid].name}",
                f"{teachers[tid].name} has {hrs} hrs across Monday–Saturday, exceeding weekly limit of {teachers[tid].max_weekly_hours} hrs.",
                recs[0],
                recs[-1] if len(recs) > 1 else None,
                extra={"teacher_id": tid, "teacher_name": teachers[tid].name, "hours": hrs, "limit": teachers[tid].max_weekly_hours},
            )

    # 4. Soft warnings & scheduling recommendations (informational only — NEVER block generation)
    soft_warnings: List[Dict[str, Any]] = []
    recommendations: List[str] = []
    for (day, tid), recs in daily_records.items():
        if len(recs) >= 3:
            slot_nums = sorted({s for r in recs for s in (r.get("slot_ids") or [])})
            streak = 1
            max_streak = 1
            for idx_s in range(1, len(slot_nums)):
                if slot_nums[idx_s] == slot_nums[idx_s - 1] + 1:
                    streak += 1
                    max_streak = max(max_streak, streak)
                else:
                    streak = 1
            if max_streak >= 3 and tid in teachers:
                soft_warnings.append({
                    "type": "consecutive_teaching_hours",
                    "severity": "soft_warning",
                    "title": f"Consecutive Hours Stretch: {teachers[tid].name} ({day})",
                    "description": f"{teachers[tid].name} has {max_streak} consecutive hours on {day}.",
                })
                recommendations.append(f"Consider spreading {teachers[tid].name}'s {day} classes evenly.")
    for r in records:
        rm_obj = rooms.get(r.get("room_id") or "")
        comb = int(r.get("combined_student_count") or 0)
        if rm_obj and comb > 0 and rm_obj.capacity > 0 and (comb / rm_obj.capacity) >= 0.9 and rm_obj.capacity >= comb:
            soft_warnings.append({
                "type": "room_near_capacity",
                "severity": "soft_warning",
                "title": f"Room Utilization High: {rm_obj.name}",
                "description": f"{rm_obj.name} is at {comb}/{rm_obj.capacity} seats for {r.get('subject_code')}.",
            })

    return {
        "valid": len(clashes) == 0,
        "total_records": len(records),
        "hard_clash_count": len(clashes),
        "soft_warning_count": len(soft_warnings),
        "summary": summary,
        "clashes": clashes,
        "soft_warnings": soft_warnings,
        "recommendations": recommendations,
        "faculty_workload": compute_faculty_workload(data, records),
        "records": records,
    }


def _apply_patch_to_record(data, rec: Dict[str, Any], patch: Dict[str, Any]) -> Dict[str, Any]:
    """Return a modified copy of `rec` with `patch` applied (used for counterfactual verification)."""
    slots = _slot_map(data)
    teachers = {t.id: t for t in data.teachers}
    rooms = {r.id: r for r in data.rooms}

    updated = copy.deepcopy(rec)
    for k, v in patch.items():
        updated[k] = v

    if "day" in patch or "start_slot" in patch or "slot_ids" in patch:
        day = updated["day"]
        if "slot_ids" in patch and patch["slot_ids"]:
            sids = [int(s) for s in patch["slot_ids"]]
        else:
            s0 = int(updated.get("start_slot") or 1)
            sids = [s0, s0 + 1] if updated["is_lab"] else [s0]
        updated["slot_ids"] = sids
        updated["start_slot"] = sids[0]
        if sids[0] in slots and sids[-1] in slots:
            updated["start_time"] = slots[sids[0]].start_time
            updated["end_time"] = slots[sids[-1]].end_time
            updated["time_range"] = f"{updated['start_time']} – {updated['end_time']}"

    if "primary_teacher_id" in patch:
        ptid = updated["primary_teacher_id"]
        updated["primary_teacher_name"] = teachers[ptid].name if ptid in teachers else ptid

    if "additional_teacher_1_id" in patch or "additional_teacher_2_id" in patch or "secondary_teacher_ids" in patch:
        if "secondary_teacher_ids" in patch:
            sec = list(patch["secondary_teacher_ids"] or [])
        else:
            sec = [
                updated.get("additional_teacher_1_id") or "",
                updated.get("additional_teacher_2_id") or "",
            ]
        sec = [x for x in sec if x]
        updated["secondary_teacher_ids"] = sec
        updated["additional_teacher_1_id"] = sec[0] if len(sec) > 0 else ""
        updated["additional_teacher_2_id"] = sec[1] if len(sec) > 1 else ""
        updated["secondary_teacher_names"] = [teachers[tid].name if tid in teachers else tid for tid in sec]

    if "room_id" in patch:
        rid = updated["room_id"]
        updated["room_name"] = rooms[rid].name if rid in rooms else rid

    return updated


def _build_occupancy(data, records: List[Dict[str, Any]], availability: List[Dict[str, Any]]):
    unavailable = {(x["teacher_id"], x["day"], int(x["slot_id"])) for x in availability if x["unavailable"]}
    teacher_busy: Dict[Tuple[str, int], Set[str]] = defaultdict(set)
    room_busy: Dict[Tuple[str, int], Set[str]] = defaultdict(set)
    weekly_hours: Dict[str, int] = defaultdict(int)
    daily_hours: Dict[Tuple[str, str], int] = defaultdict(int)

    for r in records:
        hrs = len(r.get("slot_ids") or []) or (2 if r.get("is_lab") else 1)
        seen = set()
        for tid, _ in _record_faculty_roles(r):
            for sid in (r.get("slot_ids") or []):
                teacher_busy[(r["day"], sid)].add(tid)
            if tid not in seen:
                seen.add(tid)
                weekly_hours[tid] += hrs
                daily_hours[(r["day"], tid)] += hrs
        if r.get("room_id"):
            for sid in (r.get("slot_ids") or []):
                room_busy[(r["day"], sid)].add(r["room_id"])

    return unavailable, teacher_busy, room_busy, weekly_hours, daily_hours


def _faculty_eligibility_for_course(teacher, course=None, subject_code: str = "", subject_name: str = "") -> Tuple[bool, int]:
    """Return (is_eligible, tier) where smaller tier = stronger subject/department fit."""
    if course is not None:
        explicit = [str(x).strip() for x in (getattr(course, "eligible_teacher_ids", None) or []) if str(x).strip()]
        if explicit:
            if teacher.id not in explicit:
                return False, 99
            return True, 0
        subject_code = subject_code or (getattr(course, "code", "") or "")
        subject_name = subject_name or (getattr(course, "name", "") or "")

    t_subj = [str(s).strip().upper() for s in (getattr(teacher, "eligible_subjects", None) or []) if str(s).strip()]
    code_up = str(subject_code or "").strip().upper()
    name_up = str(subject_name or "").strip().upper()
    dept_up = str(getattr(teacher, "department", "") or "").strip().upper()

    if t_subj and (code_up in t_subj or (course is not None and str(course.id).upper() in t_subj)):
        return True, 0

    if "CHEM" in code_up or "CHEMISTRY" in name_up:
        if "CHEM" in dept_up:
            return True, 0
        # Chemistry Lab MUST only permit qualified Chemistry faculty (no unrelated CSE reuse)
        return False, 99
    if "MAT" in code_up or "MATHEMATICS" in name_up:
        if "MATH" in dept_up:
            return True, 0
        if "CSE" in dept_up:
            return True, 1
        return False, 99
    if "PHY" in code_up or "PHYSICS" in name_up:
        if "PHY" in dept_up:
            return True, 0
        if "CSE" in dept_up:
            return True, 1
        return False, 99
    if "CSE" in dept_up or "COMPUTER" in dept_up:
        return True, 0
    return True, 2


def _check_teacher_interval_conflicts(
    data,
    teacher_id: str,
    day: str,
    slot_ids: List[int],
    records: List[Dict[str, Any]],
    unavailable: Set[Tuple[str, str, int]],
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
) -> Optional[str]:
    """Return exact conflict reason if teacher is busy/unavailable across ANY part of the interval."""
    slots = _slot_map(data)
    req_st = adv.parse_time_to_minutes(start_time) if start_time else (
        adv.parse_time_to_minutes(slots[min(slot_ids)].start_time) if slot_ids and min(slot_ids) in slots else None
    )
    req_et = adv.parse_time_to_minutes(end_time) if end_time else (
        adv.parse_time_to_minutes(slots[max(slot_ids)].end_time) if slot_ids and max(slot_ids) in slots else None
    )
    req_slot_set = set(slot_ids or [])

    for sid in req_slot_set:
        if (teacher_id, day, sid) in unavailable:
            t_lbl = f"{slots[sid].start_time}–{slots[sid].end_time}" if sid in slots else f"Period {sid}"
            return f"Marked unavailable on {day} ({t_lbl})"

    # Also check unavailable marks against any slots overlapped by custom start_time/end_time
    if req_st is not None and req_et is not None:
        for sid, sl in slots.items():
            sl_st = adv.parse_time_to_minutes(sl.start_time)
            sl_et = adv.parse_time_to_minutes(sl.end_time)
            if sl_st is not None and sl_et is not None and req_st < sl_et and sl_st < req_et:
                if (teacher_id, day, sid) in unavailable:
                    return f"Marked unavailable on {day} ({sl.start_time}–{sl.end_time})"

    for r in records:
        if r.get("day") != day:
            continue
        r_tids = {tid for tid, _ in _record_faculty_roles(r)}
        if teacher_id not in r_tids:
            continue
        r_slots = set(r.get("slot_ids") or [])
        slot_hit = bool(req_slot_set & r_slots)
        r_st, r_et = adv.parse_entry_time_range(r, slots)
        min_hit = (
            req_st is not None and req_et is not None
            and r_st is not None and r_et is not None
            and req_st < r_et and r_st < req_et
        )
        if slot_hit or min_hit:
            return (
                f"Clashes on {day} ({r.get('time_range') or ''}) with "
                f"{r.get('division_name') or r.get('division_id')} · {r.get('subject_code')} ({r.get('subject_name')})"
            )
    return None


def suggest_available_faculty_for_slot(
    data,
    day: str,
    slot_ids: List[int],
    exclude_ids: Optional[List[str]] = None,
    prefer_cse: bool = True,
    records: Optional[List[Dict[str, Any]]] = None,
    ignore_uid: Optional[str] = None,
    course_id: Optional[str] = None,
    subject_code: str = "",
    subject_name: str = "",
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Availability-first, eligibility-checked, workload-ranked faculty suggestions
    checking ALL saved weekly assignments across every semester, division, lab,
    and elective group across the ENTIRE slot/minute duration.
    """
    if records is None:
        records = collect_global_records(data)
    filtered = [r for r in records if not ignore_uid or r["uid"] != ignore_uid]
    availability = adv.get_availability()
    unavailable, _, _, weekly_hours, daily_hours = _build_occupancy(data, filtered, availability)
    course = next((c for c in data.courses if c.id == course_id), None) if course_id else None

    excl = set(filter(None, exclude_ids or []))
    slots = _slot_map(data)
    req_st = adv.parse_time_to_minutes(start_time) if start_time else (
        adv.parse_time_to_minutes(slots[min(slot_ids)].start_time) if slot_ids and min(slot_ids) in slots else None
    )
    req_et = adv.parse_time_to_minutes(end_time) if end_time else (
        adv.parse_time_to_minutes(slots[max(slot_ids)].end_time) if slot_ids and max(slot_ids) in slots else None
    )
    needed_hrs = max(len(slot_ids), int(round(((req_et - req_st) / 60.0))) if (req_st is not None and req_et is not None and req_et > req_st) else 0)
    needed_hrs = max(1, needed_hrs)

    candidates = []
    for t in data.teachers:
        if t.id in excl:
            continue
        # 1. Subject/discipline eligibility check
        is_elig, elig_tier = _faculty_eligibility_for_course(t, course, subject_code, subject_name)
        if not is_elig:
            continue
        # 2. Complete-duration availability check (every hour & minute overlap)
        conflict = _check_teacher_interval_conflicts(
            data, t.id, day, slot_ids, filtered, unavailable, start_time=start_time, end_time=end_time
        )
        if conflict:
            continue
        w_hrs = weekly_hours.get(t.id, 0)
        d_hrs = daily_hours.get((day, t.id), 0)
        if w_hrs + needed_hrs > t.max_weekly_hours:
            continue
        if d_hrs + needed_hrs > t.max_daily_hours:
            continue
        candidates.append({
            "teacher_id": t.id,
            "faculty": t.name,
            "department": t.department,
            "eligibility_tier": elig_tier,
            "current_hours": w_hrs,
            "daily_hours": d_hrs,
            "max_weekly_hours": t.max_weekly_hours,
            "max_daily_hours": t.max_daily_hours,
            "available": True,
        })

    candidates.sort(
        key=lambda x: (
            x["eligibility_tier"],
            0 if (not prefer_cse or x["department"] == "CSE") else 1,
            x["current_hours"],
            x["daily_hours"],
            x["faculty"],
        )
    )
    return candidates


def recommend_lab_additional_faculty(
    data,
    day: str,
    slot_ids: List[int],
    course_id: Optional[str] = None,
    subject_code: str = "",
    subject_name: str = "",
    primary_teacher_id: Optional[str] = None,
    records: Optional[List[Dict[str, Any]]] = None,
    ignore_uid: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
) -> Dict[str, Any]:
    """
    AI recommendation engine for selecting TWO supporting additional lab faculties
    grounded in actual SDMCET timetable/history records without fabricating data.
    Returns Priority 1 & Priority 2 highlighted recommendations + factual reasons +
    other eligible candidates + disabled/unavailable faculty with exact clash reasons.
    """
    if records is None:
        records = collect_global_records(data)
    filtered = [r for r in records if not ignore_uid or r["uid"] != ignore_uid]
    availability = adv.get_availability()
    unavailable, _, _, weekly_hours, daily_hours = _build_occupancy(data, filtered, availability)
    course = next((c for c in data.courses if c.id == course_id), None) if course_id else None

    eff_code = str(subject_code or (course.code if course else "") or "").strip()
    eff_name = str(subject_name or (course.name if course else "") or "").strip()
    eff_code_up = eff_code.upper()
    slots = _slot_map(data)

    req_st = adv.parse_time_to_minutes(start_time) if start_time else (
        adv.parse_time_to_minutes(slots[min(slot_ids)].start_time) if slot_ids and min(slot_ids) in slots else None
    )
    req_et = adv.parse_time_to_minutes(end_time) if end_time else (
        adv.parse_time_to_minutes(slots[max(slot_ids)].end_time) if slot_ids and max(slot_ids) in slots else None
    )
    needed_hrs = max(len(slot_ids), int(round(((req_et - req_st) / 60.0))) if (req_st is not None and req_et is not None and req_et > req_st) else 0)
    needed_hrs = max(1, needed_hrs)

    # Analyze real project history (saved lab assignments, saved weekly rows, course catalog, saved versions)
    same_lab_exp: Dict[str, int] = defaultdict(int)
    add_lab_exp: Dict[str, int] = defaultdict(int)
    theory_expertise: Dict[str, int] = defaultdict(int)

    saved_labs_hist = adv.list_lab_assignments()
    saved_days_hist = adv.list_day_assignments()
    versions_hist = adv.list_versions()

    for r in filtered:
        r_code_up = str(r.get("subject_code") or "").strip().upper()
        p_id = r.get("primary_teacher_id") or ""
        sec_ids = list(r.get("secondary_teacher_ids") or [])
        if r.get("is_lab"):
            for tid in set([p_id] + sec_ids):
                if tid and r_code_up == eff_code_up and eff_code_up:
                    same_lab_exp[tid] += 1
            for tid in set(sec_ids):
                if tid:
                    add_lab_exp[tid] += 1
        elif eff_code_up and r_code_up == eff_code_up and p_id:
            theory_expertise[p_id] += 1

    # Include latest saved version if extra lab history exists there
    version_entries_used = 0
    for v in versions_hist[:3]:
        full_v = adv.get_version(v["id"])
        sched = (full_v or {}).get("payload", {}).get("schedule", [])
        if sched:
            version_entries_used += len(sched)
            seen_v = set()
            for row in sched:
                if not row.get("is_lab"):
                    continue
                vkey = (row.get("day"), row.get("course_code"), row.get("batch_name"))
                if vkey in seen_v:
                    continue
                seen_v.add(vkey)
                rc = str(row.get("course_code") or "").strip().upper()
                for tid in set(row.get("secondary_teacher_ids") or []):
                    if tid:
                        add_lab_exp[tid] += 1
                        if eff_code_up and rc == eff_code_up:
                            same_lab_exp[tid] += 1

    # Also check course catalog mappings in current academic year dataset
    for c in data.courses:
        c_code_up = str(c.code or "").strip().upper()
        if c.type == "lab":
            if eff_code_up and c_code_up == eff_code_up:
                if c.primary_teacher_id:
                    same_lab_exp[c.primary_teacher_id] += 1
                for tid in (c.secondary_teacher_ids or []):
                    same_lab_exp[tid] += 1
                    add_lab_exp[tid] += 1
            for tid in (c.secondary_teacher_ids or []):
                add_lab_exp[tid] += 1
        elif eff_code_up and c_code_up == eff_code_up and c.primary_teacher_id:
            theory_expertise[c.primary_teacher_id] += 1

    eligible_available: List[Dict[str, Any]] = []
    unavailable_or_ineligible: List[Dict[str, Any]] = []

    for t in data.teachers:
        w_hrs = weekly_hours.get(t.id, 0)
        d_hrs = daily_hours.get((day, t.id), 0)
        base_entry = {
            "teacher_id": t.id,
            "faculty": t.name,
            "department": t.department,
            "designation": t.designation or "Faculty",
            "current_hours": w_hrs,
            "daily_hours": d_hrs,
            "max_weekly_hours": t.max_weekly_hours,
            "max_daily_hours": t.max_daily_hours,
            "same_lab_experience": same_lab_exp.get(t.id, 0),
            "additional_lab_experience": add_lab_exp.get(t.id, 0),
            "subject_expertise_count": theory_expertise.get(t.id, 0),
            "priority_label": None,
            "priority_rank": None,
            "reasons": [],
            "available": False,
            "eligible": False,
            "unavailable_reason": "",
        }

        if primary_teacher_id and t.id == primary_teacher_id:
            base_entry["unavailable_reason"] = "Already selected as Main Course Instructor for this lab"
            unavailable_or_ineligible.append(base_entry)
            continue

        is_elig, elig_tier = _faculty_eligibility_for_course(t, course, eff_code, eff_name)
        if not is_elig:
            is_chem = "CHEM" in eff_code_up or "CHEMISTRY" in eff_name.upper()
            base_entry["unavailable_reason"] = (
                "Not eligible: Chemistry Lab candidates are restricted to Chemistry department faculty"
                if is_chem
                else f"Not eligible for {eff_code or eff_name}"
            )
            unavailable_or_ineligible.append(base_entry)
            continue

        base_entry["eligible"] = True
        conflict = _check_teacher_interval_conflicts(
            data, t.id, day, slot_ids, filtered, unavailable, start_time=start_time, end_time=end_time
        )
        if conflict:
            base_entry["unavailable_reason"] = conflict
            unavailable_or_ineligible.append(base_entry)
            continue
        if w_hrs + needed_hrs > t.max_weekly_hours:
            base_entry["unavailable_reason"] = f"Weekly workload limit exceeded ({w_hrs}/{t.max_weekly_hours} hrs)"
            unavailable_or_ineligible.append(base_entry)
            continue
        if d_hrs + needed_hrs > t.max_daily_hours:
            base_entry["unavailable_reason"] = f"Daily workload limit exceeded ({d_hrs}/{t.max_daily_hours} hrs on {day})"
            unavailable_or_ineligible.append(base_entry)
            continue

        reasons: List[str] = []
        if base_entry["same_lab_experience"] > 0:
            reasons.append(f"Previous experience with this lab ({base_entry['same_lab_experience']} record(s))")
        if base_entry["additional_lab_experience"] > 0:
            reasons.append(f"Previous additional-lab faculty experience ({base_entry['additional_lab_experience']} record(s))")
        if base_entry["subject_expertise_count"] > 0:
            reasons.append("Relevant subject theory expertise")
        else:
            reasons.append(f"Eligible {t.department} subject expertise")
        reasons.append("Available for complete lab duration · No regular timetable clash")
        reasons.append(f"Suitable workload ({w_hrs}/{t.max_weekly_hours} hrs)")

        base_entry["available"] = True
        base_entry["eligibility_tier"] = elig_tier
        base_entry["reasons"] = reasons
        eligible_available.append(base_entry)

    eligible_available.sort(
        key=lambda x: (
            x["eligibility_tier"],
            -x["same_lab_experience"],
            -x["additional_lab_experience"],
            -x["subject_expertise_count"],
            x["current_hours"],
            x["daily_hours"],
            x["faculty"],
        )
    )

    rec1 = None
    rec2 = None
    if len(eligible_available) >= 1:
        rec1 = eligible_available[0]
        rec1["priority_rank"] = 1
        rec1["priority_label"] = "AI RECOMMENDED – PRIORITY 1"
    if len(eligible_available) >= 2:
        rec2 = eligible_available[1]
        rec2["priority_rank"] = 2
        rec2["priority_label"] = "AI RECOMMENDED – PRIORITY 2"

    missing_history_notes = []
    if not saved_labs_hist and not versions_hist:
        missing_history_notes.append(
            "No prior academic-year multi-semester lab archive found in DB; recommendations use current AY 2026–27 timetable, saved day-wise assignments, and course-instructor expertise mappings."
        )

    return {
        "valid": len(eligible_available) >= 2,
        "message": (
            "Two eligible, clash-free additional laboratory faculty members recommended."
            if len(eligible_available) >= 2
            else "Unable to assign laboratory: Fewer than two eligible additional faculty members are available for the complete selected time slot."
        ),
        "recommended_priority_1": rec1,
        "recommended_priority_2": rec2,
        "recommendations": [r for r in (rec1, rec2) if r is not None],
        "other_eligible": eligible_available[2:],
        "all_eligible_available": eligible_available,
        "unavailable_or_ineligible": unavailable_or_ineligible,
        "history_status": {
            "saved_lab_records": len(saved_labs_hist),
            "saved_day_records": len(saved_days_hist),
            "saved_timetable_versions": len(versions_hist),
            "missing_historical_data": missing_history_notes,
        },
    }


def suggest_lab_faculty_team(
    data,
    day: str,
    slot_ids: List[int],
    course_id: Optional[str] = None,
    subject_code: str = "",
    subject_name: str = "",
    preferred_primary_id: Optional[str] = None,
    preferred_add1_id: Optional[str] = None,
    preferred_add2_id: Optional[str] = None,
    records: Optional[List[Dict[str, Any]]] = None,
    ignore_uid: Optional[str] = None,
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Select or validate a 3-faculty team for a complete laboratory block using
    strict availability-first -> eligibility -> workload priority.
    If fewer than 3 distinct eligible & available faculty exist for the slot,
    rejects assignment and suggests alternative valid slots/combinations.
    """
    if records is None:
        records = collect_global_records(data)
    avail = suggest_available_faculty_for_slot(
        data,
        day,
        slot_ids,
        prefer_cse=True,
        records=records,
        ignore_uid=ignore_uid,
        course_id=course_id,
        subject_code=subject_code,
        subject_name=subject_name,
        start_time=start_time,
        end_time=end_time,
    )
    avail_by_id = {c["teacher_id"]: c for c in avail}

    chosen: List[Dict[str, Any]] = []
    chosen_ids: Set[str] = set()
    for pid in (preferred_primary_id, preferred_add1_id, preferred_add2_id):
        if pid and pid in avail_by_id and pid not in chosen_ids:
            chosen.append(avail_by_id[pid])
            chosen_ids.add(pid)
    for cand in avail:
        if len(chosen) >= 3:
            break
        if cand["teacher_id"] not in chosen_ids:
            chosen.append(cand)
            chosen_ids.add(cand["teacher_id"])

    if len(chosen) >= 3:
        return {
            "valid": True,
            "message": "Three eligible faculty members are available for the complete laboratory interval.",
            "faculty_team": chosen[:3],
            "all_candidates": avail,
            "alternative_slots": [],
        }

    # Not enough available faculty in this slot — search other Mon-Sat 2-hr lab blocks
    slots = _slot_map(data)
    alternatives = []
    for d in data.config.days:
        for s1, s2 in _valid_lab_pairs(d):
            if d == day and [s1, s2] == list(slot_ids):
                continue
            cand_list = suggest_available_faculty_for_slot(
                data,
                d,
                [s1, s2],
                prefer_cse=True,
                records=records,
                ignore_uid=ignore_uid,
                course_id=course_id,
                subject_code=subject_code,
                subject_name=subject_name,
            )
            if len(cand_list) >= 3:
                st = slots[s1].start_time if s1 in slots else ""
                et = slots[s2].end_time if s2 in slots else ""
                alternatives.append({
                    "day": d,
                    "start_slot": s1,
                    "slot_ids": [s1, s2],
                    "time_range": f"{st} – {et}",
                    "recommended_team": cand_list[:3],
                })
                if len(alternatives) >= 4:
                    break
        if len(alternatives) >= 4:
            break

    return {
        "valid": False,
        "message": "Unable to assign laboratory: No three eligible faculty members are available for the complete selected time slot.",
        "faculty_team": chosen,
        "all_candidates": avail,
        "alternative_slots": alternatives,
    }


def analyze_and_propose_resolutions(
    data,
    records: Optional[List[Dict[str, Any]]] = None,
    availability: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Agentic AI Clash Detection and Resolution Pipeline:
    1. Reads all saved assignments from DB across all semesters/divisions/electives/labs.
    2. Detects all global hard clashes.
    3. For each clash, searches candidate corrections (faculty replacement ranked
       by lowest workload, time-slot rescheduling, room reassignment).
    4. Runs counterfactual full-schedule re-validation on every candidate proposal
       before recommending it.
    5. Never auto-overwrites saved assignments; returns proposals for admin approval.
    """
    if records is None:
        records = collect_global_records(data)
    if availability is None:
        availability = adv.get_availability()

    base_report = detect_global_clashes(data, records, availability)
    base_count = base_report["hard_clash_count"]
    slots = _slot_map(data)
    teachers = {t.id: t for t in data.teachers}
    rooms = {r.id: r for r in data.rooms}
    unavailable, teacher_busy, room_busy, weekly_hours, daily_hours = _build_occupancy(data, records, availability)

    reasoning_log: List[str] = [
        f"Collected {len(records)} saved assignments across all semesters, divisions, batches, and elective groups.",
        f"Global deterministic audit found {base_count} hard clash(es).",
    ]

    if base_count == 0:
        reasoning_log.append("All faculty, room, batch, elective student-group, and workload constraints are satisfied.")
        return {
            "status": "CLEAN",
            "valid": True,
            "hard_clash_count": 0,
            "summary": base_report["summary"],
            "clashes": [],
            "agent_reasoning_log": reasoning_log,
            "faculty_workload": base_report["faculty_workload"],
        }

    rec_by_uid = {r["uid"]: r for r in records}

    def test_proposal(target_uid: str, patch: Dict[str, Any]) -> Tuple[int, bool]:
        sim = [
            _apply_patch_to_record(data, r, patch) if r["uid"] == target_uid else r
            for r in records
        ]
        res = detect_global_clashes(data, sim, availability)
        after_count = res["hard_clash_count"]
        return after_count, after_count < base_count

    enriched_clashes = []
    for clash in base_report["clashes"]:
        proposals: List[Dict[str, Any]] = []
        seen_keys = set()
        ctype = clash["clash_type"]
        involved = clash["involved_records"]

        def add_proposal(target_rec: Dict[str, Any], action: str, title: str, reason: str, patch: Dict[str, Any], priority: int):
            pkey = (target_rec["uid"], action, repr(sorted(patch.items())))
            if pkey in seen_keys:
                return
            seen_keys.add(pkey)
            after_count, strictly_better = test_proposal(target_rec["uid"], patch)
            if not strictly_better:
                return
            proposals.append({
                "proposal_id": f"PROP_{uuid.uuid4().hex[:8].upper()}",
                "target_uid": target_rec["uid"],
                "target_source_type": target_rec["source_type"],
                "target_source_id": target_rec["source_id"],
                "target_label": f"{target_rec['division_name']} · {target_rec['subject_name']} ({target_rec['batch_name']})",
                "action": action,
                "title": title,
                "reason": reason,
                "patch": patch,
                "clashes_before": base_count,
                "clashes_after": after_count,
                "clashes_resolved": base_count - after_count,
                "verified_clean": after_count == 0,
                "_priority": priority,
            })

        # Candidate search strategies per clash type
        for idx, short in enumerate(involved):
            rec = rec_by_uid.get(short["uid"])
            if not rec:
                continue

            # Strategy 1: Replace conflicting faculty (prioritize keeping Course Instructor for labs!)
            if ctype in ("faculty_clash", "faculty_unavailable", "duplicate_faculty_in_session", "incomplete_lab_faculty", "faculty_daily_overload", "faculty_weekly_overload"):
                conflict_tid = clash.get("teacher_id")
                roles = _record_faculty_roles(rec)

                # Determine which role slots can be replaced
                candidate_fields: List[Tuple[str, str, int]] = []
                if rec["is_lab"]:
                    # Check if additional faculty is the conflicting one (keep Course Instructor!)
                    a1 = rec.get("additional_teacher_1_id") or (rec["secondary_teacher_ids"][0] if len(rec["secondary_teacher_ids"]) > 0 else "")
                    a2 = rec.get("additional_teacher_2_id") or (rec["secondary_teacher_ids"][1] if len(rec["secondary_teacher_ids"]) > 1 else "")
                    if ctype == "incomplete_lab_faculty":
                        if not a1:
                            candidate_fields.append(("additional_teacher_1_id", "Additional Faculty 1", 1))
                        if not a2:
                            candidate_fields.append(("additional_teacher_2_id", "Additional Faculty 2", 1))
                    else:
                        if conflict_tid == a1 or ctype == "duplicate_faculty_in_session":
                            candidate_fields.append(("additional_teacher_1_id", "Additional Faculty 1", 1))
                        if conflict_tid == a2 or ctype == "duplicate_faculty_in_session":
                            candidate_fields.append(("additional_teacher_2_id", "Additional Faculty 2", 1))
                        if conflict_tid == rec.get("primary_teacher_id") and not candidate_fields:
                            candidate_fields.append(("primary_teacher_id", "Course Instructor", 3))
                        # Also allow replacing either additional faculty if primary is locked
                        if not candidate_fields and conflict_tid:
                            candidate_fields.append(("additional_teacher_1_id", "Additional Faculty 1", 2))
                else:
                    candidate_fields.append(("primary_teacher_id", "Course Instructor", 2))

                for field_name, role_label, prio in candidate_fields:
                    existing_others = [tid for tid, _ in roles if tid != conflict_tid]
                    if field_name == "additional_teacher_1_id":
                        existing_others = [rec.get("primary_teacher_id", ""), rec.get("additional_teacher_2_id", "")]
                    elif field_name == "additional_teacher_2_id":
                        existing_others = [rec.get("primary_teacher_id", ""), rec.get("additional_teacher_1_id", "")]
                    elif field_name == "primary_teacher_id":
                        existing_others = list(rec.get("secondary_teacher_ids") or [])

                    avail_fac = suggest_available_faculty_for_slot(
                        data,
                        rec["day"],
                        rec["slot_ids"],
                        exclude_ids=existing_others,
                        prefer_cse=rec["is_lab"],
                        records=records,
                        ignore_uid=rec["uid"],
                    )
                    for cand in avail_fac[:3]:
                        add_proposal(
                            rec,
                            "replace_faculty",
                            f"Assign {cand['faculty']} as {role_label} for {rec['division_name']} · {rec['subject_code']}",
                            (
                                f"{cand['faculty']} is free on {rec['day']} ({rec['time_range']}) "
                                f"and has lower workload ({cand['current_hours']}/{cand['max_weekly_hours']} weekly hrs)."
                            ),
                            {field_name: cand["teacher_id"]},
                            prio,
                        )

            # Strategy 2: Change Room (for room clashes or room capacity limits)
            if ctype in ("room_clash", "room_capacity_exceeded"):
                req_type = "lab" if rec["is_lab"] else "theory"
                req_cap = clash.get("required_capacity") or 0
                free_rooms = [
                    r for r in data.rooms
                    if ((r.type.lower() == "lab") if req_type == "lab" else (r.type.lower() != "lab"))
                    and r.id != rec["room_id"]
                    and r.capacity >= req_cap
                    and all(r.id not in room_busy[(rec["day"], sid)] for sid in rec["slot_ids"])
                ]
                free_rooms.sort(key=lambda r: r.capacity)
                for rm in free_rooms[:3]:
                    add_proposal(
                        rec,
                        "change_room",
                        f"Move {rec['division_name']} · {rec['subject_code']} to {rm.name}",
                        f"{rm.name} ({rm.type}, capacity {rm.capacity}) is unoccupied on {rec['day']} ({rec['time_range']}).",
                        {"room_id": rm.id},
                        1,
                    )

            # Strategy 3: Reschedule Time Slot (works for faculty, room, batch, elective student, and structure clashes)
            if ctype in (
                "faculty_clash", "faculty_unavailable", "room_clash",
                "division_clash", "division_batch_clash", "batch_clash",
                "elective_student_clash", "non_consecutive_lab", "saturday_afternoon_violation", "saturday_closing_time_violation",
            ):
                # Prefer searching same day first, then other weekdays
                candidate_days = [rec["day"]] + [d for d in data.config.days if d != rec["day"]]
                found_slots = 0
                for cand_day in candidate_days:
                    if found_slots >= 4:
                        break
                    if rec["is_lab"]:
                        slot_groups = [list(p) for p in _valid_lab_pairs(cand_day)]
                    else:
                        slot_groups = [
                            [s.id] for s in data.config.slots
                            if not s.is_break and (
                                cand_day != "Saturday"
                                or (
                                    s.is_saturday_valid
                                    and s.id < 6
                                    and (adv.parse_time_to_minutes(s.end_time) or 0) <= adv.SATURDAY_CLOSING_MINUTES
                                )
                            )
                        ]
                    for cand_sids in slot_groups:
                        if cand_day == rec["day"] and cand_sids == rec["slot_ids"]:
                            continue
                        # Quick pre-filter: all assigned faculty free & available
                        rec_tids = [tid for tid, _ in _record_faculty_roles(rec)]
                        if any(tid in teacher_busy[(cand_day, sid)] or (tid, cand_day, sid) in unavailable for tid in rec_tids for sid in cand_sids):
                            continue
                        # Check room (current room first, else another free room of same type)
                        chosen_room_id = rec["room_id"]
                        if any(chosen_room_id in room_busy[(cand_day, sid)] for sid in cand_sids):
                            req_lab = rec["is_lab"]
                            alt_room = next(
                                (
                                    r for r in data.rooms
                                    if ((r.type.lower() == "lab") if req_lab else (r.type.lower() != "lab"))
                                    and all(r.id not in room_busy[(cand_day, sid)] for sid in cand_sids)
                                ),
                                None,
                            )
                            if not alt_room:
                                continue
                            chosen_room_id = alt_room.id

                        patch: Dict[str, Any] = {
                            "day": cand_day,
                            "start_slot": cand_sids[0],
                            "slot_ids": cand_sids,
                        }
                        if chosen_room_id != rec["room_id"]:
                            patch["room_id"] = chosen_room_id
                        s_t = slots[cand_sids[0]].start_time if cand_sids[0] in slots else ""
                        e_t = slots[cand_sids[-1]].end_time if cand_sids[-1] in slots else ""
                        rm_name = rooms[chosen_room_id].name if chosen_room_id in rooms else chosen_room_id
                        add_proposal(
                            rec,
                            "reschedule_slot",
                            f"Reschedule {rec['division_name']} · {rec['subject_code']} to {cand_day} {s_t}–{e_t}"
                            + (f" in {rm_name}" if chosen_room_id != rec["room_id"] else ""),
                            f"All faculty, students/batches, and {rm_name} are free on {cand_day} ({s_t}–{e_t}).",
                            patch,
                            2 if cand_day == rec["day"] else 3,
                        )
                        found_slots += 1
                        if found_slots >= 4:
                            break

        proposals.sort(key=lambda p: (0 if p["verified_clean"] else 1, -p["clashes_resolved"], p["_priority"], p["title"]))
        for p in proposals:
            p.pop("_priority", None)

        reasoning_log.append(
            f"Analyzed {clash['id']} ({clash['clash_type']}): generated {len(proposals)} counterfactual-verified proposal(s)."
        )
        enriched_clashes.append({
            **clash,
            "proposals": proposals[:6],
        })

    return {
        "status": "CLASHES_FOUND",
        "valid": False,
        "hard_clash_count": base_count,
        "summary": base_report["summary"],
        "clashes": enriched_clashes,
        "agent_reasoning_log": reasoning_log,
        "faculty_workload": base_report["faculty_workload"],
    }


def apply_resolution_proposal(data, target_uid: str, patch: Dict[str, Any]) -> Dict[str, Any]:
    """
    Apply a single administrator-approved resolution patch to the persisted
    database record (`day_assignments`, `elective_groups`, or `lab_assignments`),
    then re-run global clash detection and resolution analysis.
    """
    if ":" not in target_uid:
        raise ValueError("Invalid target_uid")
    prefix, source_id = target_uid.split(":", 1)
    slots = _slot_map(data)
    teachers = {t.id: t for t in data.teachers}
    rooms = {r.id: r for r in data.rooms}

    if prefix == "DAY":
        grouped = adv.get_day_assignments_grouped()["days"]
        found_day = None
        found_idx = None
        for d, items in grouped.items():
            for idx, item in enumerate(items):
                if str(item.get("id")) == source_id:
                    found_day = d
                    found_idx = idx
                    break
            if found_day:
                break
        if found_day is None:
            raise KeyError(f"Day assignment {source_id} not found")

        item = dict(grouped[found_day][found_idx])
        is_lab = str(item.get("session_type") or "theory").lower() == "lab"
        for k, v in patch.items():
            item[k] = v

        target_day = item.get("day") or found_day
        if "slot_ids" in patch or "start_slot" in patch:
            sids = [int(s) for s in (item.get("slot_ids") or [])] or ([int(item["start_slot"]), int(item["start_slot"]) + 1] if is_lab else [int(item["start_slot"])])
            item["slot_ids"] = sids
            item["start_slot"] = sids[0]
            if sids[0] in slots and sids[-1] in slots:
                item["start_time"] = slots[sids[0]].start_time
                item["end_time"] = slots[sids[-1]].end_time

        if "primary_teacher_id" in patch:
            tid = item["primary_teacher_id"]
            item["primary_teacher_name"] = teachers[tid].name if tid in teachers else tid

        if is_lab and any(k in patch for k in ("additional_teacher_1_id", "additional_teacher_2_id", "secondary_teacher_ids")):
            if "secondary_teacher_ids" in patch:
                sec = list(patch["secondary_teacher_ids"] or [])
            else:
                sec = [item.get("additional_teacher_1_id") or "", item.get("additional_teacher_2_id") or ""]
            sec = [x for x in sec if x]
            item["secondary_teacher_ids"] = sec
            item["additional_teacher_1_id"] = sec[0] if len(sec) > 0 else ""
            item["additional_teacher_2_id"] = sec[1] if len(sec) > 1 else ""
            item["secondary_teacher_names"] = [teachers[tid].name if tid in teachers else tid for tid in sec]

        if "room_id" in patch:
            rid = item["room_id"]
            item["room_name"] = rooms[rid].name if rid in rooms else rid

        if target_day != found_day:
            grouped[found_day].pop(found_idx)
            item["day"] = target_day
            grouped[target_day].append(item)
            adv.save_day_assignments(found_day, grouped[found_day])
            adv.save_day_assignments(target_day, grouped[target_day])
        else:
            grouped[found_day][found_idx] = item
            adv.save_day_assignments(found_day, grouped[found_day])

    elif prefix == "ELEC":
        eg = adv.get_elective_group(source_id)
        if not eg:
            raise KeyError(f"Elective group {source_id} not found")
        if "primary_teacher_id" in patch and "teacher_id" not in patch:
            patch = {**patch, "teacher_id": patch["primary_teacher_id"]}
        for k, v in patch.items():
            eg[k] = v
        if "slot_ids" in patch or "start_slot" in patch:
            sids = [int(s) for s in (eg.get("slot_ids") or [eg.get("start_slot", 1)])]
            eg["slot_ids"] = sids
            eg["start_slot"] = sids[0]
            if sids[0] in slots and sids[-1] in slots:
                eg["start_time"] = slots[sids[0]].start_time
                eg["end_time"] = slots[sids[-1]].end_time
        if "teacher_id" in eg and eg["teacher_id"] in teachers:
            eg["teacher_name"] = teachers[eg["teacher_id"]].name
        if "room_id" in eg and eg["room_id"] in rooms:
            eg["room_name"] = rooms[eg["room_id"]].name
        adv.save_elective_group(eg)

    elif prefix == "LAB":
        labs = adv.list_lab_assignments()
        target = next((x for x in labs if str(x.get("id")) == source_id), None)
        if not target:
            raise KeyError(f"Laboratory assignment {source_id} not found")
        target = dict(target)
        for k, v in patch.items():
            target[k] = v
        if "slot_ids" in patch or "start_slot" in patch:
            sids = [int(s) for s in (target.get("slot_ids") or [int(target["start_slot"]), int(target["start_slot"]) + 1])]
            target["slot_ids"] = sids
            if sids[0] in slots and sids[-1] in slots:
                target["time"] = f"{slots[sids[0]].start_time} – {slots[sids[-1]].end_time}"
        if "primary_teacher_id" in patch and target["primary_teacher_id"] in teachers:
            target["primary_teacher_name"] = teachers[target["primary_teacher_id"]].name
        if any(k in patch for k in ("additional_teacher_1_id", "additional_teacher_2_id", "secondary_teacher_ids")):
            if "secondary_teacher_ids" in patch:
                sec = list(patch["secondary_teacher_ids"] or [])
            else:
                old_sec = list(target.get("secondary_teacher_ids") or ["", ""])
                sec = [
                    patch.get("additional_teacher_1_id", old_sec[0] if len(old_sec) > 0 else ""),
                    patch.get("additional_teacher_2_id", old_sec[1] if len(old_sec) > 1 else ""),
                ]
            sec = [x for x in sec if x]
            target["secondary_teacher_ids"] = sec
            target["secondary_teacher_names"] = [teachers[tid].name if tid in teachers else tid for tid in sec]
        if "room_id" in patch and target["room_id"] in rooms:
            target["room_name"] = rooms[target["room_id"]].name
        adv.save_lab_assignment(target)
    else:
        raise ValueError(f"Unsupported assignment source: {prefix}")

    # Immediately re-run complete global validation and AI analysis
    updated_analysis = analyze_and_propose_resolutions(data)
    return {
        "status": "applied",
        "target_uid": target_uid,
        "applied_patch": patch,
        "analysis": updated_analysis,
    }
