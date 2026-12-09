"""
Complete 13-Scenario Verification Suite (Section 8: TEST 1 – TEST 13)
Tests the real CampusFlow SDMCET backend, SQLite persistence, solver, global clash engine,
AI lab additional faculty recommender, Chemistry lab filtering, Room CRUD & validation,
Combined Div A + Div B electives, and Lab Course Instructor display + PDF output.
"""

import os
import tempfile
from fastapi import HTTPException

import advanced_features as adv
import clash_engine as ce
import main as api
from pdf_export import build_official_sdmcet_pdf
from sdmcet_data import get_sdmcet_cse_data
from solver import SDMCETTimetableCSPSolver


def _setup_isolated_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    old_db = adv.DB_PATH
    old_tt = api.LATEST_TIMETABLE
    old_req = api.LATEST_REQUEST_DATA
    adv.DB_PATH = path
    api.LATEST_TIMETABLE = None
    api.LATEST_REQUEST_DATA = None
    return path, old_db, old_tt, old_req


def _teardown_isolated_db(path, old_db, old_tt, old_req):
    adv.DB_PATH = old_db
    api.LATEST_TIMETABLE = old_tt
    api.LATEST_REQUEST_DATA = old_req
    if os.path.exists(path):
        os.remove(path)


def test_1_faculty_busy_in_sem5_rejected_in_other_sem_lab():
    state = _setup_isolated_db()
    try:
        # Dr. Nita G Kulkarni (T_NGK) teaches SEM V Div A on Monday 09:00 AM - 10:00 AM (slot 2)
        adv.save_day_assignments("Monday", [{
            "id": "T1_NGK_SEM5",
            "day": "Monday",
            "semester": 5,
            "division_id": "SEM5_DIV_A",
            "division_name": "SEM V - Div A",
            "session_type": "theory",
            "subject_category": "regular_theory",
            "batch_name": "Full Class",
            "subject_code": "22UCSE521",
            "subject_name": "Internet of Things",
            "primary_teacher_id": "T_NGK",
            "primary_teacher_name": "Dr. Nita G Kulkarni",
            "secondary_teacher_ids": [],
            "room_id": "HALL_20",
            "room_name": "Hall No. 20",
            "start_slot": 2,
            "slot_ids": [2],
            "start_time": "09:00 AM",
            "end_time": "10:00 AM",
            "credits": 4,
            "duration_hours": 1,
        }])

        # Attempt to assign T_NGK as Additional Faculty 1 for SEM III lab on Monday 08:00 AM - 10:00 AM (slots 1, 2)
        data = api._get_merged_data()
        sem3_lab = next(c for c in data.courses if c.id == "S3A_DSLAB")
        free_recs = ce.recommend_lab_additional_faculty(
            data, "Monday", [1, 2], course_id=sem3_lab.id, primary_teacher_id="T_IU"
        )
        assert free_recs["recommended_priority_1"]["teacher_id"] != "T_NGK"
        assert free_recs["recommended_priority_2"]["teacher_id"] != "T_NGK"
        assert any(u["teacher_id"] == "T_NGK" and "22UCSE521" in u["unavailable_reason"] for u in free_recs["unavailable_or_ineligible"])

        raised = False
        try:
            api.create_laboratory_assignment({
                "division_id": "SEM3_DIV_A",
                "batch_name": "A1",
                "course_id": sem3_lab.id,
                "room_id": "LAB_DS",
                "day": "Monday",
                "slot_id": 1,
                "duration_hours": 2,
                "primary_teacher_id": "T_IU",
                "additional_teacher_1_id": "T_NGK",
                "additional_teacher_2_id": free_recs["recommended_priority_1"]["teacher_id"],
            })
        except HTTPException as exc:
            raised = True
            assert exc.status_code == 409
            assert "Nita" in str(exc.detail) or "clash" in str(exc.detail).lower()
        assert raised, "TEST 1 failed: T_NGK teaching SEM V 09:00-10:00 was not rejected as lab co-faculty!"
        print("[PASS] TEST 1: Busy SEM V faculty rejected as additional lab faculty in another semester")
    finally:
        _teardown_isolated_db(*state)


