"""
SDMCET CSE Timetable Generator - FastAPI Server
REST API for AI-driven timetable generation, multi-view queries, dynamic reallocation, and CSV export.
"""

import sys

try:
    from fastapi import Body, FastAPI, HTTPException, Response
    from fastapi.responses import HTMLResponse
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
except ImportError:
    print("\n" + "!" * 70)
    print(" [SDMCET Timetable Backend] FastAPI or Uvicorn not installed yet!")
    print(" Please install required dependencies by running:")
    print("     pip install -r requirements.txt")
    print("!" * 70 + "\n")
    sys.exit(1)

from typing import Optional, Dict, List, Any
import io
import csv

from models import (
    TimetableRequest, TimetableResponse, ScheduledClass,
    DynamicReallocationRequest, DynamicReallocationResponse, Course, Teacher, Room
)
from sdmcet_data import get_sdmcet_cse_data, get_official_first_year_scheme
from solver import SDMCETTimetableCSPSolver
from dynamic_engine import DynamicReallocationEngine
from grid_html import get_grid_html
from pdf_export import build_official_sdmcet_pdf
import advanced_features as adv
import clash_engine as ce

LATEST_TIMETABLE = None
LATEST_REQUEST_DATA = None


def _get_merged_data(include_sem2: bool = False) -> TimetableRequest:
    data = get_sdmcet_cse_data(include_sem2=include_sem2)
    saved_teachers = adv.get_catalog_state("teachers")
    if saved_teachers:
        data.teachers = [Teacher(**t) for t in saved_teachers]
    saved_courses = adv.get_catalog_state("courses")
    if saved_courses:
        saved_objs = [Course(**c) if isinstance(c, dict) else c for c in saved_courses]
        existing_ids = {c.id: c for c in saved_objs}
        if include_sem2:
            for c in data.courses:
                existing_ids.setdefault(c.id, c)
        data.courses = list(existing_ids.values())
    saved_rooms = adv.get_catalog_state("rooms")
    if saved_rooms:
        room_objs = [Room(**r) if isinstance(r, dict) else r for r in saved_rooms]
        data.rooms = room_objs
    return data

app = FastAPI(
    title="SDMCET CSE AI Timetable Generator API",
    description="Constraint Satisfaction AI Timetable Generator for SDM College of Engineering & Technology (Semesters I, III, V, VII)",
    version="2.0.0"
)

# CORS middleware for frontend connection (React, Next.js, Vite, etc.)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/grid", response_class=HTMLResponse)
@app.get("/view", response_class=HTMLResponse)
def view_interactive_timetable_grid():
    """
    Renders an interactive, visual timetable grid with division dropdowns,
    color-coded badges, 0-clash statistics, and instant CSV export!
    """
    data = get_sdmcet_cse_data()
    solver = SDMCETTimetableCSPSolver(data)
    response = solver.solve()
    return HTMLResponse(content=get_grid_html(response.dict()))


@app.get("/")
def root():
    return {
        "institution": "SDM College of Engineering and Technology (SDMCET), Dharwad",
        "department": "Department of Computer Science & Engineering",
        "academic_year": "ODD AY 2026-27",
        "semesters_supported": ["SEM I (Div A & B)", "SEM III (Div A & B)", "SEM V (Div A & B)", "SEM VII (Div A & B)"],
        "system": "AI-Enabled Dynamic Timetable Generator",
        "status": "online",
        "docs_url": "/docs"
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "engine": "SDMCET CSP Heuristic Solver",
        "clash_guarantee": "0 hard-constraint clashes guaranteed"
    }


@app.get("/api/sdmcet/data", response_model=TimetableRequest)
def get_sdmcet_full_data(include_sem2: bool = False):
    """
    Returns authentic SDMCET CSE dataset directly parsed from official department timetables:
    - Faculty Roster (Dr. U P Kulkarni, Dr. S M Joshi, Dr. R G Yadawad, etc.)
    - All Semesters & Divisions (Sem 1, 3, 5, 7 - Div A & B, plus optional Sem 2 physics cycle)
    - Lecture Halls (Hall 1, 18, 19, 20, 21, 22, Seminar Hall)
    - Specialized Computer & Science Labs
    - Exact L-T-P syllabus hours & 3-batch lab rotation structure
    """
    return _get_merged_data(include_sem2=include_sem2)


@app.get("/api/sdmcet/curriculum-schemes")
def get_sdmcet_curriculum_schemes():
    """Return official SDMCET 2026-27 Semester I & II curriculum schemes verified from the official syllabus PDF."""
    return get_official_first_year_scheme()


@app.put("/api/admin/catalog/courses")
def save_catalog_courses(payload: Dict[str, Any]):
    global LATEST_REQUEST_DATA
    courses_raw = payload.get("courses")
    if not isinstance(courses_raw, list):
        raise HTTPException(status_code=422, detail="courses list is required")
    validated = [Course(**c).model_dump() for c in courses_raw]
    adv.save_catalog_state("courses", validated)
    LATEST_REQUEST_DATA = _get_merged_data()
    return {"status": "saved", "count": len(validated), "courses": validated}


def _validate_teacher_workload_values(max_weekly: Any, max_daily: Any, concession: Any = 0) -> tuple[int, int, int]:
    try:
        if isinstance(max_weekly, bool) or isinstance(max_daily, bool) or isinstance(concession, bool):
            raise ValueError("Boolean not allowed")
        w = int(max_weekly)
        d = int(max_daily)
        c = int(concession if concession is not None else 0)
        if str(max_weekly).strip() == "" or str(max_daily).strip() == "":
            raise ValueError("Empty value")
        if float(max_weekly) != w or float(max_daily) != d or (concession is not None and str(concession).strip() != "" and float(concession) != c):
            raise ValueError("Whole hours required")
    except (ValueError, TypeError):
        raise HTTPException(status_code=422, detail="Workload values must be valid whole numbers.")
    if w <= 0 or w > 48:
        raise HTTPException(status_code=422, detail="Weekly workload limit must be between 1 and 48 hours.")
    if d <= 0 or d > 12:
        raise HTTPException(status_code=422, detail="Daily workload limit must be between 1 and 12 hours.")
    if d > w:
        raise HTTPException(status_code=422, detail="Daily workload limit cannot exceed weekly workload limit.")
    if c < 0 or c > 24:
        raise HTTPException(status_code=422, detail="Concession hours must be between 0 and 24.")
    return w, d, c


def _compute_live_teacher_workloads(data: TimetableRequest) -> List[Dict[str, Any]]:
    records = ce.collect_global_records(data)
    saved_loads = {row["teacher_id"]: row for row in ce.compute_faculty_workload(data, records)}

    gen_hours: Dict[str, int] = {}
    gen_sessions: Dict[str, set] = {}
    latest_tt = LATEST_TIMETABLE
    if latest_tt is None:
        lv = adv.get_latest_version()
        if lv and lv.get("payload"):
            latest_tt = lv["payload"]
    if latest_tt is not None:
        sched = latest_tt.model_dump().get("schedule", []) if hasattr(latest_tt, "model_dump") else (latest_tt.get("schedule", []) if isinstance(latest_tt, dict) else [])
        for item in sched:
            tids = {item.get("primary_teacher_id")} | set(item.get("secondary_teacher_ids") or [])
            sess_key = (
                item.get("day"),
                item.get("course_id") or item.get("course_code"),
                item.get("division_id"),
                item.get("batch_name"),
            )
            for tid in tids:
                if tid:
                    gen_hours[tid] = gen_hours.get(tid, 0) + 1
                    gen_sessions.setdefault(tid, set()).add(sess_key)

    out: List[Dict[str, Any]] = []
    for t in data.teachers:
        sv = saved_loads.get(t.id, {})
        assigned_hrs = int(sv.get("hours", 0))
        assigned_sess = int(sv.get("sessions", 0))
        gh = int(gen_hours.get(t.id, 0))
        gs = len(gen_sessions.get(t.id, set()))
        max_w = int(getattr(t, "max_weekly_hours", 16) or 16)
        max_d = int(getattr(t, "max_daily_hours", 4) or 4)
        conc = int(getattr(t, "concession_hours", 0) or 0)
        rem = max(0, max_w - assigned_hrs)
        out.append({
            "teacher_id": t.id,
            "faculty": t.name,
            "designation": t.designation or "Faculty",
            "department": t.department,
            "assigned_hours": assigned_hrs,
            "assigned_sessions": assigned_sess,
            "generated_hours": gh,
            "generated_sessions": gs,
            "max_weekly_hours": max_w,
            "max_daily_hours": max_d,
            "concession_hours": conc,
            "remaining_weekly_hours": rem,
            "overloaded": assigned_hrs > max_w,
        })
    return out


@app.put("/api/admin/catalog/teachers")
def save_catalog_teachers(payload: Dict[str, Any]):
    global LATEST_REQUEST_DATA
    teachers_raw = payload.get("teachers")
    if not isinstance(teachers_raw, list):
        raise HTTPException(status_code=422, detail="teachers list is required")
    validated = []
    for t in teachers_raw:
        obj = Teacher(**t)
        w, d, c = _validate_teacher_workload_values(obj.max_weekly_hours, obj.max_daily_hours, obj.concession_hours)
        obj.max_weekly_hours = w
        obj.max_daily_hours = d
        obj.concession_hours = c
        validated.append(obj.model_dump())
    adv.save_catalog_state("teachers", validated)
    LATEST_REQUEST_DATA = _get_merged_data()
    return {"status": "saved", "count": len(validated), "teachers": validated}


@app.get("/api/admin/teachers/workload")
def get_all_teacher_workloads():
    data = LATEST_REQUEST_DATA or _get_merged_data()
    return {
        "status": "ok",
        "workloads": _compute_live_teacher_workloads(data),
    }


@app.put("/api/admin/teachers/{teacher_id}/workload")
def update_teacher_workload(teacher_id: str, payload: Dict[str, Any]):
    global LATEST_REQUEST_DATA
    if "max_weekly_hours" not in payload:
        raise HTTPException(status_code=422, detail="max_weekly_hours is required")
    with adv.atomic_db_lock():
        data = LATEST_REQUEST_DATA or _get_merged_data()
        idx = next((i for i, t in enumerate(data.teachers) if t.id == teacher_id), None)
        if idx is None:
            raise HTTPException(status_code=404, detail=f"Faculty member '{teacher_id}' not found")

        cur = data.teachers[idx]
        w, d, c = _validate_teacher_workload_values(
            payload.get("max_weekly_hours"),
            payload.get("max_daily_hours", cur.max_daily_hours),
            payload.get("concession_hours", cur.concession_hours),
        )
        # Preserve faculty identity, designation, department, email, eligible_subjects strictly
        updated_teacher = cur.model_copy(update={
            "max_weekly_hours": w,
            "max_daily_hours": d,
            "concession_hours": c,
        })
        teachers_list = list(data.teachers)
        teachers_list[idx] = updated_teacher
        dumped = [t.model_dump() for t in teachers_list]
        adv.save_catalog_state("teachers", dumped)
        LATEST_REQUEST_DATA = _get_merged_data()
        adv.log_audit(
            "UPDATE_TEACHER_WORKLOAD",
            scope=f"teacher:{teacher_id}",
            affected_count=1,
            status="SUCCESS",
            details=f"name={cur.name}, max_weekly_hours={w}, max_daily_hours={d}, concession_hours={c}",
        )
        workloads = _compute_live_teacher_workloads(LATEST_REQUEST_DATA)
        analysis = ce.analyze_and_propose_resolutions(LATEST_REQUEST_DATA)
        return {
            "status": "saved",
            "teacher": updated_teacher.model_dump(),
            "teachers": dumped,
            "workloads": workloads,
            "validation": analysis,
        }


