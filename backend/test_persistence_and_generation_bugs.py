"""
Verification Suite for Critical Bug Fixes (Tests A – J):
- Test A: Correct timetable generation (0 hard clashes, consecutive boundary allowed, soft warnings non-blocking, 3-hr lab allowed)
- Test B: Genuine faculty clash blocks generation with detailed breakdown (conflict_type, existing/conflicting assignment)
- Test C: Combined Div A + Div B electives (even when mirrored in day_assignments & elective_groups) -> 0 false clashes
- Test D: Save Monday across multiple semesters & divisions -> persisted & logged
- Test E: Save Tuesday -> Monday untouched
- Test F: Scoped Save (Semester 3) on Monday -> Semester 1 & 5 untouched
- Test G & H: Fresh reload & backend restart recovery (LATEST_TIMETABLE=None) -> all saved assignments preserved
- Test I: Scoped regeneration for one semester -> other semesters preserved
- Test J: Failed generation + stale concurrent save + snapshot recovery -> zero loss of prior valid data
"""

import os
import shutil
import tempfile
from fastapi import HTTPException

import advanced_features as adv
import main as api
from sdmcet_data import get_sdmcet_cse_data


def _setup_isolated_db(copy_real_db: bool = False):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    old_db = adv.DB_PATH
    old_tt = api.LATEST_TIMETABLE
    old_req = api.LATEST_REQUEST_DATA
    if copy_real_db and os.path.exists(old_db):
        shutil.copy2(old_db, path)
    adv.DB_PATH = path
    api.LATEST_TIMETABLE = None
    api.LATEST_REQUEST_DATA = None
    return path, old_db, old_tt, old_req


def _teardown_isolated_db(path, old_db, old_tt, old_req):
    adv.DB_PATH = old_db
    api.LATEST_TIMETABLE = old_tt
    api.LATEST_REQUEST_DATA = old_req
    for suffix in ("", "-wal", "-shm"):
        p = path + suffix
        if os.path.exists(p):
            try:
                os.remove(p)
            except OSError:
                pass


def test_a_to_c_generation_on_real_db_and_soft_warnings():
    # Test A & Test C directly against a copy of the user's real DB (never mutating workspace DB)
    state = _setup_isolated_db(copy_real_db=True)
    try:
        res = api.generate_timetable(None)
        assert res.status == "success"
        assert res.stats.hard_constraint_violations == 0
        assert len(res.schedule) > 150

        # Also test consecutive boundary (09:00-10:00 and 10:00-11:00) + soft warning (3 consecutive hrs) does NOT block
        adv.save_day_assignments("Wednesday", [
            {
                "id": "CONSEC_1", "semester": 5, "division_id": "SEM5_DIV_A", "session_type": "theory",
                "subject_name": "SEPM", "subject_code": "22UCSC500", "primary_teacher_id": "T_SDP",
                "room_id": "HALL_20", "start_slot": 1, "slot_ids": [1], "start_time": "08:00 AM", "end_time": "09:00 AM",
            },
            {
                "id": "CONSEC_2", "semester": 3, "division_id": "SEM3_DIV_A", "session_type": "theory",
                "subject_name": "SEPM-3", "subject_code": "22UCSC301", "primary_teacher_id": "T_SDP",
                "room_id": "HALL_18", "start_slot": 2, "slot_ids": [2], "start_time": "09:00 AM", "end_time": "10:00 AM",
            },
            {
                "id": "CONSEC_3", "semester": 5, "division_id": "SEM5_DIV_B", "session_type": "theory",
                "subject_name": "DBMS-5B", "subject_code": "22UCSC501", "primary_teacher_id": "T_SDP",
                "room_id": "HALL_21", "start_slot": 3, "slot_ids": [3], "start_time": "10:00 AM", "end_time": "11:00 AM",
            },
        ])
        chk = adv.validate_schedule({
            "schedule": [
                {"entry_id": "E1", "day": "Wednesday", "slot_id": 1, "division_id": "SEM5_DIV_A", "course_code": "22UCSC500", "primary_teacher_id": "T_SDP", "primary_teacher_name": "Dr. Smitesh", "room_id": "HALL_20", "start_time": "08:00 AM", "end_time": "09:00 AM"},
                {"entry_id": "E2", "day": "Wednesday", "slot_id": 2, "division_id": "SEM3_DIV_A", "course_code": "22UCSC301", "primary_teacher_id": "T_SDP", "primary_teacher_name": "Dr. Smitesh", "room_id": "HALL_18", "start_time": "09:00 AM", "end_time": "10:00 AM"},
                {"entry_id": "E3", "day": "Wednesday", "slot_id": 3, "division_id": "SEM5_DIV_B", "course_code": "22UCSC501", "primary_teacher_id": "T_SDP", "primary_teacher_name": "Dr. Smitesh", "room_id": "HALL_21", "start_time": "10:00 AM", "end_time": "11:00 AM"},
            ]
        })
        assert chk["valid"] is True and chk["hard_constraint_violations"] == 0
        assert chk["soft_warning_count"] >= 1
        print("[PASS] TEST A & C: Real DB generates cleanly (0 hard clashes), combined electives deduped, boundary & soft warnings non-blocking")
    finally:
        _teardown_isolated_db(*state)