def test_2_three_hour_lab_partial_interval_conflict_rejected():
    state = _setup_isolated_db()
    try:
        # Prof. Rashmi Patil (T_RPAT) has a regular class from 11:00 AM to 12:00 PM on Tuesday
        adv.save_day_assignments("Tuesday", [{
            "id": "T2_RPAT_11_12",
            "day": "Tuesday",
            "semester": 5,
            "division_id": "SEM5_DIV_B",
            "division_name": "SEM V - Div B",
            "session_type": "theory",
            "subject_category": "regular_theory",
            "batch_name": "Full Class",
            "subject_code": "22UCSC501",
            "subject_name": "Database Management Systems",
            "primary_teacher_id": "T_RPAT",
            "primary_teacher_name": "Prof. Rashmi Patil",
            "secondary_teacher_ids": [],
            "room_id": "HALL_22",
            "room_name": "Hall No. 22",
            "start_slot": 4,
            "slot_ids": [4, 5],
            "start_time": "11:00 AM",
            "end_time": "12:00 PM",
            "credits": 4,
            "duration_hours": 1,
        }])

        data = api._get_merged_data()
        sem5_lab = next(c for c in data.courses if c.id == "S5A_PYTHONLAB")
        # Lab runs 09:00 AM to 12:00 PM (3 continuous hours)
        rec = ce.recommend_lab_additional_faculty(
            data,
            "Tuesday",
            [2, 3, 4],
            course_id=sem5_lab.id,
            primary_teacher_id="T_IU",
            start_time="09:00 AM",
            end_time="12:00 PM",
        )
        rpat_unav = [u for u in rec["unavailable_or_ineligible"] if u["teacher_id"] == "T_RPAT"]
        assert rpat_unav and "11:00 AM" in rpat_unav[0]["unavailable_reason"], f"Expected 11:00 AM interval clash, got {rpat_unav}"

        raised = False
        try:
            api.create_laboratory_assignment({
                "division_id": "SEM5_DIV_A",
                "batch_name": "A1",
                "course_id": sem5_lab.id,
                "room_id": "LAB_PYTHON",
                "day": "Tuesday",
                "slot_id": 2,
                "duration_hours": 3,
                "start_time": "09:00 AM",
                "end_time": "12:00 PM",
                "primary_teacher_id": "T_IU",
                "additional_teacher_1_id": "T_RPAT",
                "additional_teacher_2_id": rec["recommended_priority_1"]["teacher_id"],
            })
        except HTTPException as exc:
            raised = True
            assert exc.status_code == 409
            assert "Rashmi" in str(exc.detail) or "11:00 AM" in str(exc.detail)
        assert raised, "TEST 2 failed: 09:00-12:00 lab accepted faculty busy at 11:00-12:00!"
        print("[PASS] TEST 2: 3-hour lab (09:00 AM-12:00 PM) rejects faculty busy at 11:00 AM-12:00 PM")
    finally:
        _teardown_isolated_db(*state)


def test_3_ai_recommendations_priority_labels_and_reasons():
    state = _setup_isolated_db()
    try:
        res = api.laboratory_faculty_recommendations(
            day="Wednesday",
            slot_id=8,
            duration_hours=2,
            course_id="S5A_PYTHONLAB",
            division_id="SEM5_DIV_A",
            primary_teacher_id="T_IU",
        )
        assert res["valid"] is True
        p1 = res["recommended_priority_1"]
        p2 = res["recommended_priority_2"]
        assert p1 and p2
        assert p1["priority_label"] == "AI RECOMMENDED – PRIORITY 1"
        assert p2["priority_label"] == "AI RECOMMENDED – PRIORITY 2"
        assert p1["teacher_id"] != p2["teacher_id"]
        assert p1["teacher_id"] != "T_IU" and p2["teacher_id"] != "T_IU"
        assert p1["eligible"] and p1["available"]
        assert p2["eligible"] and p2["available"]
        assert len(p1["reasons"]) >= 2 and len(p2["reasons"]) >= 2
        assert "history_status" in res and "missing_historical_data" in res["history_status"]
        print(f"[PASS] TEST 3: AI P1={p1['faculty']} & P2={p2['faculty']} with priority labels and reasons")
    finally:
        _teardown_isolated_db(*state)


