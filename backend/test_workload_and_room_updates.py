"""
Verification suite for:
1. Faculty Management – Display and Edit Faculty Workload (persistence, validation, integration)
2. Dashboard – Room & Lab Management (classrooms, labs, validation, safe delete, persistence)
3. Preservation of existing timetable assignments, generation, and clash detection
"""

import os
import shutil
import sqlite3
import sys
import tempfile

from fastapi import HTTPException

sys.path.insert(0, os.path.dirname(__file__))

import advanced_features as adv
import clash_engine as ce
import main as api


def _setup_copy_of_real_db():
    orig_db = adv.DB_PATH
    orig_latest = api.LATEST_TIMETABLE
    orig_req = api.LATEST_REQUEST_DATA

    td = tempfile.mkdtemp(prefix="campusflow_wl_rm_")
    tmp_db = os.path.join(td, "campusflow_admin.db")
    shutil.copy2(orig_db, tmp_db)

    adv.DB_PATH = tmp_db
    adv.connect().close()
    api.LATEST_TIMETABLE = None
    api.LATEST_REQUEST_DATA = None
    return orig_db, orig_latest, orig_req, td, tmp_db


def _teardown(orig_db, orig_latest, orig_req, td, _tmp_db):
    adv.DB_PATH = orig_db
    api.LATEST_TIMETABLE = orig_latest
    api.LATEST_REQUEST_DATA = orig_req
    shutil.rmtree(td, ignore_errors=True)


def test_1_to_3_faculty_workload_display_edit_validation_and_restart():
    state = _setup_copy_of_real_db()
    try:
        # 1. Workload displayed for every faculty member
        res = api.get_all_teacher_workloads()
        workloads = res["workloads"]
        merged = api._get_merged_data()
        assert len(workloads) == len(merged.teachers)
        assert all(
            {"teacher_id", "faculty", "assigned_hours", "assigned_sessions", "max_weekly_hours", "max_daily_hours", "concession_hours", "remaining_weekly_hours"} <= set(w.keys())
            for w in workloads
        )

        target_before = next(t for t in merged.teachers if t.id == "T_SMJ")
        orig_name = target_before.name
        orig_dept = target_before.department
        orig_email = target_before.email

        # Validation: reject invalid / negative / zero values
        for bad_payload in [
            {"max_weekly_hours": -5, "max_daily_hours": 4},
            {"max_weekly_hours": 0, "max_daily_hours": 4},
            {"max_weekly_hours": 10, "max_daily_hours": -1},
            {"max_weekly_hours": 4, "max_daily_hours": 6},
            {"max_weekly_hours": "abc", "max_daily_hours": 4},
            {"max_weekly_hours": 14, "max_daily_hours": 4, "concession_hours": -2},
        ]:
            raised = False
            try:
                api.update_teacher_workload("T_SMJ", bad_payload)
            except HTTPException as exc:
                raised = True
                assert exc.status_code == 422
            assert raised, f"Invalid workload payload should be rejected: {bad_payload}"

        # 2. Edit & save faculty workload permanently without mutating identity fields
        upd = api.update_teacher_workload("T_SMJ", {
            "max_weekly_hours": 20,
            "max_daily_hours": 5,
            "concession_hours": 2,
        })
        assert upd["status"] == "saved"
        t_upd = upd["teacher"]
        assert t_upd["id"] == "T_SMJ"
        assert t_upd["name"] == orig_name
        assert t_upd["department"] == orig_dept
        assert t_upd["email"] == orig_email
        assert t_upd["max_weekly_hours"] == 20
        assert t_upd["max_daily_hours"] == 5
        assert t_upd["concession_hours"] == 2

        # 3. Simulate backend restart: wipe in-memory globals and reload from DB
        api.LATEST_REQUEST_DATA = None
        api.LATEST_TIMETABLE = None

        reloaded_data = api.get_sdmcet_full_data()
        t_after = next(t for t in reloaded_data.teachers if t.id == "T_SMJ")
        assert t_after.max_weekly_hours == 20
        assert t_after.max_daily_hours == 5
        assert t_after.concession_hours == 2
        assert t_after.name == orig_name and t_after.department == orig_dept

        wl_after = api.get_all_teacher_workloads()["workloads"]
        smj_wl = next(w for w in wl_after if w["teacher_id"] == "T_SMJ")
        assert smj_wl["max_weekly_hours"] == 20
        assert smj_wl["max_daily_hours"] == 5
        assert smj_wl["concession_hours"] == 2

        # Verify allocation & clash detection consume the updated workload
        api.update_teacher_workload("T_SMJ", {"max_weekly_hours": 1, "max_daily_hours": 1, "concession_hours": 0})
        analysis = ce.detect_global_clashes(api._get_merged_data())
        if smj_wl["assigned_hours"] > 1:
            assert any(
                c["clash_type"] == "faculty_weekly_overload" and c.get("teacher_id") == "T_SMJ"
                for c in analysis["clashes"]
            ), "Updated tighter workload limit must reflect in global clash detection!"
        print("[PASS] TESTS 1-3: Faculty workload display, edit, validation, restart persistence & clash integration verified")
    finally:
        _teardown(*state)