# ---------------------------------------------------------------------------
# Persistent Room Management (Add, Edit, Activate/Deactivate, Delete)
# ---------------------------------------------------------------------------
def _persist_rooms(rooms_list: List[Room]) -> List[Dict[str, Any]]:
    global LATEST_REQUEST_DATA
    dumped = [r.model_dump() if hasattr(r, "model_dump") else dict(r) for r in rooms_list]
    adv.save_catalog_state("rooms", dumped)
    LATEST_REQUEST_DATA = _get_merged_data()
    return dumped


@app.get("/api/admin/rooms")
def list_all_rooms(include_inactive: bool = True):
    data = LATEST_REQUEST_DATA or _get_merged_data()
    out = [r.model_dump() for r in data.rooms]
    if not include_inactive:
        out = [r for r in out if r.get("active", True)]
    return out


def _parse_valid_room_capacity(raw_cap: Any) -> int:
    try:
        if isinstance(raw_cap, bool) or raw_cap is None or str(raw_cap).strip() == "":
            raise ValueError("Missing capacity")
        cap = int(raw_cap)
        if float(raw_cap) != cap:
            raise ValueError("Whole number required")
    except (ValueError, TypeError):
        raise HTTPException(status_code=422, detail="Room capacity must be a valid whole number greater than 0.")
    if cap <= 0 or cap > 1000:
        raise HTTPException(status_code=422, detail="Room capacity must be between 1 and 1000.")
    return cap


def _room_timetable_usage(data: TimetableRequest, room_id: str) -> List[str]:
    used_in: List[str] = []
    for rec in ce.collect_global_records(data):
        if rec.get("room_id") == room_id:
            used_in.append(f"{rec['day']} {rec['division_name']} ({rec['subject_code']})")
    for div in data.divisions:
        if div.default_room_id == room_id:
            used_in.append(f"Default room for {div.name}")
    latest_tt = LATEST_TIMETABLE
    if latest_tt is None:
        lv = adv.get_latest_version()
        if lv and lv.get("payload"):
            latest_tt = lv["payload"]
    if latest_tt is not None:
        sched = latest_tt.model_dump().get("schedule", []) if hasattr(latest_tt, "model_dump") else (latest_tt.get("schedule", []) if isinstance(latest_tt, dict) else [])
        for row in sched:
            if row.get("room_id") == room_id:
                used_in.append(f"Generated: {row.get('day')} {row.get('division_name') or row.get('division_id')} ({row.get('course_code')})")
    return list(dict.fromkeys(used_in))


@app.post("/api/admin/rooms")
def create_room(payload: Dict[str, Any]):
    with adv.atomic_db_lock():
        data = LATEST_REQUEST_DATA or _get_merged_data()
        name = str(payload.get("name") or "").strip()
        if not name:
            raise HTTPException(status_code=422, detail="Room name / number is required")
        rid = str(payload.get("id") or "").strip().upper().replace(" ", "_")
        if not rid:
            import re as _re
            rid = "ROOM_" + _re.sub(r"[^A-Z0-9]+", "_", name.upper()).strip("_")[:16]
        if any(r.id.upper() == rid.upper() or r.name.strip().lower() == name.lower() for r in data.rooms):
            raise HTTPException(status_code=409, detail=f"Room '{name}' ({rid}) already exists")
        rtype = str(payload.get("type") or "theory").strip().lower()
        if rtype in ("classroom", "lecture_hall"):
            rtype = "theory"
        elif rtype == "laboratory":
            rtype = "lab"
        if rtype not in ("theory", "lab", "seminar_hall", "drawing_hall"):
            raise HTTPException(status_code=422, detail="Room type must be theory (classroom), lab, seminar_hall, or drawing_hall")
        cap = _parse_valid_room_capacity(payload.get("capacity"))
        facs = payload.get("facilities") or []
        if isinstance(facs, str):
            facs = [x.strip() for x in facs.split(",") if x.strip()]
        new_room = Room(
            id=rid,
            name=name,
            type=rtype,
            capacity=cap,
            building=str(payload.get("building") or "CSE Block").strip(),
            department=str(payload.get("department") or "CSE").strip(),
            facilities=list(facs),
            active=bool(payload.get("active", True)),
        )
        rooms_list = list(data.rooms) + [new_room]
        saved = _persist_rooms(rooms_list)
        adv.log_audit("CREATE_ROOM", scope=f"room:{rid}", affected_count=1, status="SUCCESS", details=f"name={name}, type={rtype}, cap={cap}")
        return {"status": "created", "room": new_room.model_dump(), "rooms": saved}


@app.put("/api/admin/rooms/{room_id}")
def update_room(room_id: str, payload: Dict[str, Any]):
    with adv.atomic_db_lock():
        data = LATEST_REQUEST_DATA or _get_merged_data()
        idx = next((i for i, r in enumerate(data.rooms) if r.id == room_id), None)
        if idx is None:
            raise HTTPException(status_code=404, detail=f"Room {room_id} not found")
        cur = data.rooms[idx].model_dump()
        for field in ("name", "type", "building", "department"):
            if field in payload and payload[field] is not None:
                cur[field] = str(payload[field]).strip()
        if not cur["name"]:
            raise HTTPException(status_code=422, detail="Room name cannot be empty")
        if any(r.id != room_id and r.name.strip().lower() == cur["name"].lower() for r in data.rooms):
            raise HTTPException(status_code=409, detail=f"Another room with name '{cur['name']}' already exists.")
        cur_type = cur["type"].lower()
        if cur_type in ("classroom", "lecture_hall"):
            cur_type = "theory"
        elif cur_type == "laboratory":
            cur_type = "lab"
        if cur_type not in ("theory", "lab", "seminar_hall", "drawing_hall"):
            raise HTTPException(status_code=422, detail="Room type must be theory (classroom), lab, seminar_hall, or drawing_hall")
        # Prevent converting an actively assigned room between lab and non-lab incompatibly
        saved_recs = [r for r in ce.collect_global_records(data) if r.get("room_id") == room_id]
        if any(r.get("is_lab") for r in saved_recs) and cur_type != "lab":
            raise HTTPException(status_code=409, detail=f"Cannot change '{cur['name']}' from Laboratory while laboratory sessions are assigned to it.")
        if any((not r.get("is_lab")) and r.get("session_type") != "project" for r in saved_recs) and cur_type == "lab":
            raise HTTPException(status_code=409, detail=f"Cannot change '{cur['name']}' to Laboratory while theory/elective classes are assigned to it.")
        cur["type"] = cur_type
        if "capacity" in payload and payload["capacity"] is not None:
            cur["capacity"] = _parse_valid_room_capacity(payload["capacity"])
        if "facilities" in payload and payload["facilities"] is not None:
            facs = payload["facilities"]
            if isinstance(facs, str):
                facs = [x.strip() for x in facs.split(",") if x.strip()]
            cur["facilities"] = list(facs)
        if "active" in payload and payload["active"] is not None:
            cur["active"] = bool(payload["active"])
        updated = Room(**cur)
        rooms_list = list(data.rooms)
        rooms_list[idx] = updated
        saved = _persist_rooms(rooms_list)
        adv.log_audit("UPDATE_ROOM", scope=f"room:{room_id}", affected_count=1, status="SUCCESS", details=f"name={updated.name}, type={updated.type}, cap={updated.capacity}")
        return {"status": "updated", "room": updated.model_dump(), "rooms": saved}


@app.patch("/api/admin/rooms/{room_id}/status")
def toggle_room_status(room_id: str, payload: Dict[str, Any]):
    return update_room(room_id, {"active": bool(payload.get("active", True))})


@app.delete("/api/admin/rooms/{room_id}")
def delete_room(room_id: str):
    with adv.atomic_db_lock():
        data = LATEST_REQUEST_DATA or _get_merged_data()
        if not any(r.id == room_id for r in data.rooms):
            raise HTTPException(status_code=404, detail=f"Room {room_id} not found")
        # Prevent deleting rooms actively referenced in any saved record, division default, or latest timetable
        used_in = _room_timetable_usage(data, room_id)
        if used_in:
            raise HTTPException(
                status_code=409,
                detail=f"Cannot delete room '{room_id}': currently assigned ({'; '.join(used_in[:3])}). Deactivate it or reassign classes first.",
            )
        rooms_list = [r for r in data.rooms if r.id != room_id]
        saved = _persist_rooms(rooms_list)
        adv.log_audit("DELETE_ROOM", scope=f"room:{room_id}", affected_count=1, status="SUCCESS", details=f"deleted={room_id}")
        return {"status": "deleted", "id": room_id, "rooms": saved}


@app.get("/api/timetable/latest")
def get_latest_timetable():
    global LATEST_TIMETABLE
    if LATEST_TIMETABLE is not None:
        return LATEST_TIMETABLE
    latest_ver = adv.get_latest_version()
    if latest_ver and latest_ver.get("payload"):
        LATEST_TIMETABLE = TimetableResponse(**latest_ver["payload"])
        return LATEST_TIMETABLE
    return None


@app.post("/api/timetable/generate-sdmcet", response_model=TimetableResponse)
def generate_sdmcet_official_timetable():
    """
    Generates the SDMCET CSE timetable strictly from saved admin assignments
    after passing global clash validation.
    """
    with adv.atomic_db_lock():
        data = _get_merged_data()
        day_items = adv.list_day_assignments()
        eg_items = adv.list_elective_groups()
        lab_items = adv.list_lab_assignments()
        data.day_assignments = day_items
        data.elective_groups = eg_items
        data.lab_assignments = lab_items

        records = ce.collect_global_records(data, day_items, eg_items, lab_items)
        if records:
            analysis = ce.analyze_and_propose_resolutions(data, records=records)
            if not analysis["valid"]:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "message": f"Timetable generation blocked: {analysis['hard_clash_count']} unresolved hard clash(es) detected across semesters/electives/labs.",
                        "hard_clash_count": analysis["hard_clash_count"],
                        "summary": analysis["summary"],
                        "clashes": analysis["clashes"],
                        "agent_reasoning_log": analysis["agent_reasoning_log"],
                    },
                )

        solver = SDMCETTimetableCSPSolver(data)
        global LATEST_TIMETABLE, LATEST_REQUEST_DATA
        result = solver.solve()
        result_dict = result.model_dump() if hasattr(result, "model_dump") else result.dict()
        check = adv.validate_schedule(result_dict)
        if not check["valid"]:
            first_v = check["violations"][0] if check["violations"] else {}
            adv.log_audit("GENERATE_OFFICIAL", scope="all", affected_count=0, status="BLOCKED", details=first_v.get("description") or "Validation failed")
            raise HTTPException(
                status_code=409,
                detail={
                    "message": first_v.get("description") or "Timetable generation blocked: genuine hard constraint violations detected.",
                    "hard_clash_count": check["hard_constraint_violations"],
                    "clashes": check["violations"],
                    "violations": check["violations"],
                    "soft_warnings": check.get("soft_warnings", []),
                },
            )
        LATEST_TIMETABLE = result
        LATEST_REQUEST_DATA = data
        adv.save_version(LATEST_TIMETABLE, "Generated SDMCET timetable")
        adv.log_audit("GENERATE_OFFICIAL", scope="all", affected_count=len(result.schedule), status="SUCCESS", details=f"soft_warnings={check.get('soft_warning_count', 0)}")
        return LATEST_TIMETABLE


