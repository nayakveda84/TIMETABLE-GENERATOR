"""
Verification Suite for Critical Fixes (Issues 1-7):
- TEST 1: Simultaneous electives (DIP Group 1 & IoT Group 2 on Saturday 08:00-09:00 AM, Hall 20 & CSE Seminar Hall) -> ALLOWED
- TEST 2: Same student in both electives (different rooms) -> REJECTED with student-allocation clash
- TEST 3: Other elective categories across other semesters/divisions (disjoint students, both manual & automatic solver) -> ALLOWED
- TEST 4: Saturday valid timing (11:30 AM - 12:30 PM) -> ALLOWED
- TEST 5: Saturday invalid timing (12:30 PM - 01:30 PM) -> REJECTED across all modes
- TEST 6: Saturday class extending beyond closing time (12:00 PM - 01:00 PM) -> REJECTED across all modes
- TEST 7: Faculty conflict -> REJECTED (including manual edit PATCH)
- TEST 8: Room conflict -> REJECTED (including manual edit PATCH)
"""

import os
import tempfile
from fastapi import HTTPException

import advanced_features as adv
import main as api
from models import Course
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


def test_1_simultaneous_electives_disjoint_allowed():
    state = _setup_isolated_db()
    try:
        res = api.save_single_day_assignments("Saturday", {
            "strict": True,
            "assignments": [
                {
                    "id": "DIP_G1",
                    "division_id": "SEM5_DIV_A",
                    "session_type": "department_elective",
                    "subject_code": "22UCSE523",
                    "subject_name": "Digital Image Processing",
                    "elective_group_name": "SEM5_ELEC1",
                    "student_group": "Group 1",
                    "student_allocations": ["SEM5_ELEC1"],
                    "primary_teacher_id": "T_VGK",
                    "room_id": "HALL_20",
                    "start_slot": 1,
                },
                {
                    "id": "IOT_G2",
                    "division_id": "SEM5_DIV_A",
                    "session_type": "department_elective",
                    "subject_code": "22UCSE521",
                    "subject_name": "Internet of Things",
                    "elective_group_name": "SEM5_ELEC2",
                    "student_group": "Group 2",
                    "student_allocations": ["SEM5_ELEC2"],
                    "primary_teacher_id": "T_NGK",
                    "room_id": "HALL_SEMINAR",
                    "start_slot": 1,
                },
            ],
        })
        assert res["valid"], res
        tt = api.generate_timetable()
        assert tt.stats.hard_constraint_violations == 0
        assert len(tt.schedule) == 2
        # Regeneration preserves validity
        tt2 = api.generate_timetable()
        assert tt2.stats.hard_constraint_violations == 0
        assert len(tt2.schedule) == 2
    finally:
        _teardown_isolated_db(*state)


def test_2_same_student_in_both_electives_rejected():
    state = _setup_isolated_db()
    try:
        try:
            api.save_single_day_assignments("Saturday", {
                "strict": True,
                "assignments": [
                    {
                        "id": "DIP_S1",
                        "division_id": "SEM5_DIV_A",
                        "session_type": "department_elective",
                        "subject_code": "22UCSE523",
                        "subject_name": "Digital Image Processing",
                        "elective_group_name": "SEM5_ELEC1",
                        "student_group": "Group 1",
                        "student_allocations": ["2SD24CS001", "2SD24CS002"],
                        "primary_teacher_id": "T_VGK",
                        "room_id": "HALL_20",
                        "start_slot": 1,
                    },
                    {
                        "id": "IOT_S1",
                        "division_id": "SEM5_DIV_A",
                        "session_type": "department_elective",
                        "subject_code": "22UCSE521",
                        "subject_name": "Internet of Things",
                        "elective_group_name": "SEM5_ELEC2",
                        "student_group": "Group 2",
                        "student_allocations": ["2SD24CS001", "2SD24CS003"],
                        "primary_teacher_id": "T_NGK",
                        "room_id": "HALL_SEMINAR",
                        "start_slot": 1,
                    },
                ],
            })
            raise AssertionError("Overlapping student 2SD24CS001 must be rejected even in different rooms")
        except HTTPException as exc:
            assert exc.status_code == 409
            assert "2SD24CS001" in str(exc.detail)
    finally:
        _teardown_isolated_db(*state)


