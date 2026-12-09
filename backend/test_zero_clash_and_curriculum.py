"""
Comprehensive 14-scenario strict zero-clash & curriculum verification suite:
Tests 1..14 covering:
- Additional faculty / main faculty / Add1 / Add2 full-duration availability (10:30-12:30)
- Intelligent availability-first 3-faculty selection & "<3 eligible" rejection message
- ALL vs Batch 1/2/3 lab allocation + Mathematics Lab ALL/batch modes + room capacity
- Global cross-semester and cross-day (Mon-Sat) zero-clash save enforcement
- Faculty workload accuracy across main + additional lab faculty
- Course details descending credit sort (UI/PDF parity) preserving syllabus order ties
- Official SDMCET 2026-27 First-Year (Sem I & Sem II) curriculum & scheme preservation
- End-to-end timetable regeneration with 0 clashes and valid PDF export
"""

import os
import re
import tempfile
from fastapi import HTTPException

import advanced_features as adv
import clash_engine as ce
import main as api
from pdf_export import build_official_sdmcet_pdf
from sdmcet_data import get_sdmcet_cse_data, get_official_first_year_scheme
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


def _expect_409(fn, label):
    try:
        fn()
    except HTTPException as exc:
        assert exc.status_code == 409, f"{label}: expected 409, got {exc.status_code} ({exc.detail})"
        return exc
    raise AssertionError(f"{label}: expected HTTP 409 rejection but succeeded!")