def _merge_scoped_schedule(baseline_result: TimetableResponse, new_result: TimetableResponse, data: TimetableRequest, scope_semester: Optional[int], scope_division_id: Optional[str]) -> TimetableResponse:
    """Replace ONLY classes belonging to the target semester or division while preserving all other saved/generated classes."""
    div_sem = {d.id: d.semester for d in data.divisions}
    target_divs = set()
    if scope_division_id:
        target_divs.add(scope_division_id)
    elif scope_semester is not None:
        target_divs = {d.id for d in data.divisions if int(d.semester) == int(scope_semester)}

    base_dict = baseline_result.model_dump() if hasattr(baseline_result, "model_dump") else baseline_result.dict()
    new_dict = new_result.model_dump() if hasattr(new_result, "model_dump") else new_result.dict()

    kept = [
        item for item in base_dict.get("schedule", [])
        if item.get("division_id") not in target_divs
        and not any(d in target_divs for d in (item.get("shared_divisions") or []))
    ]
    incoming = [
        item for item in new_dict.get("schedule", [])
        if item.get("division_id") in target_divs
        or any(d in target_divs for d in (item.get("shared_divisions") or []))
    ]
    merged_dict = dict(new_dict)
    merged_dict["schedule"] = kept + incoming
    merged_dict = _rebuild_timetable_views(merged_dict)
    merged_dict.setdefault("stats", {})["total_classes_scheduled"] = len(merged_dict["schedule"])
    merged_dict["stats"]["total_hours_scheduled"] = len(merged_dict["schedule"])
    return TimetableResponse(**merged_dict)


@app.post("/api/timetable/generate", response_model=TimetableResponse)
def generate_timetable(request: Optional[TimetableRequest] = None):
    """
    Timetable Generator:
    Runs complete global clash validation across ALL semesters, divisions,
    batches, rooms, all three laboratory faculty, and elective student groups.
    Blocks generation ONLY on genuine hard clashes (never deletes saved data on failure).
    Supports optional scoped regeneration via request.scope_semester / request.scope_division_id.
    """
    is_dummy_swagger = (
        request is not None and
        request.courses and
        len(request.courses) > 0 and
        (request.courses[0].id == "string" or request.courses[0].name == "string")
    )

    with adv.atomic_db_lock():
        if request is None or not request.courses or is_dummy_swagger:
            data = _get_merged_data()
            if request is not None:
                data.scope_semester = getattr(request, "scope_semester", None)
                data.scope_division_id = getattr(request, "scope_division_id", None)
        else:
            data = request

        db_days = adv.list_day_assignments()
        db_egs = adv.list_elective_groups()
        db_labs = adv.list_lab_assignments()
        has_saved_manual = bool(db_days or db_egs or db_labs)
        if data.day_assignments is None and has_saved_manual:
            data.day_assignments = db_days
        if data.elective_groups is None and has_saved_manual:
            data.elective_groups = db_egs
        if data.lab_assignments is None and has_saved_manual:
            data.lab_assignments = db_labs

        records = ce.collect_global_records(
            data,
            day_assignments=data.day_assignments,
            elective_groups=data.elective_groups,
            lab_assignments=data.lab_assignments,
        )
        soft_warnings = []
        if records:
            analysis = ce.analyze_and_propose_resolutions(data, records=records)
            soft_warnings = analysis.get("soft_warnings", [])
            if not analysis["valid"]:
                adv.log_audit("GENERATE_TIMETABLE", scope="global", affected_count=0, status="BLOCKED", details=analysis["clashes"][0]["description"])
                raise HTTPException(
                    status_code=409,
                    detail={
                        "message": f"Timetable generation blocked: {analysis['clashes'][0]['description']}",
                        "hard_clash_count": analysis["hard_clash_count"],
                        "summary": analysis["summary"],
                        "clashes": analysis["clashes"],
                        "soft_warnings": soft_warnings,
                        "recommendations": analysis.get("recommendations", []),
                        "agent_reasoning_log": analysis["agent_reasoning_log"],
                    },
                )

        solver = SDMCETTimetableCSPSolver(data)
        global LATEST_TIMETABLE, LATEST_REQUEST_DATA
        result = solver.solve()

        # Scoped regeneration: preserve all other semesters & divisions if baseline timetable exists
        scope_sem = getattr(data, "scope_semester", None)
        scope_div = getattr(data, "scope_division_id", None)
        if (scope_sem is not None or scope_div) and (LATEST_TIMETABLE is not None or adv.get_latest_version()):
            baseline = LATEST_TIMETABLE or TimetableResponse(**adv.get_latest_version()["payload"])
            result = _merge_scoped_schedule(baseline, result, data, scope_sem, scope_div)

        result_dict = result.model_dump() if hasattr(result, "model_dump") else result.dict()
        check = adv.validate_schedule(result_dict)
        if not check["valid"]:
            first_v = check["violations"][0] if check["violations"] else {}
            adv.log_audit("GENERATE_TIMETABLE", scope=f"sem:{scope_sem}" if scope_sem else "global", affected_count=0, status="BLOCKED", details=first_v.get("description") or "Hard constraint violation")
            raise HTTPException(
                status_code=409,
                detail={
                    "message": first_v.get("description") or "Timetable generation blocked: hard constraint violations detected in generated schedule.",
                    "hard_clash_count": check["hard_constraint_violations"],
                    "clashes": check["violations"],
                    "violations": check["violations"],
                    "soft_warnings": check.get("soft_warnings", []),
                    "recommendations": check.get("recommendations", []),
                },
            )
        LATEST_TIMETABLE = result
        LATEST_REQUEST_DATA = data
        ver_label = (
            f"Regenerated {scope_div}" if scope_div
            else (f"Regenerated Semester {scope_sem}" if scope_sem is not None else "Generated timetable")
        )
        adv.save_version(LATEST_TIMETABLE, ver_label)
        adv.log_audit("GENERATE_TIMETABLE", scope=ver_label, semester=scope_sem, division_id=scope_div, affected_count=len(result.schedule), status="SUCCESS", details=f"soft_warnings={check.get('soft_warning_count', 0)}")
        return LATEST_TIMETABLE


def _get_or_build_admin_timetable() -> TimetableResponse:
    global LATEST_TIMETABLE, LATEST_REQUEST_DATA
    if LATEST_TIMETABLE is not None:
        return LATEST_TIMETABLE
    latest_ver = adv.get_latest_version()
    if latest_ver and latest_ver.get("payload"):
        LATEST_TIMETABLE = TimetableResponse(**latest_ver["payload"])
        return LATEST_TIMETABLE
    data = LATEST_REQUEST_DATA or _get_merged_data()
    data.day_assignments = adv.list_day_assignments()
    data.elective_groups = adv.list_elective_groups()
    data.lab_assignments = adv.list_lab_assignments()
    LATEST_REQUEST_DATA = data
    LATEST_TIMETABLE = SDMCETTimetableCSPSolver(data).solve()
    return LATEST_TIMETABLE


@app.get("/api/timetable/view/division/{division_id}", response_model=List[ScheduledClass])
def get_division_timetable(division_id: str):
    """Returns timetable filtered specifically for a division (e.g., SEM3_DIV_A, SEM5_DIV_B)."""
    response = _get_or_build_admin_timetable()
    data = LATEST_REQUEST_DATA or get_sdmcet_cse_data()
    if not any(d.id == division_id for d in data.divisions):
        raise HTTPException(status_code=404, detail=f"Division {division_id} not found.")
    return (response.division_view or {}).get(division_id, [])


@app.get("/api/timetable/view/faculty/{teacher_id}", response_model=List[ScheduledClass])
def get_faculty_timetable(teacher_id: str):
    """Returns personal weekly schedule for a specific faculty member."""
    response = _get_or_build_admin_timetable()
    return (response.faculty_view or {}).get(teacher_id, [])


@app.get("/api/timetable/view/room/{room_id}", response_model=List[ScheduledClass])
def get_room_timetable(room_id: str):
    """Returns weekly utilization schedule for a classroom or laboratory."""
    response = _get_or_build_admin_timetable()
    return (response.room_view or {}).get(room_id, [])


@app.get("/api/timetable/view/labs")
def get_lab_allocation_chart():
    """Returns the master laboratory allocation chart across all departments and semesters."""
    response = _get_or_build_admin_timetable()
    return response.lab_allocation_chart


@app.post("/api/timetable/dynamic-reallocate", response_model=DynamicReallocationResponse)
def dynamic_reallocate(request: DynamicReallocationRequest):
    """
    Dynamic AI feature:
    Handles faculty leaves or emergency disruptions in real-time.
    Auto-finds available substitutes from the department without creating clashes.
    """
    engine = DynamicReallocationEngine(request)
    return engine.reallocate()


@app.get("/api/timetable/export/csv")
def export_timetable_csv():
    """Generates and exports the complete timetable as a CSV spreadsheet."""
    response = LATEST_TIMETABLE
    if response is None:
        data = get_sdmcet_cse_data()
        response = SDMCETTimetableCSPSolver(data).solve()

    output = io.StringIO()
    writer = csv.writer(output)
    
    writer.writerow([
        "Entry ID", "Day", "Slot ID", "Time", "Division", "Batch",
        "Course Code", "Course Name", "Faculty", "Room", "Type"
    ])
    
    for c in response.schedule:
        writer.writerow([
            c.entry_id, c.day, c.slot_id, c.time, c.division_name, c.batch_name,
            c.course_code, c.course_name, c.primary_teacher_name, c.room_name,
            c.type.capitalize()
        ])
        
    return Response(
        content=output.getvalue().encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=sdmcet_cse_all_sem_timetable.csv"}
    )


@app.get("/api/timetable/export/pdf/{division_id}")
@app.get("/api/timetable/export/pdf")
def export_timetable_pdf(
    division_id: str = "SEM5_DIV_A",
    academic_year: str = "ODD AY 2026-27",
    wef_date: Optional[str] = None,
):
    """Exports the official SDMCET Landscape A4 timetable PDF for a division (blocked if clashes exist)."""
    response = _get_or_build_admin_timetable()
    data = LATEST_REQUEST_DATA or _get_merged_data()
    if not any(d.id == division_id for d in data.divisions):
        raise HTTPException(status_code=404, detail=f"Division {division_id} not found.")
    payload = response.model_dump() if hasattr(response, "model_dump") else response.dict()
    check = adv.validate_schedule(payload)
    if not check["valid"]:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "PDF export blocked: timetable contains unresolved hard clashes.",
                "hard_clash_count": check["hard_constraint_violations"],
                "violations": check["violations"],
            },
        )
    pdf_bytes = build_official_sdmcet_pdf(
        payload,
        data,
        division_id=division_id,
        academic_year=academic_year,
        wef_date=wef_date,
    )
    filename = f"SDMCET_CSE_{division_id}_Timetable.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ---------------------------------------------------------------------------
# Advanced department-wide scheduling administration APIs
# ---------------------------------------------------------------------------
@app.get("/api/admin/faculty-suggestions/{course_id}")
def faculty_suggestions(course_id: str):
    data=LATEST_REQUEST_DATA or _get_merged_data()
    course=next((c for c in data.courses if c.id==course_id),None)
    if not course: raise HTTPException(status_code=404,detail="Course not found")
    current=adv.workload_report((LATEST_TIMETABLE.dict() if LATEST_TIMETABLE and hasattr(LATEST_TIMETABLE,"dict") else (LATEST_TIMETABLE or {"schedule":[]}))["schedule"],[x.dict() if hasattr(x,"dict") else x for x in data.teachers])
    loads={x["teacher_id"]:x["hours"] for x in current}
    av={(x["teacher_id"],x["day"],int(x["slot_id"])) for x in adv.get_availability() if x["unavailable"]}
    candidates=[]
    for t in data.teachers:
        if course.secondary_teacher_ids and t.id in course.secondary_teacher_ids: continue
        load=loads.get(t.id,0)
        if load >= t.max_weekly_hours: continue
        candidates.append({"teacher_id":t.id,"faculty":t.name,"current_periods":load,"max_weekly_periods":t.max_weekly_hours,"suggested":t.id==course.primary_teacher_id})
    return sorted(candidates,key=lambda x:(x["current_periods"],x["faculty"]))

@app.get("/api/admin/versions/compare/{first_id}/{second_id}")
def compare_timetable_versions(first_id: int, second_id: int):
    a,b=adv.get_version(first_id),adv.get_version(second_id)
    if not a or not b: raise HTTPException(status_code=404,detail="One or both versions not found")
    return adv.compare_versions(a,b)

@app.get("/api/admin/versions")
def timetable_versions():
    return adv.list_versions()