def test_4_chemistry_lab_chemistry_faculty_only():
    state = _setup_isolated_db()
    try:
        res = api.laboratory_faculty_recommendations(
            day="Thursday",
            slot_id=4,
            duration_hours=2,
            course_id="S1A_CHEMLAB",
            division_id="SEM1_DIV_A",
            subject_code="26UCHECS12",
            subject_name="Chemistry for CS Stream Laboratory",
            primary_teacher_id="T_CHEM_A",
        )
        assert res["valid"] is True
        p1 = res["recommended_priority_1"]
        p2 = res["recommended_priority_2"]
        assert p1["department"].lower() == "chemistry"
        assert p2["department"].lower() == "chemistry"
        for cand in res["all_eligible_available"]:
            assert cand["department"].lower() == "chemistry", f"Non-Chemistry faculty leaked: {cand}"
        cse_in_inelig = [u for u in res["unavailable_or_ineligible"] if u["department"] == "CSE"]
        assert cse_in_inelig and all(not u["eligible"] for u in cse_in_inelig)

        # Reject saving Chemistry lab with CSE faculty
        raised = False
        try:
            api.create_laboratory_assignment({
                "division_id": "SEM1_DIV_A",
                "batch_name": "A1",
                "course_id": "S1A_CHEMLAB",
                "room_id": "LAB_CHEM",
                "day": "Thursday",
                "slot_id": 4,
                "duration_hours": 2,
                "primary_teacher_id": "T_CHEM_A",
                "additional_teacher_1_id": "T_SDP",
                "additional_teacher_2_id": p1["teacher_id"],
            })
        except HTTPException as exc:
            raised = True
            assert exc.status_code == 409
            assert "not eligible" in str(exc.detail).lower()
        assert raised, "TEST 4 failed: CSE faculty allowed on Chemistry Lab!"

        # Allow saving Chemistry lab with valid Chemistry recommendations
        saved = api.create_laboratory_assignment({
            "division_id": "SEM1_DIV_A",
            "batch_name": "A1",
            "course_id": "S1A_CHEMLAB",
            "room_id": "LAB_CHEM",
            "day": "Thursday",
            "slot_id": 4,
            "duration_hours": 2,
            "primary_teacher_id": "T_CHEM_A",
            "additional_teacher_1_id": p1["teacher_id"],
            "additional_teacher_2_id": p2["teacher_id"],
        })
        assert saved["valid"] is True
        print(f"[PASS] TEST 4: Chemistry Lab filtered strictly to Chemistry faculty (P1={p1['faculty']}, P2={p2['faculty']})")
    finally:
        _teardown_isolated_db(*state)