def test_1_to_5_lab_faculty_full_duration_and_intelligence():
    state = _setup_isolated_db()
    try:
        # Save a theory class for Prof. Govind Neglur (T_GN) on Tuesday 11:30 AM - 12:30 PM (slot 5)
        api.save_single_day_assignments("Tuesday", {
            "assignments": [{
                "id": "TUE_GN_THEORY",
                "division_id": "SEM3_DIV_B",
                "session_type": "theory",
                "subject_code": "22UCSC302",
                "subject_name": "Operating Systems",
                "primary_teacher_id": "T_GN",
                "room_id": "HALL_19",
                "start_slot": 5,
            }]
        })

        # TEST 1: Assign Prof. Govind Neglur (T_GN) as Additional Faculty 2 to a 2-hr lab 10:30 AM - 12:30 PM (slots 4,5) -> REJECTED
        _expect_409(lambda: api.create_laboratory_assignment({
            "division_id": "SEM5_DIV_A",
            "course_id": "S5A_PYTHONLAB",
            "batch_name": "A1",
            "room_id": "LAB_PYTHON",
            "day": "Tuesday",
            "slot_id": 4,
            "primary_teacher_id": "T_IU",
            "additional_teacher_1_id": "T_BV",
            "additional_teacher_2_id": "T_GN",
        }), "TEST 1 (Additional faculty T_GN overlap on slot 5)")

        # Verify suggestions exclude T_GN for Tuesday 10:30-12:30 (slots 4,5)
        sugg = api.laboratory_faculty_suggestions("S5A_PYTHONLAB", "SEM5_DIV_A", "Tuesday", 4)
        assert "T_GN" not in {s["teacher_id"] for s in sugg}

        # Save a theory class for T_IU on Tuesday slot 4 (10:30-11:30) and mark T_RP & T_SHN unavailable
        api.save_single_day_assignments("Tuesday", {
            "assignments": [
                {
                    "id": "TUE_GN_THEORY",
                    "division_id": "SEM3_DIV_B",
                    "session_type": "theory",
                    "subject_code": "22UCSC302",
                    "subject_name": "Operating Systems",
                    "primary_teacher_id": "T_GN",
                    "room_id": "HALL_19",
                    "start_slot": 5,
                },
                {
                    "id": "TUE_IU_THEORY",
                    "division_id": "SEM3_DIV_A",
                    "session_type": "theory",
                    "subject_code": "22UCSC300",
                    "subject_name": "DSA",
                    "primary_teacher_id": "T_IU",
                    "room_id": "HALL_18",
                    "start_slot": 4,
                },
            ]
        })

        # TEST 2: Main faculty (T_IU) has overlapping theory class in first hour -> REJECTED
        _expect_409(lambda: api.create_laboratory_assignment({
            "division_id": "SEM5_DIV_A",
            "course_id": "S5A_PYTHONLAB",
            "batch_name": "A1",
            "room_id": "LAB_PYTHON",
            "day": "Tuesday",
            "slot_id": 4,
            "primary_teacher_id": "T_IU",
            "additional_teacher_1_id": "T_BV",
            "additional_teacher_2_id": "T_CC",
        }), "TEST 2 (Main faculty T_IU conflict on slot 4)")

        # Mark T_BV unavailable on Tuesday slot 5
        api.update_faculty_availability({"teacher_id": "T_BV", "day": "Tuesday", "slot_id": 5, "unavailable": True})

        # TEST 3: Additional Faculty 1 (T_BV) unavailable in second hour -> REJECTED
        _expect_409(lambda: api.create_laboratory_assignment({
            "division_id": "SEM5_DIV_A",
            "course_id": "S5A_PYTHONLAB",
            "batch_name": "A1",
            "room_id": "LAB_PYTHON",
            "day": "Tuesday",
            "slot_id": 4,
            "primary_teacher_id": "T_RA",
            "additional_teacher_1_id": "T_BV",
            "additional_teacher_2_id": "T_CC",
        }), "TEST 3 (Unavailable Additional Faculty 1 T_BV)")

        # TEST 4: Unavailable Additional Faculty 2 -> REJECTED
        _expect_409(lambda: api.create_laboratory_assignment({
            "division_id": "SEM5_DIV_A",
            "course_id": "S5A_PYTHONLAB",
            "batch_name": "A1",
            "room_id": "LAB_PYTHON",
            "day": "Tuesday",
            "slot_id": 4,
            "primary_teacher_id": "T_RA",
            "additional_teacher_1_id": "T_CC",
            "additional_teacher_2_id": "T_BV",
        }), "TEST 4 (Unavailable Additional Faculty 2 T_BV)")

        # TEST 5: Three eligible faculty completely free throughout 2:30-4:30 PM (slots 8,9) -> ACCEPTED
        res5 = api.create_laboratory_assignment({
            "division_id": "SEM5_DIV_A",
            "course_id": "S5A_PYTHONLAB",
            "batch_name": "A1",
            "room_id": "LAB_PYTHON",
            "day": "Tuesday",
            "slot_id": 8,
            "primary_teacher_id": "T_IU",
            "additional_teacher_1_id": "T_BV",
            "additional_teacher_2_id": "T_CC",
        })
        assert res5["valid"]

        # Verify "< 3 eligible faculty available" exact error message & alternative slots recommendation
        data = get_sdmcet_cse_data()
        target_course = next(c for c in data.courses if c.id == "S5A_PYTHONLAB")
        target_course.eligible_teacher_ids = ["T_IU", "T_BV", "T_GN"]  # Only 3 eligible, and T_IU/T_GN/T_BV busy/unavail on Tue (4,5)
        team_res = ce.suggest_lab_faculty_team(data, "Tuesday", [4, 5], course_id="S5A_PYTHONLAB")
        assert not team_res["valid"]
        assert team_res["message"] == "Unable to assign laboratory: No three eligible faculty members are available for the complete selected time slot."
        assert len(team_res["alternative_slots"]) > 0
    finally:
        _teardown_isolated_db(*state)