@app.get("/api/admin/versions/{version_id}")
def timetable_version(version_id: int):
    value=adv.get_version(version_id)
    if not value: raise HTTPException(status_code=404, detail="Timetable version not found")
    return value

@app.post("/api/admin/versions/{version_id}/restore")
def restore_timetable_version(version_id: int):
    global LATEST_TIMETABLE
    value=adv.get_version(version_id)
    if not value: raise HTTPException(status_code=404, detail="Timetable version not found")
    LATEST_TIMETABLE=TimetableResponse(**value["payload"])
    return {"status":"restored","version_id":version_id,"timetable":LATEST_TIMETABLE}

@app.get("/api/admin/faculty-availability")
def faculty_availability(teacher_id: Optional[str]=None):
    return adv.get_availability(teacher_id)

@app.put("/api/admin/faculty-availability")
def update_faculty_availability(payload: Dict[str,Any]):
    for field in ("teacher_id","day","slot_id"):
        if field not in payload: raise HTTPException(status_code=422,detail=f"Missing {field}")
    return adv.set_availability(str(payload["teacher_id"]),str(payload["day"]),int(payload["slot_id"]),bool(payload.get("unavailable",True)))

def _normalize_elective_group_payload(payload: Dict[str, Any], data) -> Dict[str, Any]:
    divisions = {d.id: d for d in data.divisions}
    teachers = {t.id: t for t in data.teachers}
    rooms = {r.id: r for r in data.rooms}
    slots = {s.id: s for s in data.config.slots}

    group_name = str(payload.get("group_name") or payload.get("name") or "").strip()
    if not group_name:
        raise HTTPException(status_code=422, detail="Elective group name is required")

    div_id = str(payload.get("division_id") or "").strip()
    if not div_id or div_id not in divisions:
        raise HTTPException(status_code=422, detail="Select a valid primary division for the elective group")
    div = divisions[div_id]

    etype = str(payload.get("elective_type") or "open_elective").lower()
    if etype in ("open", "open_elective"):
        etype = "open_elective"
    elif etype in ("dept", "dept_elective", "department", "department_elective", "professional", "professional_elective"):
        etype = "department_elective"
    else:
        raise HTTPException(status_code=422, detail="elective_type must be open_elective or department_elective")

    subj_code = str(payload.get("subject_code") or payload.get("course_code") or "").strip()
    subj_name = str(payload.get("subject_name") or payload.get("course_name") or "").strip()
    if not subj_code or not subj_name:
        raise HTTPException(status_code=422, detail="Elective subject code and subject name are required")

    student_group = str(payload.get("student_group") or group_name).strip()
    raw_allocs = payload.get("student_allocations") or payload.get("registered_students") or []
    if isinstance(raw_allocs, str):
        raw_allocs = [x.strip() for x in raw_allocs.split(",") if x.strip()]
    student_allocations = [str(x).strip() for x in raw_allocs if str(x).strip()]

    shared_divs = [d for d in (payload.get("shared_divisions") or payload.get("participating_divisions") or [div_id]) if d in divisions]
    if div_id not in shared_divs:
        shared_divs.insert(0, div_id)

    # Support explicit registered_students_by_division or division_counts for combined Div A + Div B electives
    reg_by_div = payload.get("registered_students_by_division") or {}
    if isinstance(reg_by_div, dict) and reg_by_div:
        for d_key, stu_list in reg_by_div.items():
            if d_key in divisions and d_key not in shared_divs:
                shared_divs.append(d_key)
            for sid_tok in (stu_list or []):
                tok = str(sid_tok).strip()
                if tok and tok not in student_allocations:
                    student_allocations.append(tok)

    div_counts = payload.get("division_counts") or {}
    combined_student_count = int(payload.get("combined_student_count") or 0)
    if combined_student_count <= 0:
        if isinstance(div_counts, dict) and div_counts:
            combined_student_count = sum(int(v or 0) for v in div_counts.values())
        elif student_allocations:
            # If tokens look like individual student IDs (>= 6 tokens), use count; otherwise keep explicit 0 unless set
            if len(student_allocations) >= 5:
                combined_student_count = len(student_allocations)

    combined_group_id = str(payload.get("combined_group_id") or "").strip()
    if not combined_group_id and len(shared_divs) > 1:
        import re as _re
        combined_group_id = f"COMB_{_re.sub(r'[^A-Z0-9]+', '_', subj_code.upper()).strip('_')}_S{int(payload.get('semester') or div.semester)}"

    tid = str(payload.get("teacher_id") or payload.get("primary_teacher_id") or "").strip()
    if tid and tid not in teachers:
        raise HTTPException(status_code=422, detail="Select a valid faculty member")

    rid = str(payload.get("room_id") or "").strip()
    if rid:
        if rid not in rooms:
            raise HTTPException(status_code=422, detail="Select a valid room number")
        if not getattr(rooms[rid], "active", True):
            raise HTTPException(status_code=422, detail=f"Room {rooms[rid].name} is inactive and cannot be scheduled")

    day = str(payload.get("day") or "").strip()
    slot_ids = [int(s) for s in (payload.get("slot_ids") or []) if str(s).isdigit()]
    if not slot_ids and payload.get("start_slot") not in (None, ""):
        slot_ids = [int(payload["start_slot"])]

    start_time = str(payload.get("start_time") or "").strip()
    end_time = str(payload.get("end_time") or "").strip()
    if day or slot_ids or start_time or end_time:
        if day not in adv.WEEK_DAYS:
            raise HTTPException(status_code=422, detail="Select a valid day (Monday–Saturday)")
        if slot_ids:
            if any(sid not in slots or slots[sid].is_break for sid in slot_ids):
                raise HTTPException(status_code=422, detail="Select a valid teaching period for the elective")
        sat_err = adv.validate_saturday_cutoff(
            {"day": day, "slot_ids": slot_ids, "start_time": start_time, "end_time": end_time},
            slots,
        )
        if sat_err:
            raise HTTPException(status_code=422, detail=sat_err)
        if not tid or not rid:
            raise HTTPException(status_code=422, detail="Select both Faculty and Room number when scheduling an elective time slot")
        if slot_ids and not start_time:
            start_time = slots[slot_ids[0]].start_time
        if slot_ids and not end_time:
            end_time = slots[slot_ids[-1]].end_time

    return {
        "id": payload.get("id"),
        "group_name": group_name,
        "elective_type": etype,
        "semester": int(payload.get("semester") or div.semester),
        "division_id": div_id,
        "division_name": div.name,
        "shared_divisions": shared_divs,
        "division_counts": div_counts,
        "combined_student_count": combined_student_count,
        "combined_group_id": combined_group_id,
        "course_id": str(payload.get("course_id") or ""),
        "subject_code": subj_code,
        "subject_name": subj_name,
        "student_group": student_group,
        "student_allocations": student_allocations,
        "teacher_id": tid,
        "primary_teacher_id": tid,
        "teacher_name": teachers[tid].name if tid in teachers else "",
        "room_id": rid,
        "room_name": rooms[rid].name if rid in rooms else "",
        "day": day,
        "start_slot": slot_ids[0] if slot_ids else None,
        "slot_ids": slot_ids,
        "start_time": start_time,
        "end_time": end_time,
        "credits": int(payload.get("credits") or 3),
        "courses": payload.get("courses") or [{"code": subj_code, "name": subj_name}],
    }


@app.get("/api/admin/elective-groups")
def get_elective_groups():
    return adv.list_elective_groups()


@app.post("/api/admin/elective-groups")
def create_elective_group(payload: Dict[str, Any]):
    with adv.atomic_db_lock():
        data = LATEST_REQUEST_DATA or _get_merged_data()
        if payload.get("id") and payload.get("courses") and not payload.get("group_name"):
            return adv.save_elective_group(payload)
        normalized = _normalize_elective_group_payload(payload, data)
        all_groups = [g for g in adv.list_elective_groups() if g.get("id") != normalized.get("id")]
        temp_id = normalized.get("id") or "TEMP_NEW"
        all_groups.append({**normalized, "id": temp_id})
        records = ce.collect_global_records(data, elective_groups=all_groups)
        analysis = ce.analyze_and_propose_resolutions(data, records=records)
        if not analysis["valid"]:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": analysis["clashes"][0]["description"],
                    "hard_clash_count": analysis["hard_clash_count"],
                    "clashes": analysis["clashes"],
                },
            )
        saved = adv.save_elective_group(normalized)
        post_analysis = ce.analyze_and_propose_resolutions(data)
        return {
            "status": "saved",
            "valid": True,
            "group": saved,
            "validation": post_analysis,
        }


@app.put("/api/admin/elective-groups/{group_id}")
def update_elective_group(group_id: str, payload: Dict[str, Any]):
    with adv.atomic_db_lock():
        if not adv.get_elective_group(group_id):
            raise HTTPException(status_code=404, detail="Elective group not found")
        data = LATEST_REQUEST_DATA or _get_merged_data()
        normalized = _normalize_elective_group_payload({**payload, "id": group_id}, data)
        all_groups = [g for g in adv.list_elective_groups() if g.get("id") != group_id]
        all_groups.append(normalized)
        records = ce.collect_global_records(data, elective_groups=all_groups)
        analysis = ce.analyze_and_propose_resolutions(data, records=records)
        if not analysis["valid"]:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": analysis["clashes"][0]["description"],
                    "hard_clash_count": analysis["hard_clash_count"],
                    "clashes": analysis["clashes"],
                },
            )
        saved = adv.save_elective_group(normalized)
        post_analysis = ce.analyze_and_propose_resolutions(data)
        return {
            "status": "saved",
            "valid": True,
            "group": saved,
            "validation": post_analysis,
        }


@app.delete("/api/admin/elective-groups/{group_id}")
def remove_elective_group(group_id: str):
    with adv.atomic_db_lock():
        if not adv.delete_elective_group(group_id):
            raise HTTPException(status_code=404, detail="Elective group not found")
        data = LATEST_REQUEST_DATA or _get_merged_data()
        analysis = ce.analyze_and_propose_resolutions(data)
        return {"status": "deleted", "id": group_id, "validation": analysis}


@app.get("/api/admin/global-clashes")
@app.post("/api/admin/ai-clash-resolve")
def global_clash_analysis(payload: Optional[Dict[str, Any]] = Body(default=None)):
    """
    Intelligent Agentic AI Clash Detection & Resolution endpoint.
    Inspects saved assignments (or optional candidate days/electives/labs in payload
    prior to saving), detects all global hard clashes across semesters, divisions,
    batches, rooms, and all 3 laboratory faculty, and returns counterfactual-verified
    resolution proposals without writing invalid assignments to the database.
    """
    data = LATEST_REQUEST_DATA or _get_merged_data()
    if isinstance(payload, dict) and (payload.get("days") or payload.get("day_assignments") or payload.get("elective_groups") or payload.get("lab_assignments")):
        day_items = payload.get("day_assignments")
        if day_items is None and isinstance(payload.get("days"), dict):
            day_items = []
            for d, rows in payload["days"].items():
                for row in (rows or []):
                    item = dict(row)
                    item.setdefault("day", d)
                    if "slot_ids" not in item and item.get("start_slot") is not None:
                        s0 = int(item["start_slot"])
                        item["slot_ids"] = [s0, s0 + 1] if str(item.get("session_type", "")).lower() == "lab" else [s0]
                    day_items.append(item)
        records = ce.collect_global_records(
            data,
            day_assignments=day_items,
            elective_groups=payload.get("elective_groups"),
            lab_assignments=payload.get("lab_assignments"),
        )
        return ce.analyze_and_propose_resolutions(data, records=records)
    return ce.analyze_and_propose_resolutions(data)


