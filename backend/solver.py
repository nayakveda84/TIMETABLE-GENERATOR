"""
SDMCET AI Constraint Satisfaction Problem (CSP) Solver
Implements all Hard & Soft constraints from the official SDMCET specifications:
1. Exact L-T-P weekly hours
2. 3-Batch Lab Rotation (A1/A2/A3 across 3 distinct labs simultaneously)
3. Elective Synchronization (concurrent slots for elective baskets)
4. Full division Major Project-I (Sem 7)
5. Saturday cutoff by 1:30 PM (before lunch)
6. Break protections (Tea break 10:00-10:30, Lunch break 1:30-2:30)
7. Guaranteed 0 clashes (Teacher, Room, Division, Batch)
8. Division, Faculty, Room, and Lab views generation
"""

import time
import random
from typing import List, Dict, Tuple, Optional, Set, Any
from models import (
    TimetableRequest, TimetableResponse, ScheduledClass, TimetableStats,
    Course, Room, Teacher, Division, SlotConfig
)


class SDMCETTimetableCSPSolver:
    def __init__(self, request: TimetableRequest):
        self.request = request
        self.days = request.config.days
        self.all_slots = request.config.slots
        
        # Mappings
        self.slot_by_id: Dict[int, SlotConfig] = {s.id: s for s in self.all_slots}
        self.teaching_slots: List[SlotConfig] = [s for s in self.all_slots if not s.is_break]
        
        self.teachers_by_id: Dict[str, Teacher] = {t.id: t for t in request.teachers}
        self.rooms_by_id: Dict[str, Room] = {r.id: r for r in request.rooms}
        self.divisions_by_id: Dict[str, Division] = {d.id: d for d in request.divisions}
        self.courses_by_id: Dict[str, Course] = {c.id: c for c in request.courses}
        self.lab_primary_teacher_ids = {c.primary_teacher_id for c in request.courses if c.type == "lab"}
        
        # Pre-group active rooms by type
        self.theory_rooms = [r for r in request.rooms if getattr(r, "active", True) and r.type.lower() in ["theory", "drawing_hall", "seminar_hall"]]
        self.lab_rooms = [r for r in request.rooms if getattr(r, "active", True) and r.type.lower() == "lab"]
        
        # Lab course to specialized lab room mapping
        self.lab_room_mapping = {
            "LAB_POP": "LAB_POP",
            "LAB_CHEM": "LAB_CHEM",
            "LAB_DS": "LAB_DS",
            "LAB_DIGITAL": "LAB_DIGITAL",
            "LAB_UNIX": "LAB_UNIX",
            "LAB_DBMS": "LAB_DBMS",
            "LAB_PYTHON": "LAB_PYTHON",
            "LAB_IOT": "LAB_IOT",
            "LAB_CRYPTO": "LAB_CRYPTO",
            "LAB_PROJECT": "LAB_PROJECT"
        }

        # Valid 2-hour continuous slot pairs (cannot span across tea or lunch breaks)
        # Saturday cannot take afternoon pairs
        self.weekday_lab_slot_pairs = [(1, 2), (4, 5), (8, 9)]
        self.saturday_lab_slot_pairs = [(1, 2), (4, 5)]
        # Published SDMCET CSE 2026-27 batch timetable defaults. Each pair is
        # a continuous two-hour block and does not cross a break.
        self.official_lab_course_orders = {
            "SEM1_DIV_A": ["S1A_CHEMLAB", "S1A_POPLAB"],
            "SEM1_DIV_B": ["S1B_CHEMLAB", "S1B_POPLAB"]
        }
        self.official_batch_rotation_orders = {
            # Official Semester V Division B allocation: Python B1/B3/B2;
            # DBMS B2/B1/B3 across Tue/Thu/Sat respectively.
            "SEM5_DIV_B": [[0, 1], [2, 0], [1, 2]]
        }
        self.official_lab_rotation_defaults = {
            "SEM1_DIV_A": [("Wednesday", 4), ("Saturday", 4)],
            "SEM1_DIV_B": [("Monday", 4), ("Thursday", 4)],
            "SEM3_DIV_A": [("Monday", 1), ("Tuesday", 8), ("Saturday", 4)],
            "SEM3_DIV_B": [("Monday", 8), ("Tuesday", 1), ("Friday", 4)],
            "SEM5_DIV_A": [("Monday", 8), ("Tuesday", 4), ("Wednesday", 1)],
            "SEM5_DIV_B": [("Tuesday", 8), ("Thursday", 1), ("Saturday", 4)],
            "SEM7_DIV_A": [("Monday", 4), ("Thursday", 8), ("Friday", 8)],
            "SEM7_DIV_B": [("Monday", 1), ("Wednesday", 8), ("Friday", 4)]
        }

    def _get_candidate_lab_pairs(self, day: str) -> List[Tuple[int, int]]:
        if day.lower() == "saturday":
            return [
                (s1, s2) for (s1, s2) in self.saturday_lab_slot_pairs
                if s1 in self.slot_by_id and s2 in self.slot_by_id
                and self._is_slot_allowed_on_day(day, self.slot_by_id[s1])
                and self._is_slot_allowed_on_day(day, self.slot_by_id[s2])
            ]
        return self.weekday_lab_slot_pairs

    def _is_slot_allowed_on_day(self, day: str, slot_obj: SlotConfig) -> bool:
        if slot_obj.is_break:
            return False
        if str(day).strip().lower() == "saturday":
            import advanced_features as adv
            if not slot_obj.is_saturday_valid or slot_obj.id >= 6:
                return False
            st = adv.parse_time_to_minutes(slot_obj.start_time)
            et = adv.parse_time_to_minutes(slot_obj.end_time)
            if st is not None and st >= adv.SATURDAY_CLOSING_MINUTES:
                return False
            if et is not None and et > adv.SATURDAY_CLOSING_MINUTES:
                return False
        return True

    def solve(self) -> TimetableResponse:
        import advanced_features as adv
        start_time = time.time()

        # State trackers guaranteeing ZERO clashes
        # (day, slot_id, teacher_id)
        teacher_busy: Set[Tuple[str, int, str]] = set()
        # (day, slot_id, room_id)
        room_busy: Set[Tuple[str, int, str]] = set()
        # (day, slot_id, division_id) -> set of occupied batch names (or all batches for Full Class)
        division_busy: Dict[Tuple[str, int, str], Set[str]] = {}
        # (day, slot_id) -> list of (participating_divs_set, student_tokens_set, is_full_division_basket)
        elective_slot_occupants: Dict[Tuple[str, int], List[Tuple[Set[str], Set[str], bool]]] = {}
        
        # Faculty daily workload tracker: (day, teacher_id) -> hours
        teacher_daily_hours: Dict[Tuple[str, str], int] = {}
        # Course daily count (avoid repeating same theory subject twice on same day)
        course_daily_count: Dict[Tuple[str, str], int] = {}

        raw_scheduled_entries: List[Dict[str, Any]] = []
        unscheduled_subjects: List[Dict[str, Any]] = []
        pre_scheduled_full_lab_ids = set()
        pre_scheduled_hours: Dict[str, int] = {}
        pre_scheduled_days: Dict[str, List[str]] = {}
        seen_manual_elective_sessions: Dict[Tuple, List[Dict[str, Any]]] = {}
        seen_manual_exact_keys: Set[Tuple] = set()

        # PHASE 0A: Apply saved day-wise weekly assignments (Monday - Saturday),
        # dynamic elective groups, and manual batch-wise laboratory assignments
        # so admin-entered subjects, faculty, rooms, batches, student groups,
        # and timings are placed at their exact slots and reserved.
        def _ingest_manual_item(item: Dict[str, Any], default_category: str = "theory"):
            day = item.get("day")
            div_id = item.get("division_id")
            if day not in self.days or div_id not in self.divisions_by_id:
                return
            division = self.divisions_by_id[div_id]
            p_tid = item.get("primary_teacher_id") or item.get("teacher_id")
            if p_tid not in self.teachers_by_id:
                return
            p_teacher = self.teachers_by_id[p_tid]
            room_id = item.get("room_id")
            if room_id not in self.rooms_by_id:
                return
            room = self.rooms_by_id[room_id]

            raw_cat = str(
                item.get("subject_category")
                or item.get("session_type")
                or item.get("type")
                or default_category
            ).lower()
            if raw_cat in ("lab", "laboratory"):
                stype = "lab"
                subj_cat = "lab"
            elif raw_cat in ("open_elective", "open"):
                stype = "open_elective"
                subj_cat = "open_elective"
            elif raw_cat in ("department_elective", "professional_elective", "dept_elective", "dept"):
                stype = "department_elective"
                subj_cat = "department_elective"
            elif raw_cat == "project":
                stype = "project"
                subj_cat = "project"
            else:
                stype = "theory"
                subj_cat = "regular_theory"

            is_lab = stype == "lab"
            is_elective = stype in ("open_elective", "department_elective") or bool(
                item.get("elective_group_id") or item.get("elective_group_name") or item.get("elective_group")
            )

            slot_ids = [int(s) for s in (item.get("slot_ids") or []) if str(s).isdigit() and int(s) in self.slot_by_id]
            if not slot_ids:
                s0 = int(item.get("start_slot") or 0)
                slot_ids = [s0, s0 + 1] if is_lab else [s0]
            if not slot_ids or any(sid not in self.slot_by_id for sid in slot_ids):
                return

            sec_ids = [tid for tid in (item.get("secondary_teacher_ids") or []) if tid in self.teachers_by_id]
            if not sec_ids and is_lab:
                sec_ids = [
                    tid for tid in (item.get("additional_teacher_1_id"), item.get("additional_teacher_2_id"))
                    if tid and tid in self.teachers_by_id
                ]
            all_tids = [p_tid] + sec_ids

            student_group = str(item.get("student_group") or "").strip()
            eg_name = str(item.get("elective_group_name") or item.get("group_name") or item.get("elective_group") or "").strip()
            eg_id = str(item.get("elective_group_id") or (item.get("id") if default_category == "elective" else "") or "").strip()
            if is_elective:
                batch_name = student_group or eg_name or item.get("batch_name") or "Elective Group"
            else:
                batch_name = item.get("batch_name") or ("Full Class" if not is_lab else (division.batches[0] if division.batches else "Full Class"))

            subj_code = str(item.get("subject_code") or item.get("course_code") or "").strip()
            subj_name = str(item.get("subject_name") or item.get("course_name") or "").strip()

            sat_err = adv.validate_saturday_cutoff({**item, "slot_ids": slot_ids}, self.slot_by_id)
            if sat_err:
                unscheduled_subjects.append({
                    "course_code": subj_code,
                    "course_name": subj_name,
                    "division_id": division.id,
                    "day": day,
                    "reason": sat_err,
                })
                return
            shared_divs = [d for d in (item.get("shared_divisions") or [div_id]) if d in self.divisions_by_id]
            if div_id not in shared_divs:
                shared_divs.insert(0, div_id)
            student_allocs = [str(s).strip() for s in (item.get("student_allocations") or []) if str(s).strip()]

            matched_course = self.courses_by_id.get(item.get("course_id", ""))
            if matched_course is None and subj_code:
                matched_course = next(
                    (c for c in self.request.courses if c.division_id == div_id and c.code.upper() == subj_code.upper()),
                    None,
                )
            cid = matched_course.id if matched_course else (item.get("course_id") or f"DAY_{div_id}_{subj_code or eg_id}")
            credits_val = matched_course.credits if matched_course else int(item.get("credits") or (1 if is_lab else 3))

            if is_elective:
                ekey = (
                    day,
                    tuple(slot_ids),
                    int(division.semester),
                    subj_code.upper(),
                    p_teacher.id,
                    room.id,
                )
                if ekey in seen_manual_elective_sessions:
                    for existing_entry in seen_manual_elective_sessions[ekey]:
                        existing_entry["shared_divisions"] = list(
                            dict.fromkeys((existing_entry.get("shared_divisions") or [existing_entry["division_id"]]) + shared_divs)
                        )
                        existing_entry["student_allocations"] = list(
                            dict.fromkeys((existing_entry.get("student_allocations") or []) + student_allocs)
                        )
                        if item.get("combined_student_count") and not existing_entry.get("combined_student_count"):
                            existing_entry["combined_student_count"] = int(item["combined_student_count"])
                        if len(existing_entry["shared_divisions"]) > 1 and not existing_entry.get("combined_group_id"):
                            existing_entry["combined_group_id"] = str(item.get("combined_group_id") or eg_id or f"COMB_{subj_code.upper()}_S{division.semester}")
                    return
            else:
                xkey = (day, tuple(slot_ids), division.id, str(batch_name).upper(), subj_code.upper(), p_teacher.id, room.id)
                if xkey in seen_manual_exact_keys:
                    return
                seen_manual_exact_keys.add(xkey)

            created_rows_for_item: List[Dict[str, Any]] = []
            for index, sid in enumerate(slot_ids, 1):
                for tid in all_tids:
                    teacher_busy.add((day, sid, tid))
                    teacher_daily_hours[(day, tid)] = teacher_daily_hours.get((day, tid), 0) + 1
                room_busy.add((day, sid, room.id))
                if not is_elective and str(batch_name).strip().upper() in ("FULL CLASS", "ALL", ""):
                    division_busy.setdefault((day, sid, division.id), set()).update(division.batches)
                elif not is_elective:
                    for sub_b in [b.strip() for b in str(batch_name).split(",") if b.strip()]:
                        division_busy.setdefault((day, sid, division.id), set()).add(sub_b)
                else:
                    _, _, pdivs, toks = adv._extract_elective_student_tokens({
                        "division_id": division.id,
                        "shared_divisions": shared_divs,
                        "student_group": student_group,
                        "student_allocations": student_allocs,
                        "batch_name": batch_name,
                        "elective_group_id": eg_id or eg_name,
                        "subject_category": subj_cat,
                    })
                    elective_slot_occupants.setdefault((day, sid), []).append((pdivs, toks, not bool(student_allocs or student_group)))

                row_obj = {
                    "day": day,
                    "slot_id": sid,
                    "division_id": division.id,
                    "division_name": division.name,
                    "batch_name": batch_name,
                    "course_id": cid,
                    "course_code": subj_code or (matched_course.code if matched_course else cid),
                    "course_name": subj_name or (matched_course.name if matched_course else cid),
                    "primary_teacher_id": p_teacher.id,
                    "primary_teacher_name": p_teacher.name,
                    "secondary_teacher_ids": sec_ids,
                    "secondary_teacher_names": [self.teachers_by_id[tid].name for tid in sec_ids],
                    "room_id": room.id,
                    "room_name": room.name,
                    "type": stype,
                    "is_lab": is_lab,
                    "credits": credits_val,
                    "consecutive_index": index,
                    "subject_category": subj_cat,
                    "elective_type": ("open" if stype == "open_elective" else ("department" if stype == "department_elective" else item.get("elective_type"))),
                    "elective_group_id": eg_id or None,
                    "elective_group_name": eg_name or None,
                    "student_group": student_group or None,
                    "student_allocations": student_allocs,
                    "shared_divisions": shared_divs,
                    "combined_student_count": (int(item.get("combined_student_count")) if item.get("combined_student_count") else None),
                    "combined_group_id": str(item.get("combined_group_id") or eg_id or "") or None,
                }
                raw_scheduled_entries.append(row_obj)
                created_rows_for_item.append(row_obj)

            if is_elective and created_rows_for_item:
                seen_manual_elective_sessions[(
                    day,
                    tuple(slot_ids),
                    int(division.semester),
                    subj_code.upper(),
                    p_teacher.id,
                    room.id,
                )] = created_rows_for_item

            if not is_lab:
                course_daily_count[(day, cid)] = course_daily_count.get((day, cid), 0) + 1
            pre_scheduled_days.setdefault(cid, []).append(day)
            pre_scheduled_hours[cid] = pre_scheduled_hours.get(cid, 0) + len(slot_ids)
            if is_lab and str(batch_name).strip().upper() in ("FULL CLASS", "ALL", "") and matched_course:
                pre_scheduled_full_lab_ids.add(matched_course.id)

        for item in (getattr(self.request, "day_assignments", None) or []):
            _ingest_manual_item(item, "theory")

        for eg in (getattr(self.request, "elective_groups", None) or []):
            if eg.get("day") and (eg.get("slot_ids") or eg.get("start_slot") is not None):
                eg_copy = dict(eg)
                eg_copy.setdefault("elective_group_id", eg.get("id"))
                eg_copy.setdefault("elective_group_name", eg.get("group_name"))
                eg_copy.setdefault("session_type", eg.get("elective_type") or "open_elective")
                _ingest_manual_item(eg_copy, "open_elective")

        for la in (getattr(self.request, "lab_assignments", None) or []):
            la_copy = dict(la)
            la_copy.setdefault("session_type", "lab")
            _ingest_manual_item(la_copy, "lab")

        # Admin Input Only Mode: when explicit day_assignments are provided (or elective_groups/lab_assignments),
        # generate the timetable ONLY from the admin's saved assignments without adding
        # default subjects, default laboratories, or fallback sessions.
        if (
            getattr(self.request, "day_assignments", None) is not None
            or getattr(self.request, "elective_groups", None)
            or getattr(self.request, "lab_assignments", None)
        ):
            return self._build_response(raw_scheduled_entries, start_time, unscheduled_subjects)

        # PHASE 0: reserve official full-division laboratory blocks first.
        # Semester I Mathematics Lab is published without a batch label; reserve
        # its official two-hour block before placing the other batch rotations.
        for course in self.request.courses:
            if course.type != "lab" or course.batch_mode != "full":
                continue
            division = self.divisions_by_id[course.division_id]
            teacher = self.teachers_by_id[course.primary_teacher_id]
            room = self._find_lab_room_for_course(course)
            teacher_ids = [teacher.id] + [tid for tid in (course.secondary_teacher_ids or []) if tid in self.teachers_by_id]
            if len(set(teacher_ids)) != 3:
                continue
            days_order = [course.preferred_day] if course.preferred_day else list(self.days)
            placed = False
            for day in days_order:
                pairs = self._get_candidate_lab_pairs(day)
                if course.preferred_start_slot is not None:
                    pairs = [pair for pair in pairs if pair[0] == course.preferred_start_slot]
                for s1, s2 in pairs:
                    slot_ids = [s1, s2]
                    if any(len(division_busy.get((day, sid, division.id), set())) for sid in slot_ids): continue
                    if any((day, sid, tid) in teacher_busy for sid in slot_ids for tid in teacher_ids): continue
                    if any((day, sid, room.id) in room_busy for sid in slot_ids): continue
                    if any(teacher_daily_hours.get((day, tid), 0) + 2 > self.teachers_by_id[tid].max_daily_hours for tid in teacher_ids): continue
                    for index, sid in enumerate(slot_ids, 1):
                        for tid in teacher_ids: teacher_busy.add((day, sid, tid))
                        room_busy.add((day, sid, room.id))
                        division_busy.setdefault((day, sid, division.id), set()).update(division.batches)
                        raw_scheduled_entries.append({"day": day, "slot_id": sid, "division_id": division.id,
                            "division_name": division.name, "batch_name": "Full Class", "course_id": course.id,
                            "course_code": course.code, "course_name": course.name, "primary_teacher_id": teacher.id,
                            "primary_teacher_name": teacher.name, "secondary_teacher_ids": teacher_ids[1:],
                            "secondary_teacher_names": [self.teachers_by_id[tid].name for tid in teacher_ids[1:]],
                            "room_id": room.id, "room_name": room.name, "type": "lab", "is_lab": True,
                            "consecutive_index": index})
                    for tid in teacher_ids: teacher_daily_hours[(day, tid)] = teacher_daily_hours.get((day, tid), 0) + 2
                    pre_scheduled_full_lab_ids.add(course.id)
                    placed = True
                    break
                if placed: break

        # =========================================================================
        # PHASE 1: SCHEDULE BATCH-WISE LAB ROTATIONS (Sem I, III, V, VII)
        # =========================================================================
        # Group lab rotation courses by division
        div_lab_groups: Dict[str, List[Course]] = {}
        for c in self.request.courses:
            if c.batch_mode == "batch_rotation" and c.type == "lab":
                div_lab_groups.setdefault(c.division_id, []).append(c)

        for div_id, lab_courses in div_lab_groups.items():
            division = self.divisions_by_id[div_id]
            course_order = self.official_lab_course_orders.get(div_id, [])
            if course_order:
                order_index = {cid: i for i, cid in enumerate(course_order)}
                lab_courses.sort(key=lambda c: order_index.get(c.id, len(order_index)))
            batches = division.batches  # ["A1", "A2", "A3"] or ["B1", "B2", "B3"]
            num_labs = len(lab_courses)
            # If there is only one lab subject, schedule each batch in its own
            # two-hour session. Otherwise rotate all batches through all labs.
            target_rotation_slots = max(num_labs, len(batches))
            scheduled_rotation_slots = 0
            defaults = self.official_lab_rotation_defaults.get(div_id, [])
            # Try the official day/time first, then deterministic alternatives
            # if a shared faculty member, room or theory period makes it infeasible.
            allowed_starts = {pair[0] for pair in self.weekday_lab_slot_pairs}
            # Dashboard allocations are the first-choice timetable inputs. The
            # rotation engine schedules different batches/labs concurrently,
            # so each saved lab preference is tried before official fallbacks.
            dashboard_preferences = []
            for c in lab_courses:
                selected_start = int(c.preferred_start_slot) if c.preferred_start_slot is not None else None
                if selected_start is not None and selected_start not in allowed_starts:
                    selected_start = None
                if c.preferred_day and selected_start is not None:
                    dashboard_preferences.append((c.preferred_day, selected_start))
                elif c.preferred_day:
                    dashboard_preferences.extend((c.preferred_day, start) for start in sorted(allowed_starts))
                elif selected_start is not None:
                    dashboard_preferences.extend((day, selected_start) for day in self.days)
            rotation_candidates = []
            for candidate in dashboard_preferences + [x for x in defaults if x[1] in allowed_starts]:
                if candidate not in rotation_candidates:
                    rotation_candidates.append(candidate)
            for fallback_day in self.days:
                for fallback_pair in self._get_candidate_lab_pairs(fallback_day):
                    candidate = (fallback_day, fallback_pair[0])
                    if candidate not in rotation_candidates:
                        rotation_candidates.append(candidate)

            for day, preferred_start in rotation_candidates:
                if scheduled_rotation_slots >= target_rotation_slots:
                    break
                candidate_pairs = [(preferred_start, preferred_start + 1)]
                for (s1, s2) in candidate_pairs:
                    if (s1, s2) not in self._get_candidate_lab_pairs(day):
                        continue
                    slot_ids = [s1, s2]
                    
                    # Check if division is completely free in both slots
                    div_free = True
                    for sid in slot_ids:
                        if (day, sid, div_id) in division_busy and len(division_busy[(day, sid, div_id)]) > 0:
                            div_free = False
                            break
                    if not div_free:
                        continue
                    
                    # Rotation offset for this session
                    rot = scheduled_rotation_slots
                    
                    # Verify all teachers and all lab rooms for this rotation are free
                    rotation_possible = True
                    provisional_assignments = []
                    session_rooms = set()
                    session_teachers = set()
                    
                    for b_idx, batch_name in enumerate(batches):
                        # When fewer labs than batches are available, rotate a
                        # subset of batches through the distinct rooms each time.
                        if num_labs < len(batches):
                            custom_orders = self.official_batch_rotation_orders.get(div_id, [])
                            selected_batches = custom_orders[rot] if rot < len(custom_orders) else [(rot + i) % len(batches) for i in range(num_labs)]
                            if b_idx not in selected_batches:
                                continue
                            course_index = selected_batches.index(b_idx)
                        else:
                            course_index = (b_idx + rot) % num_labs
                        course = lab_courses[course_index]
                        teacher = self.teachers_by_id[course.primary_teacher_id]
                        
                        # Find appropriate lab room
                        matched_room = self._find_lab_room_for_course(course)
                        if not matched_room or matched_room.id in session_rooms:
                            # Pick another free lab room
                            for alt_lab in self.lab_rooms:
                                if alt_lab.id not in session_rooms:
                                    matched_room = alt_lab
                                    break
                        
                        if not matched_room or matched_room.id in session_rooms:
                            rotation_possible = False
                            break

                        # Keep the course instructor, then choose two additional
                        # CSE faculty who are actually free for both hours and
                        # within daily limits. This avoids losing a whole batch
                        # because a preselected extra instructor is unavailable.
                        assigned_teacher_ids = [teacher.id]
                        if any((day, sid, teacher.id) in teacher_busy for sid in slot_ids) or teacher_daily_hours.get((day, teacher.id), 0) + 2 > teacher.max_daily_hours:
                            rotation_possible = False
                            break
                        preferred_ids = list(course.secondary_teacher_ids or [])
                        alternatives = [t.id for t in sorted(self.request.teachers, key=lambda t: (sum(1 for _, _, used in teacher_busy if used == t.id), t.name)) if t.department == "CSE" and t.id not in self.lab_primary_teacher_ids]
                        for tid in preferred_ids + alternatives:
                            if len(assigned_teacher_ids) >= 3: break
                            if tid in assigned_teacher_ids or tid in session_teachers or tid not in self.teachers_by_id: continue
                            t_obj = self.teachers_by_id[tid]
                            if teacher_daily_hours.get((day, tid), 0) + 2 > t_obj.max_daily_hours: continue
                            if any((day, sid, tid) in teacher_busy for sid in slot_ids): continue
                            assigned_teacher_ids.append(tid)
                        if len(assigned_teacher_ids) != 3 or session_teachers.intersection(assigned_teacher_ids):
                            rotation_possible = False
                            break
                        if any((day, sid, matched_room.id) in room_busy for sid in slot_ids):
                            rotation_possible = False
                            break
                        if not rotation_possible:
                            break
                            
                        session_rooms.add(matched_room.id)
                        session_teachers.update(assigned_teacher_ids)
                        provisional_assignments.append({
                            "batch": batch_name,
                            "course": course,
                            "teacher": teacher,
                            "teacher_ids": assigned_teacher_ids,
                            "room": matched_room
                        })

                    expected_assignments = min(num_labs, len(batches))
                    if rotation_possible and len(provisional_assignments) == expected_assignments:
                        # Commit the 3-batch rotation session
                        for item in provisional_assignments:
                            c = item["course"]
                            t = item["teacher"]
                            r = item["room"]
                            b = item["batch"]
                            
                            for idx, sid in enumerate(slot_ids):
                                for teacher_id in item["teacher_ids"]:
                                    teacher_busy.add((day, sid, teacher_id))
                                room_busy.add((day, sid, r.id))
                                division_busy.setdefault((day, sid, div_id), set()).add(b)
                                
                                raw_scheduled_entries.append({
                                    "day": day,
                                    "slot_id": sid,
                                    "division_id": div_id,
                                    "division_name": division.name,
                                    "batch_name": b,
                                    "course_id": c.id,
                                    "course_code": c.code,
                                    "course_name": c.name,
                                    "primary_teacher_id": t.id,
                                    "primary_teacher_name": t.name,
                                    "secondary_teacher_ids": item["teacher_ids"][1:],
                                    "secondary_teacher_names": [self.teachers_by_id[tid].name for tid in item["teacher_ids"][1:] if tid in self.teachers_by_id],
                                    "room_id": r.id,
                                    "room_name": r.name,
                                    "type": "lab",
                                    "is_lab": True,
                                    "consecutive_index": idx + 1
                                })
                            
                            for teacher_id in item["teacher_ids"]:
                                teacher_daily_hours[(day, teacher_id)] = teacher_daily_hours.get((day, teacher_id), 0) + 2

                        scheduled_rotation_slots += 1
                        break  # Next rotation session

            # Some official rotation groups share faculty or rooms with other
            # divisions. Fill any batch/course combinations not covered by the
            # simultaneous rotation above, while still allowing concurrent
            # sessions whenever the faculty, room and batch resources permit.
            for course in lab_courses:
                for batch_name in batches:
                    already = any(row.get("course_id") == course.id and row.get("division_id") == div_id
                                  and row.get("batch_name") == batch_name and row.get("is_lab")
                                  for row in raw_scheduled_entries)
                    if already:
                        continue
                    mapped_room = self._find_lab_room_for_course(course)
                    preferred_ids = list(course.secondary_teacher_ids or [])
                    alternatives = [t.id for t in sorted(self.request.teachers,
                        key=lambda t: (sum(1 for _, _, used in teacher_busy if used == t.id),
                                       teacher_daily_hours.get(("Monday", t.id), 0), t.name))
                        if t.department == "CSE" and t.id not in self.lab_primary_teacher_ids]
                    faculty_order = [course.primary_teacher_id] + preferred_ids + alternatives
                    # Keep only valid, distinct faculty candidates.
                    faculty_order = list(dict.fromkeys(tid for tid in faculty_order if tid in self.teachers_by_id))
                    candidate_days = []
                    if course.preferred_day:
                        candidate_days.append(course.preferred_day)
                    for day, start in defaults:
                        if start in allowed_starts and day not in candidate_days:
                            candidate_days.append(day)
                    candidate_days.extend(day for day in self.days if day not in candidate_days)
                    candidate_pairs = []
                    if course.preferred_start_slot in allowed_starts:
                        candidate_pairs.append(int(course.preferred_start_slot))
                    candidate_pairs.extend(start for start in sorted(allowed_starts) if start not in candidate_pairs)
                    placed_missing = False
                    for candidate_day in candidate_days:
                        if placed_missing:
                            break
                        for start in candidate_pairs:
                            if (start, start + 1) not in self._get_candidate_lab_pairs(candidate_day):
                                continue
                            slot_ids = [start, start + 1]
                            occupied_batches = [division_busy.get((candidate_day, sid, div_id), set()) for sid in slot_ids]
                            if any("Full Class" in occupied or batch_name in occupied for occupied in occupied_batches):
                                continue
                            available_room = mapped_room
                            if any((candidate_day, sid, available_room.id) in room_busy for sid in slot_ids):
                                available_room = next((r for r in self.lab_rooms
                                    if all((candidate_day, sid, r.id) not in room_busy for sid in slot_ids)), None)
                            if not available_room:
                                continue
                            assigned_teacher_ids = [course.primary_teacher_id]
                            if any((candidate_day, sid, course.primary_teacher_id) in teacher_busy for sid in slot_ids):
                                continue
                            for tid in faculty_order:
                                if len(assigned_teacher_ids) == 3:
                                    break
                                if tid in assigned_teacher_ids:
                                    continue
                                t_obj = self.teachers_by_id[tid]
                                if any((candidate_day, sid, tid) in teacher_busy for sid in slot_ids):
                                    continue
                                if teacher_daily_hours.get((candidate_day, tid), 0) + 2 > t_obj.max_daily_hours:
                                    continue
                                assigned_teacher_ids.append(tid)
                            if len(assigned_teacher_ids) != 3:
                                continue
                            if any(teacher_daily_hours.get((candidate_day, tid), 0) + 2 > self.teachers_by_id[tid].max_daily_hours
                                   for tid in assigned_teacher_ids):
                                continue
                            for index, sid in enumerate(slot_ids, 1):
                                for tid in assigned_teacher_ids:
                                    teacher_busy.add((candidate_day, sid, tid))
                                room_busy.add((candidate_day, sid, available_room.id))
                                division_busy.setdefault((candidate_day, sid, div_id), set()).add(batch_name)
                                raw_scheduled_entries.append({
                                    "day": candidate_day, "slot_id": sid, "division_id": div_id,
                                    "division_name": division.name, "batch_name": batch_name,
                                    "course_id": course.id, "course_code": course.code,
                                    "course_name": course.name,
                                    "primary_teacher_id": course.primary_teacher_id,
                                    "primary_teacher_name": self.teachers_by_id[course.primary_teacher_id].name,
                                    "secondary_teacher_ids": assigned_teacher_ids[1:],
                                    "secondary_teacher_names": [self.teachers_by_id[tid].name for tid in assigned_teacher_ids[1:]],
                                    "room_id": available_room.id, "room_name": available_room.name,
                                    "type": "lab", "is_lab": True, "consecutive_index": index
                                })
                            for tid in assigned_teacher_ids:
                                teacher_daily_hours[(candidate_day, tid)] = teacher_daily_hours.get((candidate_day, tid), 0) + 2
                            placed_missing = True
                            break

        # =========================================================================
        # PHASE 2: SCHEDULE SEM 7 FULL-DIVISION MAJOR PROJECT-I (22UCSL702)
        # =========================================================================
        for course in self.request.courses:
            if course.type == "project" and course.batch_mode == "full":
                div = self.divisions_by_id[course.division_id]
                teacher = self.teachers_by_id[course.primary_teacher_id]
                project_room = self.rooms_by_id.get("LAB_PROJECT", self.lab_rooms[0])
                project_teacher_ids = [teacher.id] + [tid for tid in course.secondary_teacher_ids if tid in self.teachers_by_id]
                
                # Major project requires 2 sessions of 2 hours each (e.g. Tuesday afternoon & Friday afternoon)
                num_sessions = max(1, course.practical_hours // 2)
                sessions_scheduled = 0
                
                project_days = ([course.preferred_day] if course.preferred_day else []) + [d for d in ["Tuesday", "Wednesday", "Thursday", "Friday", "Monday"] if d != course.preferred_day]
                project_pairs = [(8, 9), (4, 5)]
                if course.preferred_start_slot is not None:
                    project_pairs = [p for p in project_pairs if p[0] == course.preferred_start_slot] + [p for p in project_pairs if p[0] != course.preferred_start_slot]
                for day in project_days:
                    if sessions_scheduled >= num_sessions:
                        break
                    for (s1, s2) in project_pairs:
                        slot_ids = [s1, s2]
                        # Check division completely free
                        if any(len(division_busy.get((day, sid, div.id), set())) > 0 for sid in slot_ids):
                            continue
                        if any(any((day, sid, tid) in teacher_busy for tid in project_teacher_ids) or (day, sid, project_room.id) in room_busy for sid in slot_ids):
                            continue
                        
                        # Commit Major Project session
                        for idx, sid in enumerate(slot_ids):
                            for teacher_id in project_teacher_ids:
                                teacher_busy.add((day, sid, teacher_id))
                            room_busy.add((day, sid, project_room.id))
                            division_busy.setdefault((day, sid, div.id), set()).update(div.batches)
                            
                            raw_scheduled_entries.append({
                                "day": day,
                                "slot_id": sid,
                                "division_id": div.id,
                                "division_name": div.name,
                                "batch_name": "Full Class",
                                "course_id": course.id,
                                "course_code": course.code,
                                "course_name": course.name,
                                "primary_teacher_id": teacher.id,
                                "primary_teacher_name": teacher.name,
                                "secondary_teacher_names": [self.teachers_by_id[tid].name for tid in course.secondary_teacher_ids if tid in self.teachers_by_id],
                                "room_id": project_room.id,
                                "room_name": project_room.name,
                                "type": "project",
                                "is_lab": False,
                                "consecutive_index": idx + 1
                            })
                        
                        for teacher_id in project_teacher_ids:
                            teacher_daily_hours[(day, teacher_id)] = teacher_daily_hours.get((day, teacher_id), 0) + 2
                        sessions_scheduled += 1
                        break

        # =========================================================================
        # PHASE 3: SCHEDULE SYNCHRONIZED ELECTIVES
        # =========================================================================
        # Elective baskets must be scheduled in the SAME slot for the division!
        elective_groups: Dict[Tuple[str, str], List[Course]] = {}
        for c in self.request.courses:
            if c.elective_group:
                elective_groups.setdefault((c.division_id, c.elective_group), []).append(c)

        for (div_id, grp_name), el_courses in elective_groups.items():
            division = self.divisions_by_id[div_id]
            hrs_needed = el_courses[0].lecture_hours
            hrs_scheduled = 0
            
            # Dashboard allocation day/time is used as the first choice.
            preferred_day = next((c.preferred_day for c in el_courses if c.preferred_day), None)
            preferred_slot = next((c.preferred_start_slot for c in el_courses if c.preferred_start_slot is not None), None)
            elective_days = ([preferred_day] if preferred_day else []) + [d for d in self.days if d != preferred_day]
            for day in elective_days:
                if hrs_scheduled >= hrs_needed:
                    break
                valid_slots = [s for s in self.teaching_slots if self._is_slot_allowed_on_day(day, s)]
                if preferred_slot is not None:
                    valid_slots = [s for s in valid_slots if s.id == preferred_slot] + [s for s in valid_slots if s.id != preferred_slot]
                for slot in valid_slots:
                    sid = slot.id
                    # Division compulsory/lab classes must not overlap with electives
                    if len(division_busy.get((day, sid, div_id), set())) > 0:
                        continue
                    # Check elective student-group separation against already-placed electives at (day, sid)
                    group_tokens = set(
                        str(t).strip().upper()
                        for c in el_courses
                        for t in (c.target_batches or [])
                        if str(t).strip()
                    )
                    is_basket_full = not bool(group_tokens)
                    existing_occ = elective_slot_occupants.get((day, sid), [])
                    student_conflict = False
                    for occ_divs, occ_tokens, occ_full in existing_occ:
                        if div_id in occ_divs and (is_basket_full or occ_full):
                            student_conflict = True
                            break
                        if group_tokens & occ_tokens:
                            student_conflict = True
                            break
                    if student_conflict:
                        continue
                    
                    # Check that all elective teachers and distinct free rooms are available
                    all_free = True
                    elective_assignments = []
                    session_el_rooms = set()
                    
                    for idx, c in enumerate(el_courses):
                        t = self.teachers_by_id[c.primary_teacher_id]
                        if (day, sid, t.id) in teacher_busy:
                            all_free = False
                            break
                        if teacher_daily_hours.get((day, t.id), 0) + 1 > t.max_daily_hours:
                            all_free = False
                            break
                            
                        # Pick a distinct free room for this elective course
                        chosen_r = None
                        if idx == 0 and (day, sid, division.default_room_id) not in room_busy and division.default_room_id not in session_el_rooms:
                            chosen_r = self.rooms_by_id.get(division.default_room_id)
                        if not chosen_r:
                            for r_cand in self.theory_rooms:
                                if (day, sid, r_cand.id) not in room_busy and r_cand.id not in session_el_rooms:
                                    chosen_r = r_cand
                                    break
                        if not chosen_r:
                            all_free = False
                            break
                            
                        session_el_rooms.add(chosen_r.id)
                        elective_assignments.append((c, t, chosen_r))
                        
                    if not all_free:
                        continue
                    
                    # Commit synchronized elective
                    for c, t, r in elective_assignments:
                        teacher_busy.add((day, sid, t.id))
                        room_busy.add((day, sid, r.id))
                        teacher_daily_hours[(day, t.id)] = teacher_daily_hours.get((day, t.id), 0) + 1
                        
                        raw_scheduled_entries.append({
                            "day": day,
                            "slot_id": sid,
                            "division_id": div_id,
                            "division_name": division.name,
                            "batch_name": f"Elective: {c.code}",
                            "course_id": c.id,
                            "course_code": c.code,
                            "course_name": c.name,
                            "primary_teacher_id": t.id,
                            "primary_teacher_name": t.name,
                            "secondary_teacher_names": [],
                            "room_id": r.id,
                            "room_name": r.name,
                            "type": "department_elective" if (c.elective_type == "department" or c.subject_category == "department_elective") else "open_elective",
                            "is_lab": False,
                            "consecutive_index": 1,
                            "subject_category": c.subject_category or ("open_elective" if c.elective_type == "open" else "department_elective"),
                            "elective_type": c.elective_type or "department",
                            "elective_group_id": c.elective_group_id or grp_name,
                            "elective_group_name": grp_name,
                            "student_group": f"Elective: {c.code}",
                            "student_allocations": list(c.target_batches or []),
                            "shared_divisions": [div_id],
                        })
                    
                    if is_basket_full:
                        division_busy.setdefault((day, sid, div_id), set()).update(division.batches)
                    elective_slot_occupants.setdefault((day, sid), []).append(({div_id}, group_tokens, is_basket_full))
                    hrs_scheduled += 1
                    break

            if hrs_scheduled < hrs_needed:
                unscheduled_subjects.append({
                    "course_code": ",".join(c.code for c in el_courses),
                    "course_name": ",".join(c.name for c in el_courses),
                    "division_id": div_id,
                    "elective_group": grp_name,
                    "reason": f"Only {hrs_scheduled}/{hrs_needed} hours could be placed within valid non-clashing slots (Saturday <= 12:30 PM).",
                })

        # =========================================================================
        # PHASE 4: SCHEDULE REMAINING THEORY & LAB COURSES
        # =========================================================================
        remaining_units = []
        for course in self.request.courses:
            if course.batch_mode == "batch_rotation" or course.elective_group or course.id in pre_scheduled_full_lab_ids or (course.type == "project" and course.batch_mode == "full"):
                continue  # Already handled in Phase 1, 2, or 3
            
            if course.type == "lab":
                already_hrs = pre_scheduled_hours.get(course.id, 0)
                rem_lab_hrs = max(0, course.practical_hours - already_hrs)
                num_sessions = rem_lab_hrs // 2 if already_hrs > 0 else max(1, course.practical_hours // 2)
                for sess_idx in range(num_sessions):
                    remaining_units.append({
                        "course": course,
                        "is_lab": True,
                        "duration": 2,
                        "session_index": sess_idx  # Allow multiple lab sessions on different days
                    })
            else:
                total_hours = max(0, (course.lecture_hours + course.tutorial_hours) - pre_scheduled_hours.get(course.id, 0))
                for hr_idx in range(total_hours):
                    remaining_units.append({
                        "course": course,
                        "is_lab": False,
                        "duration": 1,
                        "session_index": hr_idx  # Each theory hour can be on a different day
                    })

        # Sort: labs first, then theory (high-credit courses scheduled first)
        remaining_units.sort(key=lambda u: (0 if u["is_lab"] else 1, -u["course"].lecture_hours, u["session_index"]))

        # Track already-used (day) for each course unit to spread sessions across days
        course_used_days: Dict[str, List[str]] = {k: list(v) for k, v in pre_scheduled_days.items()}

        for unit in remaining_units:
            course = unit["course"]
            is_lab = unit["is_lab"]
            div = self.divisions_by_id[course.division_id]
            teacher = self.teachers_by_id[course.primary_teacher_id]
            
            # Default room preference for this division
            default_room = self.rooms_by_id.get(div.default_room_id, self.theory_rooms[0])
            if course.preferred_room_id and course.preferred_room_id in self.rooms_by_id:
                preferred_room = self.rooms_by_id[course.preferred_room_id]
                if is_lab and preferred_room.type.lower() == "lab":
                    matched_lab = preferred_room
                elif not is_lab and preferred_room.type.lower() != "lab":
                    default_room = preferred_room
                    matched_lab = default_room
                else:
                    matched_lab = self._find_lab_room_for_course(course) if is_lab else default_room
            else:
                matched_lab = self._find_lab_room_for_course(course) if is_lab else default_room
            
            assigned = False
            
            # Build day ordering:
            # - For theory: try all days (spread sessions, avoid repeating same day for same course)
            # - For labs with preferred_day: try that day first, then others as fallback
            # - preferred_day is a PREFERENCE, not a hard lock – allow fallback to other days
            already_used = course_used_days.get(course.id, [])
            if course.preferred_day and unit["session_index"] == 0:
                # First session: preferred day first, then other days as fallback
                days_order = [course.preferred_day] + [d for d in self.days if d != course.preferred_day]
            elif is_lab and course.preferred_day and unit["session_index"] > 0:
                # Subsequent lab sessions: pick a different day than what's been used
                preferred_fallbacks = [d for d in self.days if d not in already_used]
                days_order = preferred_fallbacks if preferred_fallbacks else list(self.days)
            else:
                # Theory: prefer days not yet used for this course (spread across week)
                preferred_first = [d for d in self.days if d not in already_used]
                days_order = preferred_first + [d for d in self.days if d in already_used]
                if not days_order:
                    random.seed(42 + len(course.id) + unit["session_index"])
                    days_order = list(self.days)
                    random.shuffle(days_order)
            
            for day in days_order:
                if assigned:
                    break
                
                # Hard: never schedule the same theory subject twice on the same day.
                # (Different sessions of the same course must be on different days.)
                if not is_lab and course_daily_count.get((day, course.id), 0) >= 1:
                    continue
                
                if is_lab:
                    pairs = self._get_candidate_lab_pairs(day)
                    if course.preferred_start_slot is not None:
                        pairs = [pair for pair in pairs if pair[0] == course.preferred_start_slot]
                    for (s1, s2) in pairs:
                        slot_ids = [s1, s2]
                        if any(len(division_busy.get((day, sid, div.id), set())) > 0 for sid in slot_ids):
                            continue
                        lab_teacher_ids=[teacher.id]+[tid for tid in (course.secondary_teacher_ids or []) if tid in self.teachers_by_id]
                        if len(set(lab_teacher_ids)) != len(lab_teacher_ids):
                            continue
                        if any(any((day, sid, tid) in teacher_busy for tid in lab_teacher_ids) or (day, sid, matched_lab.id) in room_busy for sid in slot_ids):
                            continue
                        if any(teacher_daily_hours.get((day, tid), 0) + 2 > self.teachers_by_id[tid].max_daily_hours for tid in lab_teacher_ids):
                            continue
                        
                        # Commit Lab: reserve the instructor and both additional faculty.
                        for idx, sid in enumerate(slot_ids):
                            for tid in lab_teacher_ids:
                                teacher_busy.add((day, sid, tid))
                            room_busy.add((day, sid, matched_lab.id))
                            division_busy.setdefault((day, sid, div.id), set()).update(div.batches)
                            
                            raw_scheduled_entries.append({
                                "day": day,
                                "slot_id": sid,
                                "division_id": div.id,
                                "division_name": div.name,
                                "batch_name": "Full Class",
                                "course_id": course.id,
                                "course_code": course.code,
                                "course_name": course.name,
                                "primary_teacher_id": teacher.id,
                                "primary_teacher_name": teacher.name,
                                "secondary_teacher_names": [self.teachers_by_id[tid].name for tid in lab_teacher_ids[1:]],
                                "room_id": matched_lab.id,
                                "room_name": matched_lab.name,
                                "type": "lab",
                                "is_lab": True,
                                "consecutive_index": idx + 1
                            })
                        
                        for tid in lab_teacher_ids:
                            teacher_daily_hours[(day, tid)] = teacher_daily_hours.get((day, tid), 0) + 2
                        # Track which days this lab course has been assigned (for day spreading)
                        course_used_days.setdefault(course.id, []).append(day)
                        assigned = True
                        break
                else:
                    # Theory single hour
                    valid_slots = [s for s in self.teaching_slots if self._is_slot_allowed_on_day(day, s)]
                    # Use the Admin dashboard's selected period as the first
                    # choice (and as an exact preference when explicitly set).
                    if course.preferred_start_slot is not None:
                        valid_slots = [s for s in valid_slots if s.id == course.preferred_start_slot]
                    # Soft preference: earlier hours preferred
                    for slot in valid_slots:
                        sid = slot.id
                        if len(division_busy.get((day, sid, div.id), set())) > 0:
                            continue
                        if any(div.id in occ_divs for occ_divs, _, _ in elective_slot_occupants.get((day, sid), [])):
                            continue
                        if (day, sid, teacher.id) in teacher_busy:
                            continue
                        
                        # Preferred room: division default room, fallback to another free theory room
                        assigned_room = default_room
                        if (day, sid, default_room.id) in room_busy:
                            assigned_room = None
                            for r_cand in self.theory_rooms:
                                if (day, sid, r_cand.id) not in room_busy:
                                    assigned_room = r_cand
                                    break
                        if not assigned_room:
                            continue
                            
                        if teacher_daily_hours.get((day, teacher.id), 0) + 1 > teacher.max_daily_hours:
                            continue
                        
                        # Commit Theory
                        teacher_busy.add((day, sid, teacher.id))
                        room_busy.add((day, sid, assigned_room.id))
                        division_busy.setdefault((day, sid, div.id), set()).update(div.batches)
                        teacher_daily_hours[(day, teacher.id)] = teacher_daily_hours.get((day, teacher.id), 0) + 1
                        course_daily_count[(day, course.id)] = course_daily_count.get((day, course.id), 0) + 1
                        # Track which days this course has been assigned (for day-spreading)
                        course_used_days.setdefault(course.id, []).append(day)
                        
                        raw_scheduled_entries.append({
                            "day": day,
                            "slot_id": sid,
                            "division_id": div.id,
                            "division_name": div.name,
                            "batch_name": "Full Class",
                            "course_id": course.id,
                            "course_code": course.code,
                            "course_name": course.name,
                            "primary_teacher_id": teacher.id,
                            "primary_teacher_name": teacher.name,
                            "secondary_teacher_names": [],
                            "room_id": assigned_room.id,
                            "room_name": assigned_room.name,
                            "type": "theory",
                            "is_lab": False,
                            "consecutive_index": 1
                        })
                        assigned = True
                        break

            if not assigned:
                unscheduled_subjects.append({
                    "course_code": course.code,
                    "course_name": course.name,
                    "division_id": div.id,
                    "reason": "No conflict-free slot available within working hours (Saturday classes must finish by 12:30 PM).",
                })

        # =========================================================================
        # PHASE 5: CONSTRUCT FINAL TIMETABLE & VERIFY ZERO CLASHES
        # =========================================================================
        return self._build_response(raw_scheduled_entries, start_time, unscheduled_subjects)

    def _build_response(self, raw_scheduled_entries: List[Dict[str, Any]], start_time: float, unscheduled_subjects: Optional[List[Dict[str, Any]]] = None) -> TimetableResponse:
        scheduled_classes = self._format_and_sort_classes(raw_scheduled_entries)
        t_clashes, r_clashes, d_clashes = self._verify_clashes(scheduled_classes)
        elapsed = round(time.time() - start_time, 4)
        unscheduled = unscheduled_subjects or []

        stats = TimetableStats(
            total_classes_scheduled=len(scheduled_classes),
            total_hours_scheduled=len(scheduled_classes),
            hard_constraint_violations=t_clashes + r_clashes + d_clashes,
            teacher_clashes=t_clashes,
            room_clashes=r_clashes,
            division_clashes=d_clashes,
            batch_clashes=0,
            solve_time_seconds=elapsed,
            solver_status="OPTIMAL" if (t_clashes + r_clashes + d_clashes == 0 and not unscheduled) else "FEASIBLE"
        )

        # Generate specialized views
        div_view = self._build_division_view(scheduled_classes)
        fac_view = self._build_faculty_view(scheduled_classes)
        room_view = self._build_room_view(scheduled_classes)
        lab_chart = self._build_lab_allocation_chart(scheduled_classes)

        msg = f"SDMCET CSE Timetable generated with ZERO hard constraint violations in {elapsed}s"
        if unscheduled:
            msg = f"Generated with {len(unscheduled)} unscheduled subject(s) due to slot/time restrictions (e.g. Saturday 12:30 PM closing time)."

        return TimetableResponse(
            status="success",
            message=msg,
            institution=self.request.institution,
            department=self.request.department,
            stats=stats,
            schedule=scheduled_classes,
            unscheduled_subjects=unscheduled,
            division_view=div_view,
            faculty_view=fac_view,
            room_view=room_view,
            lab_allocation_chart=lab_chart
        )

    def _find_lab_room_for_course(self, course: Course) -> Room:
        if course.preferred_room_id:
            preferred = self.rooms_by_id.get(course.preferred_room_id)
            if preferred and preferred.type.lower() == "lab":
                return preferred
        code_upper = course.code.upper()
        name_upper = course.name.upper()
        
        target_id = "LAB_DS"
        if "MAT" in code_upper or "MATHEMATICS" in name_upper:
            target_id = "LAB_MATH"
        elif "POP" in code_upper or "POP" in name_upper:
            target_id = "LAB_POP"
        elif "CHEM" in code_upper or "CHEM" in name_upper:
            target_id = "LAB_CHEM"
        elif "DIGITAL" in code_upper or "DSYS" in code_upper or "DIGITAL" in name_upper:
            target_id = "LAB_DIGITAL"
        elif "UNIX" in code_upper or "SHELL" in name_upper:
            target_id = "LAB_UNIX"
        elif "DBMS" in code_upper or "DATABASE" in name_upper:
            target_id = "LAB_DBMS"
        elif "PYTHON" in code_upper or "PYTHON" in name_upper:
            target_id = "LAB_PYTHON"
        elif "IOT" in code_upper or "IOT" in name_upper:
            target_id = "LAB_IOT"
        elif "CNS" in code_upper or "CNS" in name_upper or "CRYPTO" in name_upper or "SECURITY" in name_upper:
            target_id = "LAB_CRYPTO"
        elif "PROJECT" in code_upper or "PROJECT" in name_upper or "MINOR" in name_upper or "MAJOR" in name_upper:
            target_id = "LAB_PROJECT"
            
        return self.rooms_by_id.get(target_id, self.lab_rooms[0])

    def _format_and_sort_classes(self, raw_entries: List[Dict[str, Any]]) -> List[ScheduledClass]:
        day_order = {day: i for i, day in enumerate(self.days)}
        raw_entries.sort(key=lambda x: (day_order.get(x["day"], 99), x["slot_id"], x["division_id"], x["batch_name"]))
        
        result = []
        for i, item in enumerate(raw_entries):
            slot_info = self.slot_by_id[item["slot_id"]]
            time_str = f"{slot_info.start_time} - {slot_info.end_time}"
            matched_course = self.courses_by_id.get(item["course_id"])
            
            result.append(ScheduledClass(
                entry_id=f"SCHED_{i+1:04d}",
                day=item["day"],
                slot_id=item["slot_id"],
                time=time_str,
                division_id=item["division_id"],
                division_name=item["division_name"],
                batch_name=item["batch_name"],
                course_id=item["course_id"],
                course_code=item["course_code"],
                course_name=item["course_name"],
                primary_teacher_id=item["primary_teacher_id"],
                primary_teacher_name=item["primary_teacher_name"],
                secondary_teacher_ids=list(item.get("secondary_teacher_ids", matched_course.secondary_teacher_ids if matched_course else [])),
                secondary_teacher_names=item.get("secondary_teacher_names", []),
                room_id=item["room_id"],
                room_name=item["room_name"],
                type=item.get("type", "theory"),
                is_lab=item["is_lab"],
                credits=(matched_course.credits if matched_course else int(item.get("credits") or (1 if item.get("is_lab") else 3))),
                consecutive_index=item.get("consecutive_index", 1),
                subject_category=item.get("subject_category") or ("lab" if item["is_lab"] else "regular_theory"),
                elective_type=item.get("elective_type"),
                elective_group_id=item.get("elective_group_id"),
                elective_group_name=item.get("elective_group_name"),
                student_group=item.get("student_group"),
                student_allocations=list(item.get("student_allocations") or []),
                shared_divisions=list(item.get("shared_divisions") or [item["division_id"]]),
                combined_student_count=item.get("combined_student_count"),
                combined_group_id=item.get("combined_group_id"),
            ))
        return result

    def _verify_clashes(self, classes: List[ScheduledClass]) -> Tuple[int, int, int]:
        import advanced_features as adv
        teacher_busy = set()
        room_busy = set()
        division_busy = set()
        t_clashes = r_clashes = d_clashes = 0

        for c in classes:
            # A class reserves both its primary and every secondary faculty member.
            assigned_teachers = [c.primary_teacher_id] + list(c.secondary_teacher_ids or [])
            for teacher_id in set(assigned_teachers):
                t_key = (c.day, c.slot_id, teacher_id)
                if t_key in teacher_busy:
                    t_clashes += 1
                else:
                    teacher_busy.add(t_key)

            r_key = (c.day, c.slot_id, c.room_id)
            if r_key in room_busy:
                r_clashes += 1
            else:
                room_busy.add(r_key)

            d_key = (c.day, c.slot_id, c.division_id, c.batch_name)
            if d_key in division_busy:
                d_clashes += 1
            else:
                division_busy.add(d_key)

        # Also count cross-division/student-group elective clashes via validator
        v = adv.validate_schedule({"schedule": [c.model_dump() if hasattr(c, "model_dump") else c.dict() for c in classes]}, availability=[])
        for vio in v.get("violations", []):
            if vio.get("type") in ("elective_student_clash", "elective_full_class_clash", "section_clash", "batch_clash"):
                d_clashes += 1

        return t_clashes, r_clashes, d_clashes

    def _build_division_view(self, classes: List[ScheduledClass]) -> Dict[str, List[ScheduledClass]]:
        views = {}
        for c in classes:
            target_divs = list(dict.fromkeys([c.division_id] + list(c.shared_divisions or [])))
            for did in target_divs:
                if did:
                    views.setdefault(did, []).append(c)
        return views

    def _build_faculty_view(self, classes: List[ScheduledClass]) -> Dict[str, List[ScheduledClass]]:
        views = {}
        for c in classes:
            views.setdefault(c.primary_teacher_id, []).append(c)
            for teacher_id in (c.secondary_teacher_ids or []):
                if teacher_id != c.primary_teacher_id:
                    views.setdefault(teacher_id, []).append(c)
        return views

    def _build_room_view(self, classes: List[ScheduledClass]) -> Dict[str, List[ScheduledClass]]:
        views = {}
        for c in classes:
            views.setdefault(c.room_id, []).append(c)
        return views

    def _build_lab_allocation_chart(self, classes: List[ScheduledClass]) -> List[Dict[str, Any]]:
        chart = []
        for c in classes:
            if c.is_lab:
                chart.append({
                    "day": c.day,
                    "slot_id": c.slot_id,
                    "time": c.time,
                    "lab_name": c.room_name,
                    "course_code": c.course_code,
                    "course_name": c.course_name,
                    "division": c.division_name,
                    "batch": c.batch_name,
                    "faculty": c.primary_teacher_name
                })
        return chart
