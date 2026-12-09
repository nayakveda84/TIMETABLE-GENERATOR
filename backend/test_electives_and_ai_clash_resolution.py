"""
Comprehensive end-to-end verification tests for:
- Test 1: Open Elective & Elective-Wise Student Group Assignment + Student Clash Prevention
- Test 2: Global Faculty Clash Detection Across Semesters (Theory & Lab overlap)
- Test 3: Three Laboratory Faculty Conflict Detection & Workload-Ranked Alternatives
- Test 4: Agentic AI Clash Detection, Counterfactual Verification, Approval & Generation Gate
- Test 5: Day-Wise Weekly Data Preservation (Monday/Tuesday/Semesters/Electives/Labs/Refresh)
"""

import os
import tempfile
from fastapi import HTTPException

import advanced_features as adv
import clash_engine as ce
import main as api
from sdmcet_data import get_sdmcet_cse_data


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


def test_1_electives_and_student_clash_prevention():
    state = _setup_isolated_db()
    try:
        # Pre-save a laboratory assignment to verify elective CRUD never deletes labs
        adv.save_lab_assignment({
            "id": "LAB_KEEP_1",
            "division_id": "SEM3_DIV_A",
            "division_name": "SEM III - Div A",
            "batch_name": "A1",
            "course_id": "S3A_DSLAB",
            "course_code": "22UCSL303",
            "course_name": "Data Structures Lab",
            "day": "Friday",
            "slot_ids": [1, 2],
            "time": "08:00 AM – 10:00 AM",
            "room_id": "LAB_DS",
            "room_name": "Data Structures & Algorithms Lab",
            "primary_teacher_id": "T_IU",
            "primary_teacher_name": "Prof. Indira Umarji",
            "secondary_teacher_ids": ["T_RA", "T_CC"],
            "secondary_teacher_names": ["Prof. Radhika Amashi", "Prof. Chaitali Chate"],
            "credits": 1,
            "duration_hours": 2,
        })

        # Create 3 disjoint elective groups in Semester 3 at the SAME time (Monday 10:30-11:30, slot 4)
        g1 = api.create_elective_group({
            "group_name": "Open Elective Group 1",
            "elective_type": "open_elective",
            "semester": 3,
            "division_id": "SEM3_DIV_A",
            "shared_divisions": ["SEM3_DIV_A"],
            "subject_code": "22UCSO31",
            "subject_name": "Open Elective A - Cloud Basics",
            "student_group": "Group 1",
            "student_allocations": ["SEM3_DIV_A:A1", "2SD24CS001"],
            "teacher_id": "T_NGK",
            "room_id": "HALL_18",
            "day": "Monday",
            "start_slot": 4,
        })
        assert g1["valid"], g1

        g2 = api.create_elective_group({
            "group_name": "Open Elective Group 2",
            "elective_type": "open_elective",
            "semester": 3,
            "division_id": "SEM3_DIV_A",
            "shared_divisions": ["SEM3_DIV_A"],
            "subject_code": "22UCSO32",
            "subject_name": "Open Elective B - Cyber Hygiene",
            "student_group": "Group 2",
            "student_allocations": ["SEM3_DIV_A:A2", "2SD24CS025"],
            "teacher_id": "T_SHN",
            "room_id": "HALL_19",
            "day": "Monday",
            "start_slot": 4,
        })
        assert g2["valid"], g2

        g3 = api.create_elective_group({
            "group_name": "Open Elective Group 3",
            "elective_type": "open_elective",
            "semester": 3,
            "division_id": "SEM3_DIV_A",
            "shared_divisions": ["SEM3_DIV_A"],
            "subject_code": "22UCSO33",
            "subject_name": "Open Elective C - Green Tech",
            "student_group": "Group 3",
            "student_allocations": ["SEM3_DIV_A:A3", "2SD24CS050"],
            "teacher_id": "T_SDP",
            "room_id": "HALL_20",
            "day": "Monday",
            "start_slot": 4,
        })
        assert g3["valid"], g3

        # Lab assignment must still be preserved
        assert len(adv.list_lab_assignments()) == 1

        # Now try assigning an overlapping elective for student 2SD24CS001 (cross-division Sem 3 Div B + Div A)
        try:
            api.create_elective_group({
                "group_name": "Open Elective Group 4 (Overlapping)",
                "elective_type": "open_elective",
                "semester": 3,
                "division_id": "SEM3_DIV_B",
                "shared_divisions": ["SEM3_DIV_A", "SEM3_DIV_B"],
                "subject_code": "22UCSO34",
                "subject_name": "Open Elective D - Robotics",
                "student_group": "Group 4",
                "student_allocations": ["2SD24CS001", "SEM3_DIV_B:B1"],
                "teacher_id": "T_RGS",
                "room_id": "HALL_21",
                "day": "Monday",
                "start_slot": 4,
                "strict": True,
            })
            raise AssertionError("Strict overlapping student allocation should have been rejected with HTTP 409")
        except HTTPException as exc:
            assert exc.status_code == 409

        # Day-wise save with Full Class overlap in SEM3_DIV_A at Monday slot 4 MUST be rejected immediately (strict global zero-clash policy)
        try:
            api.save_single_day_assignments("Monday", {
                "assignments": [{
                    "division_id": "SEM3_DIV_A",
                    "session_type": "theory",
                    "subject_code": "22UCSC300",
                    "subject_name": "Data Structures",
                    "primary_teacher_id": "T_AV",
                    "room_id": "HALL_1",
                    "start_slot": 4,
                }]
            })
            raise AssertionError("Day-wise save with elective student clash must be rejected with HTTP 409")
        except HTTPException as exc:
            assert exc.status_code == 409
            assert any(c["clash_type"] == "elective_student_clash" for c in exc.detail["clashes"])
    finally:
        _teardown_isolated_db(*state)