@app.post("/api/admin/clash-resolution/apply")
def apply_approved_clash_resolution(payload: Dict[str, Any]):
    """
    Apply a single administrator-approved AI resolution proposal inside a serialized
    lock, persist only if valid/improved, and re-validate the complete timetable.
    """
    target_uid = str(payload.get("target_uid") or "").strip()
    patch = payload.get("patch")
    if not target_uid or not isinstance(patch, dict) or not patch:
        raise HTTPException(status_code=422, detail="target_uid and patch dictionary are required")
    with adv.atomic_db_lock():
        data = LATEST_REQUEST_DATA or _get_merged_data()
        try:
            return ce.apply_resolution_proposal(data, target_uid, patch)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/admin/global-faculty-suggestions")
def global_faculty_suggestions(day: str, start_slot: int, duration_hours: int = 1, exclude: str = "", prefer_cse: bool = True, ignore_uid: str = ""):
    data = LATEST_REQUEST_DATA or _get_merged_data()
    if day not in adv.WEEK_DAYS:
        raise HTTPException(status_code=422, detail=f"Invalid day: {day}")
    if duration_hours == 2:
        pair, _ = _lab_slot_pair(data, day, start_slot)
        slot_ids = list(pair)
    else:
        slots = {s.id: s for s in data.config.slots}
        if start_slot not in slots or slots[start_slot].is_break:
            raise HTTPException(status_code=422, detail="Invalid teaching slot")
        slot_ids = [start_slot]
    excl = [x.strip() for x in exclude.split(",") if x.strip()]
    return ce.suggest_available_faculty_for_slot(
        data, day, slot_ids, exclude_ids=excl, prefer_cse=prefer_cse, ignore_uid=ignore_uid or None
    )

@app.get("/api/admin/resources")
def get_department_resources():
    return adv.list_resources()

@app.post("/api/admin/resources")
def add_department_resource(payload: Dict[str,Any]):
    if not payload.get("id") or not payload.get("type"): raise HTTPException(status_code=422,detail="Resource id and type are required")
    if int(payload.get("capacity",0))<0: raise HTTPException(status_code=422,detail="Capacity cannot be negative")
    return adv.upsert_resource(payload)

@app.delete("/api/admin/resources/{resource_id}")
def remove_department_resource(resource_id: str):
    if not adv.delete_resource(resource_id): raise HTTPException(status_code=404,detail="Resource not found")
    return {"status":"deleted","id":resource_id}

@app.get("/api/admin/validate")
def validate_latest_timetable():
    if LATEST_TIMETABLE is None: raise HTTPException(status_code=404,detail="Generate a timetable first")
    return adv.validate_schedule(LATEST_TIMETABLE.dict() if hasattr(LATEST_TIMETABLE,"dict") else LATEST_TIMETABLE)

@app.get("/api/admin/quality-report")
def timetable_quality_report():
    if LATEST_TIMETABLE is None: raise HTTPException(status_code=404,detail="Generate a timetable first")
    payload=LATEST_TIMETABLE.dict() if hasattr(LATEST_TIMETABLE,"dict") else LATEST_TIMETABLE
    data=LATEST_REQUEST_DATA or get_sdmcet_cse_data()
    missing=[]
    for c in data.courses:
        if not c.primary_teacher_id: missing.append(f"{c.code}: faculty not assigned")
    return adv.quality_report(payload,[x.dict() if hasattr(x,"dict") else x for x in data.teachers],
      [x.dict() if hasattr(x,"dict") else x for x in data.rooms],missing=missing)

@app.patch("/api/admin/timetable/{entry_id}")
def manually_edit_timetable_entry(entry_id: str, patch: Dict[str,Any]):
    global LATEST_TIMETABLE
    with adv.atomic_db_lock():
        if LATEST_TIMETABLE is None: raise HTTPException(status_code=404,detail="Generate a timetable first")
        allowed={"day","slot_id","primary_teacher_id","room_id","room_name","primary_teacher_name","start_time","end_time","time"}
        if not patch or set(patch)-allowed: raise HTTPException(status_code=422,detail=f"Allowed fields: {sorted(allowed)}")
        import copy
        payload=LATEST_TIMETABLE.model_dump() if hasattr(LATEST_TIMETABLE,"model_dump") else LATEST_TIMETABLE.dict()
        candidate=copy.deepcopy(payload)
        data_ref=LATEST_REQUEST_DATA or _get_merged_data()
        slot_map={x.id:x for x in data_ref.config.slots}
        teacher_map={x.id:x for x in data_ref.teachers}
        room_map={x.id:x for x in data_ref.rooms}

        target_item=None
        for item in candidate.get("schedule",[]):
            if item.get("entry_id")==entry_id:
                target_item=item
                item.update(patch)
                if "slot_id" in patch and int(patch["slot_id"]) in slot_map:
                    slot=slot_map[int(patch["slot_id"])]
                    item["slot_id"]=int(patch["slot_id"])
                    if "time" not in patch and "start_time" not in patch and "end_time" not in patch:
                        item["time"]=f"{slot.start_time} - {slot.end_time}"
                if "start_time" in patch and "end_time" in patch:
                    item["time"]=f"{patch['start_time']} - {patch['end_time']}"
                if item.get("primary_teacher_id") in teacher_map:
                    item["primary_teacher_name"]=teacher_map[item["primary_teacher_id"]].name
                if item.get("room_id") in room_map:
                    item["room_name"]=room_map[item["room_id"]].name
                break
        if target_item is None:
            raise HTTPException(status_code=404,detail="Scheduled entry not found")

        sat_err=adv.validate_saturday_cutoff(target_item, slot_map)
        if sat_err:
            raise HTTPException(status_code=422, detail=sat_err)

        check=adv.validate_schedule(candidate)
        if not check["valid"]:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Manual timetable edit rejected: validation rules violated.",
                    "violations": check["violations"],
                },
            )

        adv.edit_entry(payload,entry_id,patch)
        edited=_rebuild_timetable_views(candidate)
        LATEST_TIMETABLE=TimetableResponse(**edited)
        return {"status":"updated","validation":check,"timetable":LATEST_TIMETABLE}

@app.post("/api/admin/timetable/revert")
def revert_timetable_edit():
    global LATEST_TIMETABLE
    payload=adv.revert_last()
    if payload is None: raise HTTPException(status_code=404,detail="No manual edit to revert")
    LATEST_TIMETABLE=TimetableResponse(**payload)
    return {"status":"reverted","timetable":LATEST_TIMETABLE}


# ---------------------------------------------------------------------------
# Batch-wise laboratory administration (two continuous periods / three staff)
# ---------------------------------------------------------------------------
def _rebuild_timetable_views(payload):
    dv, fv, rv = {}, {}, {}
    for item in payload.get("schedule", []):
        divs = list(dict.fromkeys([item.get("division_id")] + list(item.get("shared_divisions") or [])))
        for did in divs:
            if did:
                dv.setdefault(did, []).append(item)
        for tid in set([item.get("primary_teacher_id")] + list(item.get("secondary_teacher_ids") or [])):
            if tid: fv.setdefault(tid, []).append(item)
        rv.setdefault(item.get("room_id"), []).append(item)
    payload["division_view"], payload["faculty_view"], payload["room_view"] = dv, fv, rv
    payload["lab_allocation_chart"] = [x for x in payload.get("schedule", []) if x.get("is_lab")]
    return payload


def _apply_saved_lab_assignments(response, data):
    """Overlay persisted administrator lab assignments onto a generated result."""
    assignments = adv.list_lab_assignments()
    if not assignments: return response
    payload = response.model_dump() if hasattr(response, "model_dump") else response.dict()
    slots = {x.id: x for x in data.config.slots}
    for a in assignments:
        pair = a.get("slot_ids") or []
        if len(pair) not in (2, 3) or any(int(sid) not in slots for sid in pair): continue
        payload["schedule"] = [row for row in payload.get("schedule", [])
            if not (row.get("division_id") == a.get("division_id")
                    and row.get("course_id") == a.get("course_id")
                    and row.get("batch_name") in (a.get("batch_name"), "Full Class"))
            and not str(row.get("entry_id", "")).startswith(f"LABMAN_{a.get('id')}_")]
        for index, sid in enumerate(pair, 1):
            slot = slots[int(sid)]
            payload["schedule"].append({"entry_id": f"LABMAN_{a['id']}_{index}", "day": a["day"],
                "slot_id": int(sid), "time": f"{slot.start_time} - {slot.end_time}",
                "division_id": a["division_id"], "division_name": a["division_name"],
                "batch_name": a["batch_name"], "course_id": a["course_id"],
                "course_code": a["course_code"], "course_name": a["course_name"],
                "primary_teacher_id": a["primary_teacher_id"], "primary_teacher_name": a["primary_teacher_name"],
                "secondary_teacher_ids": list(a.get("secondary_teacher_ids") or []),
                "secondary_teacher_names": list(a.get("secondary_teacher_names") or []),
                "room_id": a["room_id"], "room_name": a["room_name"],
                "type": "lab", "is_lab": True, "credits": 1, "consecutive_index": index})
    payload.setdefault("stats", {})["total_classes_scheduled"] = len(payload["schedule"])
    payload["stats"]["total_hours_scheduled"] = len(payload["schedule"])
    payload = _rebuild_timetable_views(payload)
    check = adv.validate_schedule(payload)
    payload["stats"]["hard_constraint_violations"] = check["hard_constraint_violations"]
    if not check["valid"]:
        payload["status"] = "INVALID"
        payload["message"] = "Saved batch-wise laboratory assignments were restored, but a clash exists with the current generated timetable. Review /api/admin/validate."
    return TimetableResponse(**payload)


def _ensure_latest_timetable(data=None):
    global LATEST_TIMETABLE, LATEST_REQUEST_DATA
    data = data or LATEST_REQUEST_DATA or get_sdmcet_cse_data()
    if LATEST_TIMETABLE is None:
        if data.day_assignments is None:
            data.day_assignments = adv.list_day_assignments()
        LATEST_REQUEST_DATA = data
        LATEST_TIMETABLE = SDMCETTimetableCSPSolver(data).solve()
    return data, LATEST_TIMETABLE


def _lab_slot_pair(data, day, start_slot, duration_hours: int = 2):
    slots = {x.id: x for x in data.config.slots}
    if int(duration_hours) == 3:
        s0 = int(start_slot)
        seq = tuple(s.id for s in data.config.slots if not s.is_break and s.id >= s0)[:3]
        if len(seq) < 2:
            raise HTTPException(status_code=422, detail="Choose a valid 3-hour laboratory block.")
        return seq, slots
    pairs = [(1, 2), (4, 5)] if str(day).lower() == "saturday" else [(1, 2), (4, 5), (8, 9)]
    pair = next((p for p in pairs if p[0] == int(start_slot)), None)
    if not pair: raise HTTPException(status_code=422, detail="Choose a valid two-hour continuous SDMCET laboratory slot; slots cannot cross breaks.")
    if any(sid not in slots or slots[sid].is_break for sid in pair):
        raise HTTPException(status_code=422, detail="The selected laboratory slot includes a break or unavailable period.")
    return pair, slots


def _normalize_lab_batch_label(raw_batch: Any, division) -> str:
    b = str(raw_batch or "").strip()
    if not b:
        raise HTTPException(status_code=422, detail=f"Select ALL or a valid batch ({', '.join(division.batches or [])}).")
    if b.upper() in ("ALL", "FULL CLASS"):
        return "ALL"
    allowed = set(division.batches or [])
    parts = [p.strip() for p in b.split(",") if p.strip()]
    if not parts or any(p not in allowed for p in parts):
        raise HTTPException(status_code=422, detail=f"Batch '{b}' does not belong to {division.name} (valid: ALL, {', '.join(division.batches or [])}).")
    if len(parts) == len(allowed) and len(allowed) > 0:
        return "ALL"
    return ", ".join(parts)