def test_3_other_elective_categories_and_automatic_solver():
    state = _setup_isolated_db()
    try:
        # Dynamic elective groups in Semester 3 & Semester 7 (Open & Professional Electives)
        g1 = api.create_elective_group({
            "group_name": "SEM3 Open Elec Group A",
            "elective_type": "open_elective",
            "semester": 3,
            "division_id": "SEM3_DIV_A",
            "subject_code": "22UCSO301",
            "subject_name": "Python for Data Science",
            "student_group": "OE-G1",
            "student_allocations": ["SEM3_DIV_A:A1"],
            "teacher_id": "T_AV",
            "room_id": "HALL_18",
            "day": "Wednesday",
            "start_slot": 4,
            "strict": True,
        })
        assert g1["valid"]

        g2 = api.create_elective_group({
            "group_name": "SEM3 Open Elec Group B",
            "elective_type": "open_elective",
            "semester": 3,
            "division_id": "SEM3_DIV_A",
            "subject_code": "22UCSO302",
            "subject_name": "UI/UX Design",
            "student_group": "OE-G2",
            "student_allocations": ["SEM3_DIV_A:A2"],
            "teacher_id": "T_IU",
            "room_id": "HALL_19",
            "day": "Wednesday",
            "start_slot": 4,
            "strict": True,
        })
        assert g2["valid"]

        # Also verify automatic CSP solver places disjoint elective groups simultaneously when preferred
        data = get_sdmcet_cse_data()
        data.courses.extend([
            Course(
                id="S3A_OE_A", name="Open Elec A", code="22UCSO301", division_id="SEM3_DIV_A",
                primary_teacher_id="T_RA", type="theory", subject_category="open_elective",
                elective_type="open", lecture_hours=1, credits=3, elective_group="OE_G1",
                target_batches=["SEM3_DIV_A:A1"], preferred_day="Saturday", preferred_start_slot=1,
            ),
            Course(
                id="S3A_OE_B", name="Open Elec B", code="22UCSO302", division_id="SEM3_DIV_A",
                primary_teacher_id="T_CC", type="theory", subject_category="open_elective",
                elective_type="open", lecture_hours=1, credits=3, elective_group="OE_G2",
                target_batches=["SEM3_DIV_A:A2"], preferred_day="Saturday", preferred_start_slot=1,
            ),
        ])
        resp = SDMCETTimetableCSPSolver(data).solve()
        oe_a = [c for c in resp.schedule if c.course_id == "S3A_OE_A"]
        oe_b = [c for c in resp.schedule if c.course_id == "S3A_OE_B"]
        assert oe_a and oe_b
        assert oe_a[0].day == "Saturday" and oe_a[0].slot_id == 1
        assert oe_b[0].day == "Saturday" and oe_b[0].slot_id == 1
        assert resp.stats.hard_constraint_violations == 0
    finally:
        _teardown_isolated_db(*state)


def test_4_5_6_saturday_1230_cutoff_all_modes():
    state = _setup_isolated_db()
    try:
        # TEST 4: 11:30 AM - 12:30 PM (slot 5) on Saturday -> ALLOWED
        ok = api.save_single_day_assignments("Saturday", {
            "strict": True,
            "assignments": [{
                "id": "SAT_OK",
                "division_id": "SEM5_DIV_A",
                "session_type": "theory",
                "subject_code": "22UCSC500",
                "subject_name": "SEPM",
                "primary_teacher_id": "T_RPAT",
                "room_id": "HALL_20",
                "start_slot": 5,
            }],
        })
        assert ok["valid"]

        # TEST 5: 12:30 PM - 01:30 PM (slot 6) on Saturday -> REJECTED
        for call_fn in (
            lambda: api.save_single_day_assignments("Saturday", {
                "assignments": [{
                    "id": "SAT_BAD_1230",
                    "division_id": "SEM5_DIV_A",
                    "session_type": "theory",
                    "subject_code": "22UCSC500",
                    "subject_name": "SEPM",
                    "primary_teacher_id": "T_RPAT",
                    "room_id": "HALL_20",
                    "start_slot": 6,
                }]
            }),
            lambda: api.create_elective_group({
                "group_name": "Sat Bad 12:30",
                "elective_type": "open_elective",
                "semester": 5,
                "division_id": "SEM5_DIV_A",
                "subject_code": "22UCSO59",
                "subject_name": "Test Elective",
                "student_group": "G9",
                "teacher_id": "T_NGK",
                "room_id": "HALL_21",
                "day": "Saturday",
                "start_slot": 6,
            }),
        ):
            try:
                call_fn()
                raise AssertionError("Saturday 12:30 PM - 01:30 PM slot must be rejected")
            except HTTPException as exc:
                assert exc.status_code == 422

        # TEST 6: 12:00 PM - 01:00 PM extending beyond 12:30 PM on Saturday -> REJECTED
        for call_fn in (
            lambda: api.save_single_day_assignments("Saturday", {
                "assignments": [{
                    "id": "SAT_BAD_1200_1300",
                    "division_id": "SEM5_DIV_A",
                    "session_type": "theory",
                    "subject_code": "22UCSC500",
                    "subject_name": "SEPM",
                    "primary_teacher_id": "T_RPAT",
                    "room_id": "HALL_20",
                    "start_slot": 5,
                    "start_time": "12:00 PM",
                    "end_time": "01:00 PM",
                }]
            }),
            lambda: api.create_elective_group({
                "group_name": "Sat Bad 12-1",
                "elective_type": "open_elective",
                "semester": 5,
                "division_id": "SEM5_DIV_A",
                "subject_code": "22UCSO59",
                "subject_name": "Test Elective",
                "student_group": "G9",
                "teacher_id": "T_NGK",
                "room_id": "HALL_21",
                "day": "Saturday",
                "start_slot": 5,
                "start_time": "12:00 PM",
                "end_time": "01:00 PM",
            }),
        ):
            try:
                call_fn()
                raise AssertionError("Saturday 12:00 PM - 01:00 PM must be rejected")
            except HTTPException as exc:
                assert exc.status_code == 422

        # Manual edit (PATCH) attempting to move entry to Saturday slot 6 (12:30 PM - 01:30 PM) -> REJECTED
        tt = api.generate_timetable()
        eid = tt.schedule[0].entry_id
        try:
            api.manually_edit_timetable_entry(eid, {"day": "Saturday", "slot_id": 6})
            raise AssertionError("Manual edit to Saturday slot 6 must be rejected")
        except HTTPException as exc:
            assert exc.status_code == 422

        # Automatic solver must NEVER place any Saturday class at or after 12:30 PM
        data = get_sdmcet_cse_data()
        resp = SDMCETTimetableCSPSolver(data).solve()
        sat_over = [
            c for c in resp.schedule
            if c.day == "Saturday" and (c.slot_id >= 6 or adv.validate_saturday_cutoff(c.model_dump()) is not None)
        ]
        assert len(sat_over) == 0, sat_over
    finally:
        _teardown_isolated_db(*state)