def test_6_to_8_all_and_batch_lab_allocation():
    state = _setup_isolated_db()
    try:
        # Check laboratory options expose ALL first + division batches
        opts = api.laboratory_options()
        assert opts["batches"]["SEM1_DIV_A"][0] == "ALL"
        assert "A1" in opts["batches"]["SEM1_DIV_A"]

        # TEST 6: Assign Mathematics Lab to ALL students of SEM1_DIV_A (LAB_MATH cap=70 >= 60) -> ACCEPTED
        res_all = api.create_laboratory_assignment({
            "division_id": "SEM1_DIV_A",
            "course_id": "S1A_MATLAB",
            "batch_name": "ALL",
            "room_id": "LAB_MATH",
            "day": "Monday",
            "slot_id": 4,
            "primary_teacher_id": "T_MATH_A",
            "additional_teacher_1_id": "T_DPB",
            "additional_teacher_2_id": "T_NGK",
        })
        assert res_all["valid"]
        assert res_all["assignment"]["batch_name"] == "ALL"

        # Undersized room (LAB_DS cap=40 < strength=60) for ALL must be REJECTED
        _expect_409(lambda: api.create_laboratory_assignment({
            "division_id": "SEM1_DIV_B",
            "course_id": "S1B_MATLAB",
            "batch_name": "ALL",
            "room_id": "LAB_DS",
            "day": "Wednesday",
            "slot_id": 4,
            "primary_teacher_id": "T_MATH_B",
            "additional_teacher_1_id": "T_SS",
            "additional_teacher_2_id": "T_SHN",
        }), "Room capacity violation for ALL in 40-seat LAB_DS")

        # TEST 8: Schedule Batch A1 simultaneously with ALL (Monday slots 4,5) -> REJECTED!
        _expect_409(lambda: api.create_laboratory_assignment({
            "division_id": "SEM1_DIV_A",
            "course_id": "S1A_POPLAB",
            "batch_name": "A1",
            "room_id": "LAB_POP",
            "day": "Monday",
            "slot_id": 4,
            "primary_teacher_id": "T_C_A",
            "additional_teacher_1_id": "T_PMK",
            "additional_teacher_2_id": "T_RA",
        }), "TEST 8 (ALL vs Batch A1 overlap)")

        # Also via day-wise save: ALL + A1 simultaneously -> REJECTED!
        _expect_409(lambda: api.save_single_day_assignments("Thursday", {
            "assignments": [
                {
                    "id": "THU_ALL",
                    "division_id": "SEM1_DIV_A",
                    "session_type": "lab",
                    "batch_name": "ALL",
                    "subject_code": "26UMATCS11",
                    "subject_name": "Mathematics - I for CS Stream",
                    "primary_teacher_id": "T_MATH_A",
                    "additional_teacher_1_id": "T_DPB",
                    "additional_teacher_2_id": "T_RGS",
                    "room_id": "LAB_MATH",
                    "start_slot": 4,
                },
                {
                    "id": "THU_A1",
                    "division_id": "SEM1_DIV_A",
                    "session_type": "lab",
                    "batch_name": "A1",
                    "subject_code": "26UPCP13",
                    "subject_name": "Principles of C Programming",
                    "primary_teacher_id": "T_C_A",
                    "additional_teacher_1_id": "T_PMK",
                    "additional_teacher_2_id": "T_RA",
                    "room_id": "LAB_POP",
                    "start_slot": 4,
                },
            ]
        }), "TEST 8b (Day-wise ALL vs Batch A1 overlap)")

        # TEST 7: Assign Mathematics Lab to Batch A1 and Batch A2 separately (different slots on SEM1_DIV_B) -> ACCEPTED
        res_b1 = api.create_laboratory_assignment({
            "division_id": "SEM1_DIV_B",
            "course_id": "S1B_MATLAB",
            "batch_name": "B1",
            "room_id": "LAB_MATH",
            "day": "Friday",
            "slot_id": 1,
            "primary_teacher_id": "T_MATH_B",
            "additional_teacher_1_id": "T_SS",
            "additional_teacher_2_id": "T_RA",
        })
        assert res_b1["valid"]

        res_b2 = api.save_single_day_assignments("Friday", {
            "assignments": [{
                "id": "FRI_MATH_B2",
                "division_id": "SEM1_DIV_B",
                "session_type": "lab",
                "batch_name": "B2",
                "subject_code": "26UMATCS11",
                "subject_name": "Mathematics - I Laboratory",
                "primary_teacher_id": "T_MATH_B",
                "additional_teacher_1_id": "T_SS",
                "additional_teacher_2_id": "T_RA",
                "room_id": "LAB_MATH",
                "start_slot": 4,
            }]
        })
        assert res_b2["valid"]
    finally:
        _teardown_isolated_db(*state)