@app.get("/api/admin/laboratory-options")
def laboratory_options():
    data = LATEST_REQUEST_DATA or _get_merged_data()
    return {
        "divisions": [x.dict() if hasattr(x, "dict") else x for x in data.divisions],
        "batches": {x.id: ["ALL"] + list(x.batches or []) for x in data.divisions},
        "laboratories": [{"id": c.id, "name": c.name, "code": c.code, "division_id": c.division_id,
                          "credits": 1, "practical_hours": c.practical_hours,
                          "primary_teacher_id": c.primary_teacher_id,
                          "secondary_teacher_ids": list(c.secondary_teacher_ids or [])}
                         for c in data.courses if c.type == "lab"],
        "rooms": [x.dict() if hasattr(x, "dict") else x for x in data.rooms if x.type == "lab" and getattr(x, "active", True)],
        "days": list(data.config.days),
        "slots": [x.dict() if hasattr(x, "dict") else x for x in data.config.slots],
        "two_hour_start_slots": [1, 4, 8],
        "two_hour_time_options": ["08:00 AM – 10:00 AM", "10:30 AM – 12:30 PM", "02:30 PM – 04:30 PM"],
        "two_hour_time_options_by_day": {day: (["08:00 AM – 10:00 AM", "10:30 AM – 12:30 PM"] if day == "Saturday" else ["08:00 AM – 10:00 AM", "10:30 AM – 12:30 PM", "02:30 PM – 04:30 PM"]) for day in data.config.days},
        "duration_hours": 2,
        "duration_options": [{"value": 2, "label": "2 continuous hours (required)"}, {"value": 3, "label": "3 continuous hours"}]
    }


@app.get("/api/admin/laboratory-faculty-recommendations")
def laboratory_faculty_recommendations(
    day: str,
    slot_id: int = 1,
    duration_hours: int = 2,
    course_id: str = "",
    division_id: str = "",
    subject_code: str = "",
    subject_name: str = "",
    primary_teacher_id: str = "",
    start_time: str = "",
    end_time: str = "",
    ignore_uid: str = "",
):
    """
    AI recommendation endpoint returning PRIORITY 1 and PRIORITY 2 additional lab faculty
    candidates grounded in real timetable + history + eligibility + workload records,
    plus unavailable/ineligible faculty with exact conflict reasons.
    """
    data = LATEST_REQUEST_DATA or _get_merged_data()
    if day not in adv.WEEK_DAYS:
        raise HTTPException(status_code=422, detail=f"Invalid day: {day}")
    slots = {s.id: s for s in data.config.slots}
    if duration_hours == 3:
        slot_ids = [s.id for s in data.config.slots if not s.is_break and s.id >= int(slot_id)][:3]
    else:
        pair, _ = _lab_slot_pair(data, day, slot_id)
        slot_ids = list(pair)
    course = next((c for c in data.courses if (course_id and c.id == course_id) or (subject_code and c.code.upper() == subject_code.upper() and (not division_id or c.division_id == division_id))), None)
    eff_primary = primary_teacher_id or (course.primary_teacher_id if course else "")
    return ce.recommend_lab_additional_faculty(
        data,
        day,
        slot_ids,
        course_id=course.id if course else (course_id or None),
        subject_code=subject_code or (course.code if course else ""),
        subject_name=subject_name or (course.name if course else ""),
        primary_teacher_id=eff_primary or None,
        ignore_uid=ignore_uid or None,
        start_time=start_time or None,
        end_time=end_time or None,
    )


@app.get("/api/admin/laboratory-assignments")
def get_laboratory_assignments():
    return adv.list_lab_assignments()


@app.get("/api/admin/laboratory-faculty-suggestions")
def laboratory_faculty_suggestions(course_id: str, division_id: str, day: str, slot_id: int, exclude: str = "", ignore_uid: str = ""):
    data = LATEST_REQUEST_DATA or _get_merged_data()
    course = next((c for c in data.courses if c.id == course_id and c.division_id == division_id and c.type == "lab"), None)
    if not course:
        raise HTTPException(status_code=404, detail="Laboratory course not found for this division")
    pair, _ = _lab_slot_pair(data, day, slot_id)
    excluded = list(filter(None, exclude.split(",")))
    if course.primary_teacher_id and course.primary_teacher_id not in excluded:
        excluded.append(course.primary_teacher_id)

    global_records = ce.collect_global_records(data)
    return ce.suggest_available_faculty_for_slot(
        data,
        day,
        list(pair),
        exclude_ids=excluded,
        prefer_cse=True,
        records=global_records,
        ignore_uid=ignore_uid or None,
        course_id=course.id,
        subject_code=course.code,
        subject_name=course.name,
    )


@app.get("/api/admin/laboratory-faculty-team")
def laboratory_faculty_team(
    course_id: str,
    division_id: str,
    day: str,
    slot_id: int,
    primary_teacher_id: str = "",
    additional_teacher_1_id: str = "",
    additional_teacher_2_id: str = "",
    ignore_uid: str = "",
):
    """Availability-first + eligibility-first + workload-ranked 3-faculty team selection & slot suggestions."""
    data = LATEST_REQUEST_DATA or _get_merged_data()
    course = next((c for c in data.courses if c.id == course_id and c.division_id == division_id), None)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found for this division")
    pair, _ = _lab_slot_pair(data, day, slot_id)
    return ce.suggest_lab_faculty_team(
        data,
        day,
        list(pair),
        course_id=course.id,
        subject_code=course.code,
        subject_name=course.name,
        preferred_primary_id=primary_teacher_id or course.primary_teacher_id,
        preferred_add1_id=additional_teacher_1_id or None,
        preferred_add2_id=additional_teacher_2_id or None,
        ignore_uid=ignore_uid or None,
    )


@app.post("/api/admin/laboratory-assignments")
def create_laboratory_assignment(payload: Dict[str, Any]):
    global LATEST_TIMETABLE
    with adv.atomic_db_lock():
        data = LATEST_REQUEST_DATA or _get_merged_data()
        required = ("division_id", "course_id", "batch_name", "room_id", "day", "slot_id", "primary_teacher_id", "additional_teacher_1_id", "additional_teacher_2_id")
        missing = [k for k in required if payload.get(k) in (None, "")]
        if missing: raise HTTPException(status_code=422, detail="Missing required fields: " + ", ".join(missing))
        division = next((d for d in data.divisions if d.id == payload["division_id"]), None)
        if not division: raise HTTPException(status_code=404, detail="Division not found")
        norm_batch = _normalize_lab_batch_label(payload["batch_name"], division)
        course = next((c for c in data.courses if c.id == payload["course_id"] and c.division_id == division.id and c.type == "lab"), None)
        if not course: raise HTTPException(status_code=404, detail="Laboratory subject not found for selected division")
        duration_hours = int(payload.get("duration_hours", 2))
        if duration_hours not in (2, 3):
            raise HTTPException(status_code=422, detail="Laboratory duration must be 2 or 3 continuous hours")
        custom_st = str(payload.get("start_time") or "").strip()
        custom_et = str(payload.get("end_time") or "").strip()
        slot_map = {x.id: x for x in data.config.slots}
        if duration_hours == 3:
            # Support 3-hr continuous intervals (e.g. 09:00 AM - 12:00 PM) and validate covered periods
            s0 = int(payload["slot_id"])
            pair = tuple(s.id for s in data.config.slots if not s.is_break and s.id >= s0)[:3]
            if len(pair) < 2:
                raise HTTPException(status_code=422, detail="Choose a valid 3-hour laboratory block")
            time_disp = f"{custom_st} – {custom_et}" if (custom_st and custom_et) else f"{slot_map[pair[0]].start_time} – {slot_map[pair[-1]].end_time}"
        else:
            pair, slot_map = _lab_slot_pair(data, payload["day"], payload["slot_id"])
            time_disp = f"{custom_st} – {custom_et}" if (custom_st and custom_et) else f"{slot_map[pair[0]].start_time} – {slot_map[pair[1]].end_time}"

        room = next((r for r in data.rooms if r.id == payload["room_id"] and r.type == "lab"), None)
        if not room: raise HTTPException(status_code=422, detail="Select a valid laboratory room")
        if not getattr(room, "active", True):
            raise HTTPException(status_code=422, detail=f"Laboratory room {room.name} is inactive")
        faculty_ids = [payload["primary_teacher_id"], payload["additional_teacher_1_id"], payload["additional_teacher_2_id"]]
        if len(set(faculty_ids)) != 3: raise HTTPException(status_code=422, detail="Course Instructor and both additional faculty members must be different")
        faculty = {t.id: t for t in data.teachers}
        if any(tid not in faculty for tid in faculty_ids): raise HTTPException(status_code=422, detail="One or more selected faculty IDs are invalid")

        # Strictly enforce Chemistry faculty eligibility for Chemistry Lab
        for tid in faculty_ids:
            is_elig, _ = ce._faculty_eligibility_for_course(faculty[tid], course, course.code, course.name)
            if not is_elig:
                raise HTTPException(status_code=409, detail=f"{faculty[tid].name} ({faculty[tid].department}) is not eligible for {course.code} ({course.name}). Select appropriately qualified faculty.")

        replaced_ids = [a["id"] for a in adv.list_lab_assignments() if a.get("division_id")==division.id and a.get("batch_name")==norm_batch and a.get("course_id")==course.id]
        import uuid
        assignment_id = uuid.uuid4().hex[:12].upper()
        names = [faculty[x].name for x in faculty_ids]
        assignment = {"id": assignment_id, "division_id": division.id, "division_name": division.name,
                      "batch_name": norm_batch, "course_id": course.id, "course_code": course.code,
                      "course_name": course.name, "day": payload["day"], "slot_ids": list(pair),
                      "start_time": custom_st or slot_map[pair[0]].start_time,
                      "end_time": custom_et or slot_map[pair[-1]].end_time,
                      "time": time_disp,
                      "room_id": room.id, "room_name": room.name, "primary_teacher_id": faculty_ids[0],
                      "primary_teacher_name": names[0], "secondary_teacher_ids": faculty_ids[1:],
                      "secondary_teacher_names": names[1:], "credits": 1, "duration_hours": duration_hours}

        other_labs = [a for a in adv.list_lab_assignments() if a.get("id") not in replaced_ids]
        candidate_records = ce.collect_global_records(data, lab_assignments=other_labs + [assignment])

        # Check availability-first: verify whether >= 3 eligible faculty are even free in this complete interval
        other_records_only = [r for r in candidate_records if r.get("source_id") != assignment_id]
        eff_st = custom_st or slot_map[pair[0]].start_time
        eff_et = custom_et or slot_map[pair[-1]].end_time
        team_status = ce.suggest_lab_faculty_team(
            data,
            payload["day"],
            list(pair),
            course_id=course.id,
            subject_code=course.code,
            subject_name=course.name,
            preferred_primary_id=faculty_ids[0],
            preferred_add1_id=faculty_ids[1],
            preferred_add2_id=faculty_ids[2],
            records=other_records_only,
            start_time=eff_st,
            end_time=eff_et,
        )
        if not team_status["valid"]:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": team_status["message"],
                    "alternative_slots": team_status["alternative_slots"],
                },
            )

        # Strict global validation: NEVER allow saving a clash
        check = ce.detect_global_clashes(data, records=candidate_records)
        if not check["valid"]:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": check["clashes"][0]["description"],
                    "clashes": check["clashes"],
                    "recommended_team": team_status["faculty_team"],
                },
            )

        if LATEST_TIMETABLE is not None:
            schedule = list((LATEST_TIMETABLE.model_dump() if hasattr(LATEST_TIMETABLE, "model_dump") else LATEST_TIMETABLE.dict()).get("schedule", []))
            schedule = [
                row for row in schedule
                if not (row.get("division_id") == division.id and row.get("batch_name") == norm_batch and row.get("course_id") == course.id)
                and not any(str(row.get("entry_id", "")).startswith(f"LABMAN_{rid}_") for rid in replaced_ids)
            ]
            unavailable = {(x["teacher_id"], x["day"], int(x["slot_id"])) for x in adv.get_availability() if x["unavailable"]}
            for sid in pair:
                for tid in faculty_ids:
                    if (tid, payload["day"], sid) in unavailable:
                        raise HTTPException(status_code=409, detail=f"{faculty[tid].name} is marked unavailable during {slot_map[sid].start_time}–{slot_map[sid].end_time}")
            for row in schedule:
                if row.get("day") != payload["day"]:
                    continue
                row_sid = int(row.get("slot_id", -1))
                row_st = row.get("start_time") or (slot_map[row_sid].start_time if row_sid in slot_map else "")
                row_et = row.get("end_time") or (slot_map[row_sid].end_time if row_sid in slot_map else "")
                if row_sid not in pair and not ce._intervals_overlap(eff_st, eff_et, row_st, row_et):
                    continue
                assigned = [row.get("primary_teacher_id")] + list(row.get("secondary_teacher_ids") or [])
                if set(faculty_ids).intersection(assigned):
                    raise HTTPException(status_code=409, detail=f"Global Faculty Clash on {payload['day']} ({eff_st}–{eff_et}): {faculty[next(iter(set(faculty_ids).intersection(assigned)))].name} is already assigned.")
                if row.get("room_id") == room.id:
                    raise HTTPException(status_code=409, detail=f"Laboratory room {room.name} is already booked during {eff_st}–{eff_et}")
                row_b = str(row.get("batch_name") or "").strip().upper()
                if row.get("division_id") == division.id and (norm_batch == "ALL" or row_b in ("ALL", "FULL CLASS") or row_b == norm_batch.upper()):
                    raise HTTPException(status_code=409, detail=f"Batch {norm_batch} of {division.name} overlaps with {row.get('course_code')} ({row.get('batch_name')}) during {eff_st}–{eff_et}")

        for rid in replaced_ids:
            adv.delete_lab_assignment(rid)
        adv.save_lab_assignment(assignment)
        analysis = ce.analyze_and_propose_resolutions(data)

        if LATEST_TIMETABLE is not None:
            result = LATEST_TIMETABLE.model_dump() if hasattr(LATEST_TIMETABLE, "model_dump") else LATEST_TIMETABLE.dict()
            sched_rows = [
                row for row in result.get("schedule", [])
                if not (row.get("division_id") == division.id and row.get("batch_name") == norm_batch and row.get("course_id") == course.id)
                and not any(str(row.get("entry_id", "")).startswith(f"LABMAN_{rid}_") for rid in replaced_ids)
            ]
            for index, sid in enumerate(pair, 1):
                sched_rows.append({"entry_id": f"LABMAN_{assignment_id}_{index}", "day": payload["day"], "slot_id": sid,
                  "time": f"{slot_map[sid].start_time} - {slot_map[sid].end_time}", "division_id": division.id,
                  "division_name": division.name, "batch_name": norm_batch, "course_id": course.id,
                  "course_code": course.code, "course_name": course.name, "primary_teacher_id": faculty_ids[0],
                  "primary_teacher_name": names[0], "secondary_teacher_ids": faculty_ids[1:], "secondary_teacher_names": names[1:],
                  "room_id": room.id, "room_name": room.name, "type": "lab", "is_lab": True, "credits": 1,
                  "consecutive_index": index})
            result["schedule"] = sched_rows
            result["stats"]["total_classes_scheduled"] = len(result["schedule"])
            result["stats"]["total_hours_scheduled"] = len(result["schedule"])
            result = _rebuild_timetable_views(result)
            LATEST_TIMETABLE = TimetableResponse(**result)
            adv.save_version(LATEST_TIMETABLE, "Manual batch-wise laboratory assignment")
        return {
            "status": "saved",
            "valid": True,
            "assignment": assignment,
            "validation": analysis,
            "workload": analysis["faculty_workload"],
        }