def test_5_room_management_add_edit_toggle_delete():
    state = _setup_isolated_db()
    try:
        created = api.create_room({
            "id": "HALL_25_TEST",
            "name": "Hall No. 25",
            "type": "classroom",
            "capacity": 85,
            "department": "CSE",
            "facilities": "Smart Board, 85 Seats",
            "active": True,
        })
        assert created["room"]["id"] == "HALL_25_TEST"

        # Appears in /api/admin/rooms and merged dataset /api/sdmcet/data
        admin_rooms = api.list_all_rooms(include_inactive=True)
        assert any(r["id"] == "HALL_25_TEST" and r["capacity"] == 85 for r in admin_rooms)
        merged = api.get_sdmcet_full_data()
        assert any(r.id == "HALL_25_TEST" and r.active is True for r in merged.rooms)

        # Edit capacity
        updated = api.update_room("HALL_25_TEST", {
            "name": "Hall No. 25 (Auditorium)",
            "type": "classroom",
            "capacity": 95,
            "department": "CSE",
            "facilities": "Projector + Audio",
            "active": True,
        })
        assert updated["room"]["capacity"] == 95

        # Deactivate blocks scheduling
        api.toggle_room_status("HALL_25_TEST", {"active": False})
        deact_err = False
        try:
            api.save_single_day_assignments("Friday", {"assignments": [{
                "division_id": "SEM5_DIV_A",
                "session_type": "theory",
                "subject_name": "Software Engineering",
                "subject_code": "22UCSC500",
                "primary_teacher_id": "T_SDP",
                "room_id": "HALL_25_TEST",
                "start_slot": 1,
            }]})
        except HTTPException as exc:
            deact_err = True
            assert exc.status_code == 422
            assert "inactive" in str(exc.detail).lower()
        assert deact_err, "Inactive room should not be schedulable!"

        # Reactivate and delete unassigned room cleanly
        api.toggle_room_status("HALL_25_TEST", {"active": True})
        deleted = api.delete_room("HALL_25_TEST")
        assert deleted["status"] == "deleted" and deleted["id"] == "HALL_25_TEST"
        assert all(r["id"] != "HALL_25_TEST" for r in api.list_all_rooms(include_inactive=True))
        print("[PASS] TEST 5: Room CRUD (Add/Edit/Activate/Deactivate/Delete) persisted in DB and exposed to timetable data")
    finally:
        _teardown_isolated_db(*state)


def test_6_double_booked_room_rejected():
    state = _setup_isolated_db()
    try:
        api.save_single_day_assignments("Monday", {"assignments": [
            {
                "id": "R1",
                "division_id": "SEM5_DIV_A",
                "session_type": "theory",
                "subject_name": "Computer Networks",
                "subject_code": "22UCSC502",
                "primary_teacher_id": "T_SSV",
                "room_id": "HALL_20",
                "start_slot": 1,
            },
            {
                "id": "R2",
                "division_id": "SEM3_DIV_A",
                "session_type": "theory",
                "subject_name": "Operating Systems",
                "subject_code": "22UCSC302",
                "primary_teacher_id": "T_BV",
                "room_id": "HALL_20",
                "start_slot": 1,
            },
        ]})
        assert False, "TEST 6 failed: Double-booked room HALL_20 should have been rejected!"
    except HTTPException as exc:
        assert exc.status_code == 409
        assert "room" in str(exc.detail).lower() or "hall no. 20" in str(exc.detail).lower()
        print("[PASS] TEST 6: Second class assigned to already-booked room rejected")
    finally:
        _teardown_isolated_db(*state)


def test_7_undersized_room_rejected():
    state = _setup_isolated_db()
    try:
        api.create_room({
            "id": "HALL_SMALL_30",
            "name": "Tutorial Room 30",
            "type": "classroom",
            "capacity": 30,
            "active": True,
        })
        raised = False
        try:
            api.create_elective_group({
                "group_name": "IoT Combined Group",
                "elective_type": "department_elective",
                "semester": 5,
                "division_id": "SEM5_DIV_A",
                "shared_divisions": ["SEM5_DIV_A", "SEM5_DIV_B"],
                "division_counts": {"SEM5_DIV_A": 25, "SEM5_DIV_B": 20},
                "combined_student_count": 45,
                "subject_code": "22UCSE521",
                "subject_name": "Internet of Things",
                "student_group": "IoT (Div A + Div B)",
                "teacher_id": "T_NGK",
                "room_id": "HALL_SMALL_30",
                "day": "Monday",
                "start_slot": 2,
                "strict": True,
            })
        except HTTPException as exc:
            raised = True
            assert exc.status_code in (409, 422)
            assert "capacity" in str(exc.detail).lower()
        assert raised, "TEST 7 failed: 30-seat room accepted 45 combined elective students!"
        print("[PASS] TEST 7: Room with insufficient capacity (30 < 45 students) rejected")
    finally:
        _teardown_isolated_db(*state)