def test_9_workload_accuracy():
    state = _setup_isolated_db()
    try:
        # Save 1 theory (T_IU, 1 hr) + 1 2-hr lab (T_IU main + T_BV Add1 + T_RA Add2, 2 hrs each)
        api.save_single_day_assignments("Monday", {
            "assignments": [
                {
                    "id": "W_TH",
                    "division_id": "SEM3_DIV_A",
                    "session_type": "theory",
                    "subject_code": "22UCSC300",
                    "subject_name": "Data Structures",
                    "primary_teacher_id": "T_IU",
                    "room_id": "HALL_18",
                    "start_slot": 1,
                },
                {
                    "id": "W_LAB",
                    "division_id": "SEM5_DIV_A",
                    "session_type": "lab",
                    "batch_name": "A1",
                    "subject_code": "22UCSL503",
                    "subject_name": "Python Programming Lab",
                    "primary_teacher_id": "T_IU",
                    "additional_teacher_1_id": "T_BV",
                    "additional_teacher_2_id": "T_RA",
                    "room_id": "LAB_PYTHON",
                    "start_slot": 4,
                },
            ]
        })
        analysis = api.global_clash_analysis()
        wmap = {w["teacher_id"]: w["hours"] for w in analysis["faculty_workload"]}
        assert wmap["T_IU"] == 3, f"Expected T_IU=3 (1 theory + 2 lab), got {wmap['T_IU']}"
        assert wmap["T_BV"] == 2, f"Expected T_BV=2 (2 lab), got {wmap['T_BV']}"
        assert wmap["T_RA"] == 2, f"Expected T_RA=2 (2 lab), got {wmap['T_RA']}"

        # Generated timetable workload must also agree with zero double counting
        gen = api.generate_timetable()
        payload = gen.model_dump()
        report = adv.workload_report(payload["schedule"], [t.model_dump() for t in get_sdmcet_cse_data().teachers])
        gmap = {r["teacher_id"]: r["hours"] for r in report}
        assert gmap["T_IU"] == 3
        assert gmap["T_BV"] == 2
        assert gmap["T_RA"] == 2
    finally:
        _teardown_isolated_db(*state)


def test_10_and_11_curriculum_and_course_sorting():
    # TEST 11: Exact verification of First-Year Sem I & Sem II against official SDMCET 2026-27 PDF
    schemes = get_official_first_year_scheme()
    sem1_expected = [
        ("26UMATCS11", "Mathematics - I for CS Stream", 4, "3-0-2"),
        ("26UCHECS12", "Chemistry for CS Stream", 4, "3-0-2"),
        ("26UPCP13", "Principles of C Programming", 3, "2-0-2"),
        ("26UESC141", "Introduction to Electrical Engineering", 3, "3-0-0"),
        ("26UETC151", "Introduction to AI and its application", 3, "3-0-0"),
        ("26UPWS16", "Professional Writing Skills in English", 1, "1-0-0"),
        ("26UICO17", "Indian Constitution", 1, "1-0-0"),
        ("26UBEC18", "Biology for Engineers", 1, "1-0-0"),
    ]
    sem1_rows = schemes["semesters"][1]
    assert len(sem1_rows) == 8
    assert sum(r["credits"] for r in sem1_rows) == 20
    for idx, (code, title, cr, ltp) in enumerate(sem1_expected):
        r = sem1_rows[idx]
        assert (r["code"], r["name"], r["credits"], r["ltp"]) == (code, title, cr, ltp), (r, sem1_expected[idx])

    sem2_expected = [
        ("26UMATCS21", "Mathematics-II for CS Stream", 4, "3-0-2"),
        ("26UPHYCS22", "Physics for CS Stream", 4, "3-0-2"),
        ("26UCED23", "Computer Aided Engineering Drawing", 3, "2-0-2"),
        ("26UESC243", "Introduction to Electronics and Communication Engineering", 3, "3-0-0"),
        ("26UPLC254", "Advanced C Programming", 3, "2-0-2"),
        ("26UENG26", "Communicative English", 1, "1-0-0"),
        ("26UKSK27/26UKBK27", "Samskrutika Kannada/ Balake Kannada", 1, "1-0-0"),
        ("26UIDT28", "Innovation and Design Thinking", 1, "1-0-0"),
    ]
    sem2_rows = schemes["semesters"][2]
    assert len(sem2_rows) == 8
    assert sum(r["credits"] for r in sem2_rows) == 20
    for idx, (code, title, cr, ltp) in enumerate(sem2_expected):
        r = sem2_rows[idx]
        assert (r["code"], r["name"], r["credits"], r["ltp"]) == (code, title, cr, ltp), (r, sem2_expected[idx])

    # Confirm older upper-semester schemes remain preserved untouched
    full_data = get_sdmcet_cse_data(include_sem2=True)
    sem5_courses = [c for c in full_data.courses if c.division_id == "SEM5_DIV_A"]
    assert all(c.scheme == "2022 Scheme" and str(c.code).startswith("22U") for c in sem5_courses)
    sem1_courses = [c for c in full_data.courses if c.division_id == "SEM1_DIV_A"]
    assert all(c.scheme == "2026-27" and c.academic_year == "2026-27" for c in sem1_courses)

    # TEST 10: Generate full timetable & verify PDF Course Details order is strictly descending by credits + ties preserve syllabus order
    res = SDMCETTimetableCSPSolver(full_data).solve()
    pdf_bytes = build_official_sdmcet_pdf(res.model_dump(), full_data, "SEM1_DIV_A")
    text = pdf_bytes.decode("latin-1", errors="ignore").replace(r"\(", "(").replace(r"\)", ")")
    # Extract course code occurrences in the Course Details section (below "Course Instructor")
    after_hdr = text.split("Course Instructor", 1)[1]
    positions = [after_hdr.index(code) for code, _, _, _ in sem1_expected]
    assert positions == sorted(positions), f"Sem I PDF course order mismatch: {positions}"
    assert "Total" in after_hdr and "(20)" in after_hdr or "20" in after_hdr

    # Verify Sem II Course Details order (even when courses arrive in reverse order in payload)
    reversed_sem2_schedule = [
        {
            "entry_id": f"S2_{i}",
            "day": "Monday",
            "slot_id": i + 1 if i < 2 else i + 2,
            "division_id": "SEM2_DIV_A",
            "division_name": "SEM II - Div A",
            "batch_name": "Full Class",
            "course_id": f"SEM2_DIV_A_{r[0].replace('/', '_')}",
            "course_code": r[0],
            "course_name": r[1],
            "primary_teacher_id": "T_MATH_A",
            "primary_teacher_name": "Dr. Shrikant Kanguri",
            "secondary_teacher_ids": [],
            "secondary_teacher_names": [],
            "room_id": "HALL_1",
            "room_name": "Hall No. 1",
            "type": "theory",
            "is_lab": False,
            "credits": r[2],
        }
        for i, r in enumerate(reversed(sem2_expected))
    ]
    pdf_s2 = build_official_sdmcet_pdf({"schedule": reversed_sem2_schedule}, full_data, "SEM2_DIV_A")
    after_hdr2 = pdf_s2.decode("latin-1", errors="ignore").replace(r"\(", "(").replace(r"\)", ")").split("Course Instructor", 1)[1]
    pos2 = [after_hdr2.index(code) for code, _, _, _ in sem2_expected]
    assert pos2 == sorted(pos2), f"Sem II PDF descending credit sort mismatch: {pos2}"