@app.delete("/api/admin/laboratory-assignments/{assignment_id}")
def remove_laboratory_assignment(assignment_id: str):
    global LATEST_TIMETABLE
    with adv.atomic_db_lock():
        if not adv.delete_lab_assignment(assignment_id): raise HTTPException(status_code=404, detail="Laboratory assignment not found")
        if LATEST_TIMETABLE is not None:
            result = LATEST_TIMETABLE.dict() if hasattr(LATEST_TIMETABLE, "dict") else LATEST_TIMETABLE
            result["schedule"] = [x for x in result["schedule"] if not str(x.get("entry_id", "")).startswith(f"LABMAN_{assignment_id}_")]
            result["stats"]["total_classes_scheduled"] = len(result["schedule"])
            result["stats"]["total_hours_scheduled"] = len(result["schedule"])
            LATEST_TIMETABLE = TimetableResponse(**_rebuild_timetable_views(result))
        return {"status": "deleted", "id": assignment_id}


# ---------------------------------------------------------------------------
# Day-wise independent timetable assignments (Monday – Saturday)
# ---------------------------------------------------------------------------
def _validate_and_normalize_day_items(by_day: Dict[str, List[Dict[str, Any]]], data, strict: bool = False) -> Dict[str, List[Dict[str, Any]]]:
    valid_days = set(adv.WEEK_DAYS)
    divisions = {d.id: d for d in data.divisions}
    rooms = {r.id: r for r in data.rooms}
    teachers = {t.id: t for t in data.teachers}
    slots = {s.id: s for s in data.config.slots}

    normalized: Dict[str, List[Dict[str, Any]]] = {}

    for day, items in by_day.items():
        if day not in valid_days:
            raise HTTPException(status_code=422, detail=f"Invalid day: {day}")
        day_list: List[Dict[str, Any]] = []

        for idx, raw in enumerate(items, 1):
            item = dict(raw)
            item["day"] = day
            div_id = item.get("division_id")
            if not div_id or div_id not in divisions:
                raise HTTPException(status_code=422, detail=f"{day} row {idx}: select a valid division.")
            div = divisions[div_id]
            item["semester"] = int(item.get("semester") or div.semester)
            item["division_name"] = div.name

            raw_stype = str(item.get("subject_category") or item.get("session_type") or item.get("type") or "theory").lower()
            if raw_stype in ("laboratory", "lab"):
                stype = "lab"
                subj_cat = "lab"
            elif raw_stype in ("open_elective", "open"):
                stype = "open_elective"
                subj_cat = "open_elective"
            elif raw_stype in ("department_elective", "professional_elective", "dept_elective", "dept"):
                stype = "department_elective"
                subj_cat = "department_elective"
            else:
                stype = "theory"
                subj_cat = "regular_theory"
            item["session_type"] = stype
            item["subject_category"] = subj_cat

            subj_name = str(item.get("subject_name") or "").strip()
            subj_code = str(item.get("subject_code") or "").strip()
            if not subj_name or not subj_code:
                raise HTTPException(status_code=422, detail=f"{day} row {idx}: enter both Subject name and Subject code.")
            item["subject_name"] = subj_name
            item["subject_code"] = subj_code

            p_tid = item.get("primary_teacher_id")
            if not p_tid or p_tid not in teachers:
                raise HTTPException(status_code=422, detail=f"{day} row {idx} ({subj_code}): select a valid Course Instructor.")
            item["primary_teacher_name"] = teachers[p_tid].name

            room_id = item.get("room_id")
            if not room_id or room_id not in rooms:
                raise HTTPException(status_code=422, detail=f"{day} row {idx} ({subj_code}): select a valid room/laboratory.")
            room = rooms[room_id]
            if not getattr(room, "active", True):
                raise HTTPException(status_code=422, detail=f"{day} row {idx} ({subj_code}): room {room.name} is inactive and cannot be scheduled.")
            item["room_name"] = room.name

            start_slot = int(item.get("start_slot") or 0)
            if stype == "lab":
                if room.type != "lab":
                    raise HTTPException(status_code=422, detail=f"{day} row {idx} ({subj_code}): laboratory sessions must use a laboratory room.")
                dur_h = int(item.get("duration_hours") or 2)
                if dur_h not in (2, 3):
                    raise HTTPException(status_code=422, detail=f"{day} row {idx} ({subj_code}): laboratory duration must be 2 or 3 continuous hours.")
                pair, slot_map = _lab_slot_pair(data, day, start_slot, duration_hours=dur_h)
                slot_ids = list(pair)
                batch = _normalize_lab_batch_label(item.get("batch_name"), div)
                item["batch_name"] = batch

                a1 = item.get("additional_teacher_1_id")
                a2 = item.get("additional_teacher_2_id")
                if not a1 or not a2 or a1 not in teachers or a2 not in teachers:
                    raise HTTPException(status_code=422, detail=f"{day} row {idx} ({subj_code}): assign Additional Faculty 1 and Additional Faculty 2 for laboratory sessions.")
                if len({p_tid, a1, a2}) != 3:
                    raise HTTPException(status_code=422, detail=f"{day} row {idx} ({subj_code}): Course Instructor, Additional Faculty 1, and Additional Faculty 2 must all be different.")
                if strict:
                    matched_course = next((c for c in data.courses if str(c.code).upper() == subj_code.upper()), None)
                    for check_tid in (p_tid, a1, a2):
                        is_elig, _ = ce._faculty_eligibility_for_course(teachers[check_tid], matched_course, subj_code, subj_name)
                        if not is_elig:
                            raise HTTPException(
                                status_code=409,
                                detail=f"{day} row {idx} ({subj_code}): {teachers[check_tid].name} ({teachers[check_tid].department}) is not eligible for {subj_code} ({subj_name}).",
                            )
                item["secondary_teacher_ids"] = [a1, a2]
                item["secondary_teacher_names"] = [teachers[a1].name, teachers[a2].name]
                item["start_time"] = raw.get("start_time") or slot_map[pair[0]].start_time
                item["end_time"] = raw.get("end_time") or slot_map[pair[-1]].end_time
                item["credits"] = int(item.get("credits") or 1)
                item["duration_hours"] = dur_h
            elif stype in ("open_elective", "department_elective"):
                if start_slot not in slots or slots[start_slot].is_break:
                    raise HTTPException(status_code=422, detail=f"{day} row {idx} ({subj_code}): select a valid teaching period.")
                sat_err = adv.validate_saturday_cutoff({"day": day, "slot_ids": [start_slot], "start_time": raw.get("start_time"), "end_time": raw.get("end_time")}, slots)
                if sat_err:
                    raise HTTPException(status_code=422, detail=f"{day} row {idx} ({subj_code}): {sat_err}")
                slot_ids = [start_slot]
                eg_name = str(item.get("elective_group_name") or item.get("elective_group") or "").strip()
                sgroup = str(item.get("student_group") or eg_name or item.get("batch_name") or "").strip()
                if not sgroup or sgroup == "Full Class":
                    raise HTTPException(status_code=422, detail=f"{day} row {idx} ({subj_code}): specify an Elective Student Group / Batch.")
                raw_allocs = item.get("student_allocations") or []
                if isinstance(raw_allocs, str):
                    raw_allocs = [x.strip() for x in raw_allocs.split(",") if x.strip()]
                item["student_allocations"] = [str(x).strip() for x in raw_allocs if str(x).strip()]
                shared_divs = [d for d in (item.get("shared_divisions") or [div_id]) if d in divisions]
                if div_id not in shared_divs:
                    shared_divs.insert(0, div_id)
                item["shared_divisions"] = shared_divs
                item["elective_group_name"] = eg_name or sgroup
                item["student_group"] = sgroup
                item["batch_name"] = sgroup
                raw_dc = item.get("division_counts") or {}
                if isinstance(raw_dc, dict):
                    clean_dc = {k: int(v) for k, v in raw_dc.items() if k in divisions and int(v or 0) > 0}
                else:
                    clean_dc = {}
                item["division_counts"] = clean_dc
                comb_cnt = int(item.get("combined_student_count") or 0)
                if comb_cnt <= 0 and clean_dc:
                    comb_cnt = sum(clean_dc.values())
                if comb_cnt > 0:
                    item["combined_student_count"] = comb_cnt
                if len(shared_divs) > 1 and not item.get("combined_group_id"):
                    import re as _re
                    item["combined_group_id"] = f"COMB_{_re.sub(r'[^A-Z0-9]+', '_', subj_code.upper()).strip('_')}_S{item['semester']}"
                item["additional_teacher_1_id"] = ""
                item["additional_teacher_2_id"] = ""
                item["secondary_teacher_ids"] = []
                item["secondary_teacher_names"] = []
                item["start_time"] = raw.get("start_time") or slots[start_slot].start_time
                item["end_time"] = raw.get("end_time") or slots[start_slot].end_time
                item["credits"] = int(item.get("credits") or 3)
                item["duration_hours"] = 1
            else:
                if start_slot not in slots or slots[start_slot].is_break:
                    raise HTTPException(status_code=422, detail=f"{day} row {idx} ({subj_code}): select a valid teaching period.")
                sat_err = adv.validate_saturday_cutoff({"day": day, "slot_ids": [start_slot], "start_time": raw.get("start_time"), "end_time": raw.get("end_time")}, slots)
                if sat_err:
                    raise HTTPException(status_code=422, detail=f"{day} row {idx} ({subj_code}): {sat_err}")
                slot_ids = [start_slot]
                item["batch_name"] = "Full Class"
                item["additional_teacher_1_id"] = ""
                item["additional_teacher_2_id"] = ""
                item["secondary_teacher_ids"] = []
                item["secondary_teacher_names"] = []
                item["start_time"] = raw.get("start_time") or slots[start_slot].start_time
                item["end_time"] = raw.get("end_time") or slots[start_slot].end_time
                item["credits"] = int(item.get("credits") or 3)
                item["duration_hours"] = 1

            item["slot_ids"] = slot_ids
            final_sat_err = adv.validate_saturday_cutoff(item, slots)
            if final_sat_err:
                raise HTTPException(status_code=422, detail=f"{day} row {idx} ({subj_code}): {final_sat_err}")
            day_list.append(item)

        # Auto-consolidate identical cross-division combined elective rows on the same day/slot/faculty/room into ONE single entry
        merged_day_list: List[Dict[str, Any]] = []
        comb_index: Dict[tuple, int] = {}
        for row in day_list:
            if row.get("session_type") in ("open_elective", "department_elective"):
                ckey = (
                    row["day"],
                    tuple(row.get("slot_ids") or []),
                    int(row.get("semester") or 0),
                    str(row.get("subject_code") or "").strip().upper(),
                    row.get("primary_teacher_id"),
                    row.get("room_id"),
                )
                if ckey in comb_index:
                    base = merged_day_list[comb_index[ckey]]
                    base_divs = list(dict.fromkeys((base.get("shared_divisions") or [base["division_id"]]) + (row.get("shared_divisions") or [row["division_id"]])))
                    base["shared_divisions"] = base_divs
                    base_dc = dict(base.get("division_counts") or {})
                    base_dc.update(row.get("division_counts") or {})
                    base["division_counts"] = base_dc
                    if base_dc:
                        base["combined_student_count"] = sum(int(v or 0) for v in base_dc.values())
                    else:
                        c_sum = int(base.get("combined_student_count") or 0) + int(row.get("combined_student_count") or 0)
                        if c_sum > 0:
                            base["combined_student_count"] = c_sum
                    base["student_allocations"] = list(dict.fromkeys((base.get("student_allocations") or []) + (row.get("student_allocations") or [])))
                    if len(base_divs) > 1 and not base.get("combined_group_id"):
                        import re as _re
                        base["combined_group_id"] = f"COMB_{_re.sub(r'[^A-Z0-9]+', '_', str(base.get('subject_code') or '').upper()).strip('_')}_S{base['semester']}"
                    continue
                comb_index[ckey] = len(merged_day_list)
            merged_day_list.append(row)

        normalized[day] = merged_day_list

    if strict:
        flat = [row for day_rows in normalized.values() for row in day_rows]
        records = ce.collect_global_records(data, day_assignments=flat)
        analysis = ce.analyze_and_propose_resolutions(data, records=records)
        if not analysis["valid"]:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": analysis["clashes"][0]["description"],
                    "hard_clash_count": analysis["hard_clash_count"],
                    "clashes": analysis["clashes"],
                    "summary": analysis["summary"],
                },
            )

    return normalized