def test_8_and_9_combined_div_a_div_b_elective_iot():
    state = _setup_isolated_db()
    try:
        res = api.create_elective_group({
            "group_name": "IoT Combined Group",
            "elective_type": "department_elective",
            "semester": 5,
            "division_id": "SEM5_DIV_A",
            "shared_divisions": ["SEM5_DIV_A", "SEM5_DIV_B"],
            "division_counts": {"SEM5_DIV_A": 25, "SEM5_DIV_B": 20},
            "subject_code": "22UCSE521",
            "subject_name": "Internet of Things",
            "student_group": "Div A + Div B",
            "teacher_id": "T_NGK",
            "room_id": "HALL_20",  # capacity 75 >= 45
            "day": "Monday",
            "start_slot": 2,
            "strict": True,
        })
        assert res["valid"] is True
        g = res["group"]
        assert g["combined_student_count"] == 45
        assert set(g["shared_divisions"]) == {"SEM5_DIV_A", "SEM5_DIV_B"}
        assert g.get("combined_group_id")

        # Validate globally: zero self-clash, zero room clash, single faculty workload count
        audit = api.global_clash_analysis()
        assert audit["valid"] is True and audit["hard_clash_count"] == 0, f"Unexpected clash in combined elective: {audit}"

        # Rebuild/generate views and verify NO duplicate entry in faculty_view, while projected to both Div A & Div B
        api.generate_sdmcet_official_timetable()
        f_view = api.get_faculty_timetable("T_NGK")
        mon_slot2 = [r for r in f_view if r.day == "Monday" and r.slot_id == 2 and r.course_code == "22UCSE521"]
        assert len(mon_slot2) == 1, f"Combined elective double-counted in faculty view: {mon_slot2}"

        div_a = api.get_division_timetable("SEM5_DIV_A")
        div_b = api.get_division_timetable("SEM5_DIV_B")
        assert any(r.course_code == "22UCSE521" and r.day == "Monday" and r.slot_id == 2 and r.combined_student_count == 45 for r in div_a)
        assert any(r.course_code == "22UCSE521" and r.day == "Monday" and r.slot_id == 2 and r.combined_student_count == 45 for r in div_b)
        print("[PASS] TEST 8 & TEST 9: Combined Div A + Div B IoT elective creates 1 room/1 faculty/45-student group with 0 false clashes")
    finally:
        _teardown_isolated_db(*state)


def test_10_unrelated_class_on_combined_elective_students_detected():
    state = _setup_isolated_db()
    try:
        api.create_elective_group({
            "group_name": "IoT Combined Group",
            "elective_type": "department_elective",
            "semester": 5,
            "division_id": "SEM5_DIV_A",
            "shared_divisions": ["SEM5_DIV_A", "SEM5_DIV_B"],
            "division_counts": {"SEM5_DIV_A": 25, "SEM5_DIV_B": 20},
            "subject_code": "22UCSE521",
            "subject_name": "Internet of Things",
            "student_group": "Div A + Div B",
            "teacher_id": "T_NGK",
            "room_id": "HALL_20",
            "day": "Monday",
            "start_slot": 2,
            "strict": True,
        })

        # Unrelated regular class for SEM5_DIV_B at same Monday slot 2 (different teacher & different room)
        raised = False
        try:
            api.save_single_day_assignments("Monday", {"assignments": [{
                "division_id": "SEM5_DIV_B",
                "session_type": "theory",
                "subject_name": "Computer Networks",
                "subject_code": "22UCSC502",
                "primary_teacher_id": "T_SSV",
                "room_id": "HALL_22",
                "start_slot": 2,
            }]})
        except HTTPException as exc:
            raised = True
            assert exc.status_code == 409
            assert "elective" in str(exc.detail).lower() or "student" in str(exc.detail).lower() or "div b" in str(exc.detail).lower()
        assert raised, "TEST 10 failed: Unrelated class for Div B students during combined IoT elective was not caught!"
        print("[PASS] TEST 10: Unrelated class overlapping combined elective students detects genuine student/division clash")
    finally:
        _teardown_isolated_db(*state)