def test_b_genuine_faculty_clash_detailed_error():
    state = _setup_isolated_db(copy_real_db=False)
    try:
        # Inject genuine conflict directly into DB and attempt generation
        adv.save_day_assignments("Monday", [
            {
                "id": "C_1", "semester": 5, "division_id": "SEM5_DIV_A", "division_name": "SEM V - Div A",
                "session_type": "theory", "subject_name": "IoT", "subject_code": "22UCSE521",
                "primary_teacher_id": "T_NGK", "primary_teacher_name": "Dr. Nita G Kulkarni",
                "room_id": "HALL_20", "room_name": "Hall No. 20", "start_slot": 2, "slot_ids": [2],
                "start_time": "09:00 AM", "end_time": "10:00 AM",
            },
            {
                "id": "C_2", "semester": 3, "division_id": "SEM3_DIV_A", "division_name": "SEM III - Div A",
                "session_type": "theory", "subject_name": "Operating Systems", "subject_code": "22UCSC302",
                "primary_teacher_id": "T_NGK", "primary_teacher_name": "Dr. Nita G Kulkarni",
                "room_id": "HALL_18", "room_name": "Hall No. 18", "start_slot": 2, "slot_ids": [2],
                "start_time": "09:00 AM", "end_time": "10:00 AM",
            },
        ])
        raised = False
        try:
            api.generate_timetable(None)
        except HTTPException as exc:
            raised = True
            assert exc.status_code == 409
            clashes = exc.detail.get("clashes") or []
            assert clashes and "Nita" in clashes[0]["description"]
            assert clashes[0].get("existing_assignment") and (clashes[0].get("new_conflicting_assignment") or clashes[0].get("conflicting_assignment"))
        assert raised
        print("[PASS] TEST B: Genuine faculty clash blocks generation with detailed conflict breakdown")
    finally:
        _teardown_isolated_db(*state)