@app.get("/api/admin/day-assignments")
def get_all_day_assignments():
    return adv.get_day_assignments_grouped()


@app.get("/api/admin/day-assignments/{day}")
def get_single_day_assignments(day: str):
    if day not in adv.WEEK_DAYS:
        raise HTTPException(status_code=422, detail=f"Invalid day: {day}")
    grouped = adv.get_day_assignments_grouped()
    return {"day": day, "assignments": grouped["days"][day], "status": grouped["status"][day]}


@app.put("/api/admin/day-assignments/{day}")
def save_single_day_assignments(day: str, payload: Dict[str, Any]):
    if day not in adv.WEEK_DAYS:
        raise HTTPException(status_code=422, detail=f"Invalid day: {day}")
    with adv.atomic_db_lock():
        data = LATEST_REQUEST_DATA or _get_merged_data()
        grouped_before = adv.get_day_assignments_grouped()
        existing = grouped_before["days"]
        scope_sem = payload.get("scope_semester")
        scope_div = payload.get("scope_division_id")
        exp_rev = payload.get("expected_revision")
        incoming = payload.get("assignments", [])

        # Merge ONLY target semester/division scope if requested, preserving all unrelated records on `day`
        if scope_div:
            kept_same_day = [r for r in existing[day] if r.get("division_id") != scope_div]
            existing[day] = kept_same_day + incoming
        elif scope_sem is not None:
            kept_same_day = [r for r in existing[day] if int(r.get("semester") or 0) != int(scope_sem)]
            existing[day] = kept_same_day + incoming
        else:
            existing[day] = incoming

        # Strict global validation BEFORE any DB write — failed validation never modifies DB
        normalized = _validate_and_normalize_day_items(existing, data, strict=True)
        to_persist = normalized[day]
        if scope_div:
            to_persist = [r for r in to_persist if r.get("division_id") == scope_div]
        elif scope_sem is not None:
            to_persist = [r for r in to_persist if int(r.get("semester") or 0) == int(scope_sem)]

        try:
            saved = adv.save_day_assignments(
                day,
                to_persist,
                scope_semester=scope_sem,
                scope_division_id=scope_div,
                expected_revision=exp_rev,
            )
        except adv.RevisionConflictError as rev_err:
            latest = adv.get_day_assignments_grouped()
            raise HTTPException(
                status_code=409,
                detail={
                    "message": str(rev_err),
                    "stale_conflict": True,
                    "days": latest["days"],
                    "day_status": latest["status"],
                },
            )

        grouped = adv.get_day_assignments_grouped()
        analysis = ce.analyze_and_propose_resolutions(data)
        return {
            "status": "saved",
            "valid": True,
            "day": day,
            "saved_at": saved["saved_at"],
            "count": saved["count"],
            "revision": saved["revision"],
            "days": grouped["days"],
            "day_status": grouped["status"],
            "validation": analysis,
        }


@app.put("/api/admin/day-assignments/{day}/item")
def upsert_single_day_assignment_item(day: str, payload: Dict[str, Any]):
    """Safely add or update ONE assignment by ID on `day` without touching any other day, semester, or row."""
    if day not in adv.WEEK_DAYS:
        raise HTTPException(status_code=422, detail=f"Invalid day: {day}")
    with adv.atomic_db_lock():
        data = LATEST_REQUEST_DATA or _get_merged_data()
        grouped_before = adv.get_day_assignments_grouped()
        existing = grouped_before["days"]
        item = dict(payload.get("item") or payload)
        item["day"] = day
        aid = str(item.get("id") or "")
        replaced = False
        next_day_list = []
        for r in existing[day]:
            if aid and r.get("id") == aid:
                next_day_list.append(item)
                replaced = True
            else:
                next_day_list.append(r)
        if not replaced:
            next_day_list.append(item)
        existing[day] = next_day_list
        normalized = _validate_and_normalize_day_items(existing, data, strict=True)
        try:
            saved = adv.save_day_assignments(day, normalized[day], expected_revision=payload.get("expected_revision"))
        except adv.RevisionConflictError as rev_err:
            latest = adv.get_day_assignments_grouped()
            raise HTTPException(status_code=409, detail={"message": str(rev_err), "stale_conflict": True, "days": latest["days"], "day_status": latest["status"]})
        grouped = adv.get_day_assignments_grouped()
        analysis = ce.analyze_and_propose_resolutions(data)
        return {
            "status": "saved",
            "valid": True,
            "day": day,
            "saved_at": saved["saved_at"],
            "count": saved["count"],
            "revision": saved["revision"],
            "days": grouped["days"],
            "day_status": grouped["status"],
            "validation": analysis,
        }


@app.put("/api/admin/day-assignments")
def save_complete_weekly_assignments(payload: Dict[str, Any]):
    with adv.atomic_db_lock():
        data = LATEST_REQUEST_DATA or _get_merged_data()
        grouped_before = adv.get_day_assignments_grouped()
        raw_days = payload.get("days", {})
        days_to_update = [d for d in (payload.get("days_to_update") or adv.WEEK_DAYS) if d in adv.WEEK_DAYS]
        exp_revs = payload.get("expected_revisions")
        by_day = {
            d: (raw_days.get(d, []) if d in days_to_update else grouped_before["days"].get(d, []))
            for d in adv.WEEK_DAYS
        }
        # Strict global validation BEFORE any DB write
        normalized = _validate_and_normalize_day_items(by_day, data, strict=True)
        try:
            grouped = adv.save_all_day_assignments(normalized, days_to_update=days_to_update, expected_revisions=exp_revs)
        except adv.RevisionConflictError as rev_err:
            latest = adv.get_day_assignments_grouped()
            raise HTTPException(
                status_code=409,
                detail={
                    "message": str(rev_err),
                    "stale_conflict": True,
                    "days": latest["days"],
                    "day_status": latest["status"],
                },
            )
        analysis = ce.analyze_and_propose_resolutions(data)
        return {
            "status": "saved",
            "valid": True,
            "days": grouped["days"],
            "day_status": grouped["status"],
            "validation": analysis,
        }


@app.get("/api/admin/audit-log")
def get_persistence_audit_log(limit: int = 50):
    return adv.list_audit_logs(limit=limit)


@app.post("/api/admin/day-assignments/recover-snapshot")
def recover_day_assignments_snapshot(payload: Optional[Dict[str, Any]] = None):
    with adv.atomic_db_lock():
        day = (payload or {}).get("day")
        if day and day not in adv.WEEK_DAYS:
            raise HTTPException(status_code=422, detail=f"Invalid day: {day}")
        res = adv.recover_latest_snapshot(day=day)
        grouped = adv.get_day_assignments_grouped()
        return {**res, "days": grouped["days"], "day_status": grouped["status"]}


@app.delete("/api/admin/day-assignments/{day}/{assignment_id}")
def delete_single_day_assignment(day: str, assignment_id: str):
    if day not in adv.WEEK_DAYS:
        raise HTTPException(status_code=422, detail=f"Invalid day: {day}")
    with adv.atomic_db_lock():
        if not adv.delete_day_assignment(day, assignment_id):
            raise HTTPException(status_code=404, detail="Assignment not found")
        data = LATEST_REQUEST_DATA or _get_merged_data()
        grouped = adv.get_day_assignments_grouped()
        analysis = ce.analyze_and_propose_resolutions(data)
        return {
            "status": "deleted",
            "day": day,
            "id": assignment_id,
            "days": grouped["days"],
            "day_status": grouped["status"],
            "validation": analysis,
        }


if __name__ == "__main__":
    print("=" * 70)
    print(" Starting SDMCET CSE Timetable Server on http://127.0.0.1:8000")
    print(" Interactive API Docs (Swagger): http://127.0.0.1:8000/docs")
    print("=" * 70)
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