def test_11_pdf_and_timetable_display_only_main_instructor_for_labs():
    state = _setup_isolated_db()
    try:
        api.create_laboratory_assignment({
            "division_id": "SEM5_DIV_A",
            "batch_name": "A1",
            "course_id": "S5A_PYTHONLAB",
            "room_id": "LAB_PYTHON",
            "day": "Wednesday",
            "slot_id": 8,
            "duration_hours": 2,
            "primary_teacher_id": "T_IU",
            "additional_teacher_1_id": "T_RGS",
            "additional_teacher_2_id": "T_CC",
        })
        saved_labs = adv.list_lab_assignments()
        assert len(saved_labs) == 1
        assert saved_labs[0]["secondary_teacher_ids"] == ["T_RGS", "T_CC"]

        data = api._get_merged_data()
        # Generate full schedule and export official PDF
        solver = SDMCETTimetableCSPSolver(data)
        res = solver.solve()
        assert res.stats.hard_constraint_violations == 0

        payload = res.model_dump() if hasattr(res, "model_dump") else res.dict()
        # Verify internal secondary_teacher_ids are preserved on lab entries (workload engine counts them)
        lab_entries = [e for e in payload["division_view"]["SEM5_DIV_A"] if e["course_code"] == "22UCSL503"]
        assert lab_entries and all(len(e.get("secondary_teacher_ids") or []) == 2 for e in lab_entries)

        # Verify PDF draws ONLY main instructor on lab row while co-faculty remain internal
        pdf_bytes = build_official_sdmcet_pdf(payload, data, "SEM5_DIV_A")
        assert pdf_bytes.startswith(b"%PDF") and len(pdf_bytes) > 2000
        import re as _re, zlib as _zlib
        chunks = [pdf_bytes.decode("latin-1", errors="ignore")]
        for strm in _re.findall(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, _re.S):
            try:
                chunks.append(_zlib.decompress(strm).decode("latin-1", errors="ignore"))
            except Exception:
                chunks.append(strm.decode("latin-1", errors="ignore"))
        pdf_text = "\n".join(chunks)
        assert "Prof. Indira Umarji" in pdf_text, "Main Course Instructor missing from PDF stream"
        assert "Prof. Indira Umarji /" not in pdf_text and "/ Dr. Raghavendra" not in pdf_text and "/ Prof. Chaitali" not in pdf_text, (
            "Additional lab faculty leaked into PDF Course Instructor cell!"
        )
        print("[PASS] TEST 11: Generated PDF Course Details displays ONLY Main Course Instructor for labs while preserving internal co-faculty")
    finally:
        _teardown_isolated_db(*state)