def test_12_to_14_global_validation_and_regeneration():
    state = _setup_isolated_db()
    try:
        # Save clean Monday in Sem 1 and Tuesday in Sem 5
        api.save_single_day_assignments("Monday", {
            "assignments": [{
                "id": "M1",
                "division_id": "SEM1_DIV_A",
                "session_type": "theory",
                "subject_code": "26UMATCS11",
                "subject_name": "Mathematics - I for CS Stream",
                "primary_teacher_id": "T_MATH_A",
                "room_id": "HALL_1",
                "start_slot": 1,
            }]
        })

        # TEST 12: Cross-semester overlap in same slot (T_MATH_A in SEM5_DIV_A on Monday slot 1) -> REJECTED!
        _expect_409(lambda: api.save_single_day_assignments("Monday", {
            "assignments": [
                {
                    "id": "M1",
                    "division_id": "SEM1_DIV_A",
                    "session_type": "theory",
                    "subject_code": "26UMATCS11",
                    "subject_name": "Mathematics - I for CS Stream",
                    "primary_teacher_id": "T_MATH_A",
                    "room_id": "HALL_1",
                    "start_slot": 1,
                },
                {
                    "id": "M2_CROSS_SEM",
                    "division_id": "SEM5_DIV_A",
                    "session_type": "theory",
                    "subject_code": "22UCSC500",
                    "subject_name": "SEPM",
                    "primary_teacher_id": "T_MATH_A",
                    "room_id": "HALL_20",
                    "start_slot": 1,
                },
            ]
        }), "TEST 12 (Cross-semester faculty overlap)")

        # TEST 13: Cross-day preservation + validation across Mon..Sat (e.g. Saturday > 12:30 rejected while Monday preserved)
        try:
            api.save_single_day_assignments("Saturday", {
                "assignments": [{
                    "id": "SAT_BAD",
                    "division_id": "SEM5_DIV_A",
                    "session_type": "theory",
                    "subject_code": "22UCSC501",
                    "subject_name": "DBMS",
                    "primary_teacher_id": "T_RGY",
                    "room_id": "HALL_20",
                    "start_slot": 6,
                }]
            })
            raise AssertionError("Saturday 12:30-1:30 must be rejected")
        except HTTPException as exc:
            assert exc.status_code == 422

        # Save valid Saturday disjoint electives, valid ALL-batch Math lab, and batch lab
        api.save_single_day_assignments("Tuesday", {
            "assignments": [{
                "id": "TUE_MATH_ALL",
                "division_id": "SEM1_DIV_A",
                "session_type": "lab",
                "batch_name": "ALL",
                "subject_code": "26UMATCS11",
                "subject_name": "Mathematics-I Laboratory",
                "primary_teacher_id": "T_MATH_A",
                "additional_teacher_1_id": "T_DPB",
                "additional_teacher_2_id": "T_RGS",
                "room_id": "LAB_MATH",
                "start_slot": 4,
            }]
        })
        api.create_elective_group({
            "group_name": "Group 1",
            "elective_type": "department_elective",
            "semester": 5,
            "division_id": "SEM5_DIV_A",
            "shared_divisions": ["SEM5_DIV_A"],
            "subject_code": "22UCSE523",
            "subject_name": "Digital Image Processing",
            "student_group": "Group 1",
            "student_allocations": ["SEM5_ELEC1"],
            "teacher_id": "T_VGK",
            "room_id": "HALL_20",
            "day": "Saturday",
            "start_slot": 1,
        })
        api.create_elective_group({
            "group_name": "Group 2",
            "elective_type": "department_elective",
            "semester": 5,
            "division_id": "SEM5_DIV_A",
            "shared_divisions": ["SEM5_DIV_A"],
            "subject_code": "22UCSE521",
            "subject_name": "Internet of Things",
            "student_group": "Group 2",
            "student_allocations": ["SEM5_ELEC2"],
            "teacher_id": "T_NGK",
            "room_id": "HALL_22",
            "day": "Saturday",
            "start_slot": 1,
        })

        # Monday MUST still be preserved (Cross-day verification)
        all_days = api.get_all_day_assignments()
        assert len(all_days["days"]["Monday"]) == 1
        assert len(all_days["days"]["Tuesday"]) == 1

        # Verify catalog save + /api/sdmcet/data reload works with saved dict courses
        api.save_catalog_courses({"courses": [c.model_dump() for c in get_sdmcet_cse_data().courses]})
        merged = api.get_sdmcet_full_data()
        assert len(merged.courses) >= 76

        # TEST 14: Regenerate timetable -> 0 clashes + valid PDF export
        gen = api.generate_timetable()
        assert gen.stats.hard_constraint_violations == 0
        assert gen.stats.total_classes_scheduled == 5  # 1 Mon + 2 Tue lab + 2 Sat electives
        pdf_resp = api.export_timetable_pdf("SEM5_DIV_A")
        assert pdf_resp.media_type == "application/pdf"
        assert pdf_resp.body.startswith(b"%PDF-1.4")
    finally:
        _teardown_isolated_db(*state)


if __name__ == "__main__":
    test_1_to_5_lab_faculty_full_duration_and_intelligence()
    print("PASS: TESTS 1-5 (Main, Add1, Add2 full-duration availability & intelligent team selection)")
    test_6_to_8_all_and_batch_lab_allocation()
    print("PASS: TESTS 6-8 (ALL vs Batch lab allocation, capacity check & ALL-vs-Batch overlap rejection)")
    test_9_workload_accuracy()
    print("PASS: TEST 9 (Main & additional lab faculty workload accuracy)")
    test_10_and_11_curriculum_and_course_sorting()
    print("PASS: TESTS 10-11 (2026-27 First-Year Sem I & II curriculum & descending credit sort)")
    test_12_to_14_global_validation_and_regeneration()
    print("PASS: TESTS 12-14 (Cross-semester, cross-day Mon-Sat validation & zero-clash regeneration)")
    print("\nALL 14 STRICT CAMPUSFLOW VERIFICATION SCENARIOS PASSED!")