def test_7_and_8_faculty_and_room_conflicts_and_manual_edit():
    state = _setup_isolated_db()
    try:
        # TEST 7: Faculty conflict (strict save & manual edit)
        try:
            api.save_single_day_assignments("Monday", {
                "strict": True,
                "assignments": [
                    {
                        "id": "F1", "division_id": "SEM3_DIV_A", "session_type": "theory",
                        "subject_code": "22UCSC300", "subject_name": "DS",
                        "primary_teacher_id": "T_AV", "room_id": "HALL_18", "start_slot": 1,
                    },
                    {
                        "id": "F2", "division_id": "SEM5_DIV_A", "session_type": "theory",
                        "subject_code": "22UCSC500", "subject_name": "SEPM",
                        "primary_teacher_id": "T_AV", "room_id": "HALL_20", "start_slot": 1,
                    },
                ],
            })
            raise AssertionError("Simultaneous faculty clash must be rejected")
        except HTTPException as exc:
            assert exc.status_code == 409

        # TEST 8: Room conflict (strict save)
        try:
            api.save_single_day_assignments("Monday", {
                "strict": True,
                "assignments": [
                    {
                        "id": "R1", "division_id": "SEM3_DIV_A", "session_type": "theory",
                        "subject_code": "22UCSC300", "subject_name": "DS",
                        "primary_teacher_id": "T_AV", "room_id": "HALL_18", "start_slot": 1,
                    },
                    {
                        "id": "R2", "division_id": "SEM5_DIV_A", "session_type": "theory",
                        "subject_code": "22UCSC500", "subject_name": "SEPM",
                        "primary_teacher_id": "T_RPAT", "room_id": "HALL_18", "start_slot": 1,
                    },
                ],
            })
            raise AssertionError("Simultaneous room clash must be rejected")
        except HTTPException as exc:
            assert exc.status_code == 409

        # Save valid non-conflicting entries, generate, then verify PATCH rejects both faculty & room clashes
        api.save_single_day_assignments("Monday", {
            "strict": True,
            "assignments": [
                {
                    "id": "V1", "division_id": "SEM3_DIV_A", "session_type": "theory",
                    "subject_code": "22UCSC300", "subject_name": "DS",
                    "primary_teacher_id": "T_AV", "room_id": "HALL_18", "start_slot": 1,
                },
                {
                    "id": "V2", "division_id": "SEM5_DIV_A", "session_type": "theory",
                    "subject_code": "22UCSC500", "subject_name": "SEPM",
                    "primary_teacher_id": "T_RPAT", "room_id": "HALL_20", "start_slot": 1,
                },
            ],
        })
        tt = api.generate_timetable()
        e_v2 = next(c.entry_id for c in tt.schedule if c.course_code == "22UCSC500")
        for patch in ({"primary_teacher_id": "T_AV"}, {"room_id": "HALL_18"}):
            try:
                api.manually_edit_timetable_entry(e_v2, patch)
                raise AssertionError(f"Manual edit creating clash {patch} must be rejected")
            except HTTPException as exc:
                assert exc.status_code == 409
    finally:
        _teardown_isolated_db(*state)


if __name__ == "__main__":
    test_1_simultaneous_electives_disjoint_allowed()
    print("PASS: TEST 1 - Simultaneous electives with disjoint student allocations ALLOWED")
    test_2_same_student_in_both_electives_rejected()
    print("PASS: TEST 2 - Same student in both electives REJECTED (even in different rooms)")
    test_3_other_elective_categories_and_automatic_solver()
    print("PASS: TEST 3 - Other elective categories (Open/Dept) simultaneous when disjoint ALLOWED")
    test_4_5_6_saturday_1230_cutoff_all_modes()
    print("PASS: TEST 4, 5, 6 - Saturday <= 12:30 PM allowed; 12:30-01:30 & 12:00-01:00 REJECTED")
    test_7_and_8_faculty_and_room_conflicts_and_manual_edit()
    print("PASS: TEST 7 & 8 - Faculty & Room conflicts REJECTED across save, generate & manual edit")
    print("\nALL 8 CRITICAL SCENARIOS PASSED!")