def test_12_dynamic_recalculation_when_timetable_changes():
    state = _setup_isolated_db()
    try:
        # Before change: find Priority 1 for Wednesday 2:30-4:30 PM
        before = api.laboratory_faculty_recommendations(
            day="Wednesday",
            slot_id=8,
            duration_hours=2,
            course_id="S5A_PYTHONLAB",
            division_id="SEM5_DIV_A",
            primary_teacher_id="T_IU",
        )
        first_p1 = before["recommended_priority_1"]["teacher_id"]
        assert before["valid"]

        # Assign first_p1 to a Wednesday slot 8 regular class in SEM III Div A
        api.save_single_day_assignments("Wednesday", {"assignments": [{
            "division_id": "SEM3_DIV_A",
            "session_type": "theory",
            "subject_name": "Computer Organization",
            "subject_code": "22UCSC302",
            "primary_teacher_id": first_p1,
            "room_id": "HALL_18",
            "start_slot": 8,
        }]})

        # After change: recommendation must immediately exclude first_p1 from available and move them to unavailable with exact reason
        after = api.laboratory_faculty_recommendations(
            day="Wednesday",
            slot_id=8,
            duration_hours=2,
            course_id="S5A_PYTHONLAB",
            division_id="SEM5_DIV_A",
            primary_teacher_id="T_IU",
        )
        assert after["recommended_priority_1"]["teacher_id"] != first_p1
        assert after["recommended_priority_2"]["teacher_id"] != first_p1
        assert any(
            u["teacher_id"] == first_p1 and "22UCSC302" in u["unavailable_reason"]
            for u in after["unavailable_or_ineligible"]
        )
        print(f"[PASS] TEST 12: Dynamic recalculation replaced newly busy {before['recommended_priority_1']['faculty']} with {after['recommended_priority_1']['faculty']}")
    finally:
        _teardown_isolated_db(*state)


def test_13_full_monday_to_saturday_global_validation():
    state = _setup_isolated_db()
    try:
        resp = api.generate_timetable(api.TimetableRequest(**get_sdmcet_cse_data().model_dump()))
        assert resp.stats.hard_constraint_violations == 0
        assert resp.stats.teacher_clashes == 0
        assert resp.stats.room_clashes == 0
        assert resp.stats.division_clashes == 0
        assert resp.stats.batch_clashes == 0

        # Saturday end-time <= 12:30 PM check across all generated classes
        for c in resp.schedule:
            if c.day == "Saturday":
                assert c.slot_id <= 5, f"Saturday overflow past 12:30 PM: {c}"

        audit = api.global_clash_analysis()
        assert audit["valid"] is True and audit["hard_clash_count"] == 0

        # Verify all 4 semesters (I, III, V, VII) scheduled across Mon-Sat
        div_sem = {d.id: d.semester for d in get_sdmcet_cse_data().divisions}
        sems_present = {div_sem[c.division_id] for c in resp.schedule if c.division_id in div_sem}
        assert sems_present == {1, 3, 5, 7}, f"Missing semesters: {sems_present}"
        print(f"[PASS] TEST 13: Complete Mon-Sat timetable generated & validated ({len(resp.schedule)} sessions, 0 global clashes)")
    finally:
        _teardown_isolated_db(*state)