def test_2_and_3_global_faculty_clash_across_semesters_and_three_lab_faculty():
    state = _setup_isolated_db()
    try:
        # Test 2 & 3:
        # Sem 3 Lab on Tuesday 10:30-12:30 (slots 4, 5) with 3 faculty (T_IU, T_AV, T_BV)
        # First save Sem 3 Lab cleanly:
        ok_lab = api.save_single_day_assignments("Tuesday", {
            "assignments": [{
                "id": "SEM3_LAB_1",
                "division_id": "SEM3_DIV_A",
                "session_type": "lab",
                "batch_name": "A1",
                "subject_code": "22UCSL303",
                "subject_name": "Data Structures Lab",
                "primary_teacher_id": "T_IU",
                "additional_teacher_1_id": "T_AV",
                "additional_teacher_2_id": "T_BV",
                "room_id": "LAB_DS",
                "start_slot": 4,
            }]
        })
        assert ok_lab["valid"]

        # Verify global faculty suggestions for Sem 3 Lab slot (4,5) exclude busy T_AV, T_IU, T_BV
        sugg = api.laboratory_faculty_suggestions(
            course_id="S3A_DSLAB", division_id="SEM3_DIV_A", day="Tuesday", slot_id=4, exclude="T_BV"
        )
        sugg_ids = {s["teacher_id"] for s in sugg}
        assert "T_AV" not in sugg_ids
        assert "T_IU" not in sugg_ids
        assert "T_BV" not in sugg_ids
        assert len(sugg) > 0

        # Attempting to add Sem 5 Theory on Tuesday 11:30-12:30 (slot 5) with T_AV (Additional Faculty 1 from Sem 3 Lab) MUST be rejected!
        try:
            api.save_single_day_assignments("Tuesday", {
                "assignments": [
                    ok_lab["days"]["Tuesday"][0],
                    {
                        "id": "SEM5_THEORY_1",
                        "division_id": "SEM5_DIV_A",
                        "session_type": "theory",
                        "subject_code": "22UCSC500",
                        "subject_name": "SEPM",
                        "primary_teacher_id": "T_AV",
                        "room_id": "HALL_20",
                        "start_slot": 5,
                    },
                ]
            })
            raise AssertionError("Cross-semester Additional Faculty 1 clash should be rejected with HTTP 409")
        except HTTPException as exc:
            assert exc.status_code == 409
            clashes = exc.detail["clashes"]
            assert len(clashes) == 1
            assert clashes[0]["clash_type"] == "faculty_clash"
            assert clashes[0]["teacher_id"] == "T_AV"
            assert clashes[0]["role_a"] == "Additional Faculty 1"
            assert clashes[0]["role_b"] == "Course Instructor"
    finally:
        _teardown_isolated_db(*state)