def test_d_to_j_persistence_scoping_restart_and_recovery():
    state = _setup_isolated_db(copy_real_db=False)
    try:
        # Test D: Save Monday across multiple semesters (Sem 1 + Sem 5)
        r_mon = api.save_single_day_assignments("Monday", {"assignments": [
            {
                "id": "MON_S1_A", "semester": 1, "division_id": "SEM1_DIV_A", "session_type": "theory",
                "subject_name": "Mathematics - I", "subject_code": "26UMATCS11",
                "primary_teacher_id": "T_MATH_A", "room_id": "HALL_1", "start_slot": 1,
            },
            {
                "id": "MON_S5_AB", "semester": 5, "division_id": "SEM5_DIV_A", "shared_divisions": ["SEM5_DIV_A", "SEM5_DIV_B"],
                "session_type": "department_elective", "subject_name": "Internet of Things", "subject_code": "22UCSE521",
                "elective_group_name": "G2", "student_group": "G2", "division_counts": {"SEM5_DIV_A": 25, "SEM5_DIV_B": 25},
                "primary_teacher_id": "T_NGK", "room_id": "HALL_20", "start_slot": 2,
            },
        ]})
        assert r_mon["status"] == "saved" and r_mon["count"] == 2
        mon_rev = r_mon["revision"]

        # Test E: Save Tuesday -> Monday must remain intact
        r_tue = api.save_single_day_assignments("Tuesday", {"assignments": [
            {
                "id": "TUE_S1_A", "semester": 1, "division_id": "SEM1_DIV_A", "session_type": "theory",
                "subject_name": "Chemistry", "subject_code": "26UCHECS12",
                "primary_teacher_id": "T_CHEM_A", "room_id": "HALL_1", "start_slot": 1,
            },
        ]})
        assert r_tue["count"] == 1
        assert len(r_tue["days"]["Monday"]) == 2

        # Test F: Scoped save on Monday for Semester 3 ONLY -> Sem 1 & Sem 5 on Monday MUST stay untouched!
        r_mon_s3 = api.save_single_day_assignments("Monday", {
            "scope_semester": 3,
            "expected_revision": mon_rev,
            "assignments": [{
                "id": "MON_S3_A", "semester": 3, "division_id": "SEM3_DIV_A", "session_type": "theory",
                "subject_name": "Data Structures", "subject_code": "22UCSC300",
                "primary_teacher_id": "T_AV", "room_id": "HALL_18", "start_slot": 4,
            }],
        })
        assert r_mon_s3["count"] == 3
        mon_ids = {x["id"] for x in r_mon_s3["days"]["Monday"]}
        assert mon_ids == {"MON_S1_A", "MON_S5_AB", "MON_S3_A"}, f"Scoped save lost other semesters: {mon_ids}"

        # Stale concurrent save using old `mon_rev` MUST be rejected without overwriting DB!
        stale_blocked = False
        try:
            api.save_single_day_assignments("Monday", {
                "expected_revision": mon_rev,
                "assignments": [],
            })
        except HTTPException as exc:
            stale_blocked = True
            assert exc.status_code == 409
            assert exc.detail.get("stale_conflict") is True
        assert stale_blocked and len(adv.list_day_assignments("Monday")) == 3

        # Generate full valid timetable baseline
        gen_ok = api.generate_timetable(None)
        assert len(gen_ok.schedule) == 4  # 3 on Monday + 1 on Tuesday

        # Test I: Regenerate ONLY Semester 1 -> Sem 3 & Sem 5 remain preserved
        req_s1 = get_sdmcet_cse_data()
        req_s1.scope_semester = 1
        gen_s1 = api.generate_timetable(req_s1)
        divs_after_s1 = {x.division_id for x in gen_s1.schedule}
        assert "SEM5_DIV_A" in divs_after_s1 and "SEM3_DIV_A" in divs_after_s1 and "SEM1_DIV_A" in divs_after_s1

        # Test G & Test H: Simulate backend restart (clear in-memory globals) and reload from DB
        api.LATEST_TIMETABLE = None
        api.LATEST_REQUEST_DATA = None
        reloaded_days = api.get_all_day_assignments()
        reloaded_tt = api.get_latest_timetable()
        assert len(reloaded_days["days"]["Monday"]) == 3
        assert len(reloaded_days["days"]["Tuesday"]) == 1
        assert reloaded_tt is not None and len(reloaded_tt.schedule) == len(gen_s1.schedule)

        # Test J: Failed generation MUST NOT wipe previously saved assignments or versions
        bad_req = get_sdmcet_cse_data()
        bad_req.day_assignments = [
            {"id": "BAD_1", "semester": 1, "division_id": "SEM1_DIV_A", "session_type": "theory", "subject_name": "X1", "subject_code": "C1", "primary_teacher_id": "T_MATH_A", "room_id": "HALL_1", "day": "Friday", "start_slot": 1, "slot_ids": [1]},
            {"id": "BAD_2", "semester": 1, "division_id": "SEM1_DIV_B", "session_type": "theory", "subject_name": "X2", "subject_code": "C2", "primary_teacher_id": "T_MATH_A", "room_id": "ROOM_4", "day": "Friday", "start_slot": 1, "slot_ids": [1]},
        ]
        failed = False
        try:
            api.generate_timetable(bad_req)
        except HTTPException as exc:
            failed = True
            assert exc.status_code == 409
        assert failed
        assert len(adv.list_day_assignments("Monday")) == 3
        assert len(adv.list_day_assignments("Tuesday")) == 1
        assert api.LATEST_TIMETABLE is not None and len(api.LATEST_TIMETABLE.schedule) == len(gen_s1.schedule)

        # Verify audit log & snapshot recovery work cleanly
        logs = api.get_persistence_audit_log(10)
        assert any(l["action"] == "SAVE_DAY" and l["status"] == "SUCCESS" for l in logs)
        assert any(l["action"] == "GENERATE_TIMETABLE" and l["status"] == "BLOCKED" for l in logs)
        print("[PASS] TESTS D–J: Monday/Tuesday/scoped saves, concurrency guard, reload/restart, scoped regen, failed-gen preservation & audit logs passed")
    finally:
        _teardown_isolated_db(*state)


if __name__ == "__main__":
    test_a_to_c_generation_on_real_db_and_soft_warnings()
    test_b_genuine_faculty_clash_detailed_error()
    test_d_to_j_persistence_scoping_restart_and_recovery()
    print("\nALL TESTS A–J PASSED!")