def test_14_combined_daywise_consolidation_and_genuine_clashes():
    state = _setup_isolated_db()
    try:
        # 1. Exact validation example:
        # IoT (22UCSE521), G2, Sem V, Div A + Div B (25 + 25 = 50), Dr. Nita G Kulkarni, Hall No. 20 (Cap 75), Mon 9-10 AM
        # Submit both matching Div A and Div B rows to day-assignments and verify auto-consolidation into 1 shared entry
        saved = api.save_single_day_assignments("Monday", {"assignments": [
            {
                "id": "MON_IOT_A",
                "semester": 5,
                "division_id": "SEM5_DIV_A",
                "session_type": "department_elective",
                "subject_name": "Internet of Things",
                "subject_code": "22UCSE521",
                "elective_group_name": "G2",
                "student_group": "G2",
                "student_allocations": ["2SD23CS001", "SEM5_DIV_A:G2"],
                "division_counts": {"SEM5_DIV_A": 25},
                "primary_teacher_id": "T_NGK",
                "room_id": "HALL_20",
                "start_slot": 2,
            },
            {
                "id": "MON_IOT_B",
                "semester": 5,
                "division_id": "SEM5_DIV_B",
                "session_type": "department_elective",
                "subject_name": "Internet of Things",
                "subject_code": "22UCSE521",
                "elective_group_name": "G2",
                "student_group": "G2",
                "student_allocations": ["2SD23CS050", "SEM5_DIV_B:G2"],
                "division_counts": {"SEM5_DIV_B": 25},
                "primary_teacher_id": "T_NGK",
                "room_id": "HALL_20",
                "start_slot": 2,
            },
        ]})
        mon_rows = saved["days"]["Monday"]
        assert len(mon_rows) == 1, f"Expected 1 consolidated combined entry, got {len(mon_rows)}: {mon_rows}"
        entry = mon_rows[0]
        assert entry["shared_divisions"] == ["SEM5_DIV_A", "SEM5_DIV_B"]
        assert entry["combined_student_count"] == 50
        assert entry.get("combined_group_id")

        # Visible in both Div A & Div B, and once in Faculty view
        api.generate_sdmcet_official_timetable()
        div_a = api.get_division_timetable("SEM5_DIV_A")
        div_b = api.get_division_timetable("SEM5_DIV_B")
        fac_ngk = api.get_faculty_timetable("T_NGK")
        assert any(r.course_code == "22UCSE521" and r.day == "Monday" and r.slot_id == 2 and r.combined_student_count == 50 for r in div_a)
        assert any(r.course_code == "22UCSE521" and r.day == "Monday" and r.slot_id == 2 and r.combined_student_count == 50 for r in div_b)
        assert len([r for r in fac_ngk if r.day == "Monday" and r.slot_id == 2 and r.course_code == "22UCSE521"]) == 1

        # 2. Genuine faculty clash (different class at Mon 9-10 AM with T_NGK) MUST fail
        for bad_name, bad_row in [
            ("faculty_different_class", {
                "division_id": "SEM3_DIV_A", "session_type": "theory", "subject_name": "Operating Systems",
                "subject_code": "22UCSC302", "primary_teacher_id": "T_NGK", "room_id": "HALL_18", "start_slot": 2,
            }),
            ("room_clash", {
                "division_id": "SEM3_DIV_A", "session_type": "theory", "subject_name": "Operating Systems",
                "subject_code": "22UCSC302", "primary_teacher_id": "T_BV", "room_id": "HALL_20", "start_slot": 2,
            }),
            ("student_overlap_diff_elective", {
                "division_id": "SEM5_DIV_A", "session_type": "department_elective", "subject_name": "Digital Image Processing",
                "subject_code": "22UCSE523", "elective_group_name": "G1", "student_group": "G1",
                "student_allocations": ["2SD23CS001"], "primary_teacher_id": "T_SHN", "room_id": "HALL_19", "start_slot": 2,
            }),
        ]:
            raised = False
            try:
                api.save_single_day_assignments("Monday", {"assignments": [entry, bad_row]})
            except HTTPException as exc:
                raised = True
                assert exc.status_code == 409
            assert raised, f"Genuine clash check '{bad_name}' was not caught!"

        # 3. Delete combined entry removes it from BOTH Div A & Div B
        api.delete_single_day_assignment("Monday", entry["id"])
        assert len(adv.list_day_assignments("Monday")) == 0
        print("[PASS] TEST 14: Combined Day-wise Div A+B consolidation (50 students, 1 entry) + genuine faculty/room/student clashes verified")
    finally:
        _teardown_isolated_db(*state)


if __name__ == "__main__":
    test_1_faculty_busy_in_sem5_rejected_in_other_sem_lab()
    test_2_three_hour_lab_partial_interval_conflict_rejected()
    test_3_ai_recommendations_priority_labels_and_reasons()
    test_4_chemistry_lab_chemistry_faculty_only()
    test_5_room_management_add_edit_toggle_delete()
    test_6_double_booked_room_rejected()
    test_7_undersized_room_rejected()
    test_8_and_9_combined_div_a_div_b_elective_iot()
    test_10_unrelated_class_on_combined_elective_students_detected()
    test_11_pdf_and_timetable_display_only_main_instructor_for_labs()
    test_12_dynamic_recalculation_when_timetable_changes()
    test_13_full_monday_to_saturday_global_validation()
    test_14_combined_daywise_consolidation_and_genuine_clashes()
    print("\nALL 14 COMPLETE-UPDATE SCENARIOS PASSED!")