def test_4_ai_resolution_approval_and_generation_gate():
    state = _setup_isolated_db()
    try:
        # Attempt to save 2 distinct conflicts — must be BLOCKED from saving into DB!
        candidate_days = {
            "Tuesday": [
                {
                    "id": "C1_LAB",
                    "division_id": "SEM3_DIV_A",
                    "session_type": "lab",
                    "batch_name": "A1",
                    "subject_code": "22UCSL303",
                    "subject_name": "Data Structures Lab",
                    "primary_teacher_id": "T_IU",
                    "additional_teacher_1_id": "T_AV",
                    "additional_teacher_2_id": "T_BV",
                    "room_id": "LAB_DS",
                    "start_slot": 4,
                },
                {
                    "id": "C1_THEORY",
                    "division_id": "SEM5_DIV_A",
                    "session_type": "theory",
                    "subject_code": "22UCSC500",
                    "subject_name": "SEPM",
                    "primary_teacher_id": "T_AV",
                    "room_id": "HALL_20",
                    "start_slot": 5,
                },
            ],
            "Wednesday": [
                {
                    "id": "C2_R1",
                    "division_id": "SEM5_DIV_A",
                    "session_type": "theory",
                    "subject_code": "22UCSC501",
                    "subject_name": "DBMS",
                    "primary_teacher_id": "T_RGY",
                    "room_id": "HALL_20",
                    "start_slot": 1,
                },
                {
                    "id": "C2_R2",
                    "division_id": "SEM7_DIV_A",
                    "session_type": "theory",
                    "subject_code": "22UCSC700",
                    "subject_name": "CNS",
                    "primary_teacher_id": "T_SMJ",
                    "room_id": "HALL_20",
                    "start_slot": 1,
                },
            ],
        }
        try:
            api.save_complete_weekly_assignments({"days": candidate_days})
            raise AssertionError("Weekly save with clashes must be rejected with HTTP 409")
        except HTTPException as exc:
            assert exc.status_code == 409

        # Run Agentic AI clash analysis directly on candidate days before saving
        analysis = api.global_clash_analysis({"days": candidate_days})
        assert not analysis["valid"]
        assert analysis["hard_clash_count"] == 2
        for clash in analysis["clashes"]:
            assert len(clash["proposals"]) > 0, f"Expected AI proposals for {clash}"

        # Apply counterfactual-verified AI proposals to candidate days cleanly
        prop1 = analysis["clashes"][0]["proposals"][0]
        for row in candidate_days["Tuesday"]:
            if f"DAY:{row['id']}" == prop1["target_uid"]:
                row.update(prop1["patch"])

        analysis2 = api.global_clash_analysis({"days": candidate_days})
        assert analysis2["hard_clash_count"] == 1

        prop2 = analysis2["clashes"][0]["proposals"][0]
        for row in candidate_days["Wednesday"]:
            if f"DAY:{row['id']}" == prop2["target_uid"]:
                row.update(prop2["patch"])

        # Now candidate_days is 100% clean and save_complete_weekly_assignments SUCCEEDS
        saved = api.save_complete_weekly_assignments({"days": candidate_days})
        assert saved["valid"]
        assert saved["validation"]["hard_clash_count"] == 0

        # Add a valid Open Elective Group and verify generation now SUCCEEDS!
        api.create_elective_group({
            "group_name": "Open Elective Group 1",
            "elective_type": "open_elective",
            "semester": 5,
            "division_id": "SEM5_DIV_A",
            "shared_divisions": ["SEM5_DIV_A"],
            "subject_code": "22UCSO51",
            "subject_name": "Cloud Architecture",
            "student_group": "OE-Group 1",
            "student_allocations": ["SEM5_DIV_A:A1"],
            "teacher_id": "T_NGK",
            "room_id": "HALL_21",
            "day": "Monday",
            "start_slot": 1,
        })

        generated = api.generate_timetable()
        assert generated.stats.hard_constraint_violations == 0
        assert generated.stats.total_classes_scheduled == 6  # 2hr lab + 3x 1hr theory + 1hr elective
        elec_entries = [c for c in generated.schedule if c.elective_group_name == "Open Elective Group 1"]
        assert len(elec_entries) == 1
        assert elec_entries[0].student_group == "OE-Group 1"
    finally:
        _teardown_isolated_db(*state)


def test_5_weekly_day_preservation_and_reload():
    state = _setup_isolated_db()
    try:
        # Save Monday
        api.save_single_day_assignments("Monday", {
            "assignments": [{
                "id": "MON_1",
                "division_id": "SEM3_DIV_A",
                "session_type": "theory",
                "subject_code": "22UCSC300",
                "subject_name": "Data Structures",
                "primary_teacher_id": "T_AV",
                "room_id": "HALL_18",
                "start_slot": 1,
            }]
        })
        # Save Tuesday (must not overwrite Monday)
        api.save_single_day_assignments("Tuesday", {
            "assignments": [{
                "id": "TUE_1",
                "division_id": "SEM5_DIV_A",
                "session_type": "theory",
                "subject_code": "22UCSC500",
                "subject_name": "SEPM",
                "primary_teacher_id": "T_RPAT",
                "room_id": "HALL_20",
                "start_slot": 1,
            }]
        })

        # Simulate browser refresh by clearing in-memory globals and reading from SQLite
        api.LATEST_TIMETABLE = None
        api.LATEST_REQUEST_DATA = None
        grouped = api.get_all_day_assignments()
        assert len(grouped["days"]["Monday"]) == 1
        assert grouped["days"]["Monday"][0]["id"] == "MON_1"
        assert len(grouped["days"]["Tuesday"]) == 1
        assert grouped["days"]["Tuesday"][0]["id"] == "TUE_1"

        # Generate and verify latest timetable survives memory wipe via /api/timetable/latest
        api.generate_timetable()
        api.LATEST_TIMETABLE = None
        restored = api.get_latest_timetable()
        assert restored is not None
        assert len(restored.schedule) == 2
    finally:
        _teardown_isolated_db(*state)


if __name__ == "__main__":
    test_1_electives_and_student_clash_prevention()
    print("PASS: Test 1 (Open Electives & Student-Group Clash Prevention)")
    test_2_and_3_global_faculty_clash_across_semesters_and_three_lab_faculty()
    print("PASS: Test 2 & 3 (Global Faculty Clash Across Semesters & 3-Lab Faculty Suggestions)")
    test_4_ai_resolution_approval_and_generation_gate()
    print("PASS: Test 4 (Agentic AI Clash Resolution, Approval & Generation Gate)")
    test_5_weekly_day_preservation_and_reload()
    print("PASS: Test 5 (Day-Wise Weekly Data Preservation & Reload)")
    print("\nALL 5 END-TO-END SCENARIOS PASSED!")