def test_4_to_9_room_lab_crud_persistence_preservation_and_generation():
    state = _setup_copy_of_real_db()
    try:
        tmp_db = state[4]
        conn = sqlite3.connect(tmp_db)
        day_count_before = conn.execute("SELECT COUNT(*) FROM day_assignments").fetchone()[0]
        eg_count_before = conn.execute("SELECT COUNT(*) FROM elective_groups").fetchone()[0]
        conn.close()
        assert day_count_before > 0 and eg_count_before > 0

        # 4. Add, edit, view Classrooms + duplicate & invalid capacity checks
        c_res = api.create_room({
            "name": "Hall No. 99",
            "type": "theory",
            "capacity": 72,
            "department": "CSE",
            "building": "CSE Annex",
            "facilities": "Smart Board, Projector",
            "active": True,
        })
        assert c_res["status"] == "created"
        class_id = c_res["room"]["id"]

        # Duplicate room name rejected
        dup_raised = False
        try:
            api.create_room({"name": "hall no. 99", "type": "theory", "capacity": 60})
        except HTTPException as exc:
            dup_raised = True
            assert exc.status_code == 409
        assert dup_raised, "Duplicate room name must be rejected!"

        # Invalid capacity rejected
        for bad_cap in [0, -10, "invalid", 1500]:
            cap_raised = False
            try:
                api.create_room({"name": "Bad Cap Room", "type": "theory", "capacity": bad_cap})
            except HTTPException as exc:
                cap_raised = True
                assert exc.status_code == 422
            assert cap_raised, f"Invalid capacity {bad_cap} should fail!"

        # Edit classroom
        u_cls = api.update_room(class_id, {"name": "Hall No. 99A", "type": "theory", "capacity": 80})
        assert u_cls["room"]["name"] == "Hall No. 99A" and u_cls["room"]["capacity"] == 80

        # 5. Add, edit, view Laboratories
        l_res = api.create_room({
            "name": "GenAI Research Lab",
            "type": "lab",
            "capacity": 35,
            "department": "CSE",
            "building": "CSE 3rd Floor",
            "facilities": "35 GPU Workstations",
            "active": True,
        })
        assert l_res["status"] == "created"
        lab_id = l_res["room"]["id"]
        u_lab = api.update_room(lab_id, {"name": "GenAI & Cloud Lab", "type": "lab", "capacity": 42})
        assert u_lab["room"]["type"] == "lab" and u_lab["room"]["capacity"] == 42

        # Duplicate name check on update too
        dup_upd = False
        try:
            api.update_room(lab_id, {"name": "Hall No. 99A"})
        except HTTPException as exc:
            dup_upd = True
            assert exc.status_code == 409
        assert dup_upd, "Updating room to duplicate name must fail!"

        # Safe deletion: assigned room/lab CANNOT be deleted
        del_assigned = False
        try:
            api.delete_room("HALL_18")
        except HTTPException as exc:
            del_assigned = True
            assert exc.status_code == 409
        assert del_assigned, "Deleting actively assigned HALL_18 must be blocked!"

        # Unassigned new room/lab CAN be safely deleted when checked
        del_tmp = api.delete_room(lab_id)
        assert del_tmp["status"] == "deleted"

        # Recreate lab to test restart persistence
        l_res2 = api.create_room({"id": "LAB_GENAI_PERSIST", "name": "GenAI Persisted Lab", "type": "lab", "capacity": 40})
        assert l_res2["room"]["id"] == "LAB_GENAI_PERSIST"

        # 6. Simulate backend restart
        api.LATEST_REQUEST_DATA = None
        api.LATEST_TIMETABLE = None
        reloaded_rooms = api.list_all_rooms(include_inactive=True)
        assert any(r["id"] == class_id and r["name"] == "Hall No. 99A" and r["capacity"] == 80 for r in reloaded_rooms)
        assert any(r["id"] == "LAB_GENAI_PERSIST" and r["type"] == "lab" and r["capacity"] == 40 for r in reloaded_rooms)

        # 7. Existing timetable assignments not lost or changed
        conn = sqlite3.connect(tmp_db)
        day_count_after = conn.execute("SELECT COUNT(*) FROM day_assignments").fetchone()[0]
        eg_count_after = conn.execute("SELECT COUNT(*) FROM elective_groups").fetchone()[0]
        conn.close()
        assert day_count_after == day_count_before
        assert eg_count_after == eg_count_before

        # 8. Timetable generation & clash detection still work cleanly
        gen = api.generate_timetable(None)
        assert gen.status == "success"
        assert len(gen.schedule) >= 180
        assert gen.stats.hard_constraint_violations == 0

        # Also check lab cannot be assigned to a non-lab room
        bad_lab_rm = False
        try:
            api.create_laboratory_assignment({
                "division_id": "SEM5_DIV_A",
                "batch_name": "A1",
                "course_id": "S5A_PYTHONLAB",
                "room_id": class_id,
                "day": "Wednesday",
                "slot_id": 8,
                "duration_hours": 2,
                "primary_teacher_id": "T_IU",
                "additional_teacher_1_id": "T_SDP",
                "additional_teacher_2_id": "T_RGY",
            })
        except HTTPException as exc:
            bad_lab_rm = True
            assert exc.status_code == 422
        assert bad_lab_rm, "Laboratory must reject non-laboratory room!"

        # 9. Existing faculty catalog endpoint works cleanly too
        cur_teachers = [t.model_dump() for t in api.get_sdmcet_full_data().teachers]
        cat_res = api.save_catalog_teachers({"teachers": cur_teachers})
        assert cat_res["status"] == "saved" and cat_res["count"] == len(cur_teachers)

        print("[PASS] TESTS 4-9: Classroom/Lab CRUD, validation, safe delete, restart persistence, data preservation & generation verified")
    finally:
        _teardown(*state)


if __name__ == "__main__":
    test_1_to_3_faculty_workload_display_edit_validation_and_restart()
    test_4_to_9_room_lab_crud_persistence_preservation_and_generation()
    print("\nALL WORKLOAD & ROOM/LAB MANAGEMENT TESTS PASSED!")
