"""Persistent department-wide timetable administration features.

SQLite-backed versions, faculty availability, resource registry, dynamic
elective groups with student allocations, validation, manual edits,
comparisons, day-wise weekly assignments, and generation quality reporting.
"""
import json
import logging
import os
import re
import sqlite3
import threading
import uuid
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime

DB_PATH = os.environ.get("CAMPUSFLOW_DB", os.path.join(os.path.dirname(__file__), "campusflow_admin.db"))
WEEK_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
SATURDAY_CLOSING_MINUTES = 12 * 60 + 30  # 12:30 PM strict institutional closing time
DB_WRITE_LOCK = threading.RLock()
logger = logging.getLogger("campusflow.persistence")


class RevisionConflictError(Exception):
    """Raised when an outdated client save request conflicts with a newer DB revision."""
    def __init__(self, day: str, expected_revision: int, current_revision: int):
        self.day = day
        self.expected_revision = expected_revision
        self.current_revision = current_revision
        super().__init__(
            f"Stale save rejected for {day}: your view (revision {expected_revision}) is behind current database revision {current_revision}. Reloading latest saved assignments."
        )


@contextmanager
def atomic_db_lock():
    """Serialize validate-and-save transactions so concurrent requests cannot introduce clashes."""
    with DB_WRITE_LOCK:
        yield


def parse_time_to_minutes(time_str):
    """Parse '08:00 AM', '12:30 PM', '1:30 PM', '14:30', etc. into minutes since midnight."""
    if not time_str:
        return None
    s = str(time_str).strip().upper()
    m = re.match(r"^(\d{1,2}):(\d{2})(?:\s*(AM|PM))?$", s)
    if not m:
        return None
    hh = int(m.group(1))
    mm = int(m.group(2))
    ampm = m.group(3)
    if ampm == "PM" and hh != 12:
        hh += 12
    elif ampm == "AM" and hh == 12:
        hh = 0
    if hh < 0 or hh > 23 or mm < 0 or mm > 59:
        return None
    return hh * 60 + mm


def parse_entry_time_range(entry, slot_map=None):
    """Return (start_minutes, end_minutes) for an entry using explicit times or slot_map."""
    st = parse_time_to_minutes(entry.get("start_time"))
    et = parse_time_to_minutes(entry.get("end_time"))
    if st is not None and et is not None:
        return st, et
    time_field = entry.get("time") or ""
    if time_field:
        parts = re.split(r"\s*[–-]\s*", str(time_field).strip())
        if len(parts) == 2:
            st2 = parse_time_to_minutes(parts[0])
            et2 = parse_time_to_minutes(parts[1])
            if st2 is not None and et2 is not None:
                return st2, et2
    if slot_map:
        sids = entry.get("slot_ids") or ([entry.get("slot_id")] if entry.get("slot_id") is not None else [])
        sids = [int(s) for s in sids if str(s).isdigit() and int(s) in slot_map]
        if sids:
            return (
                parse_time_to_minutes(slot_map[min(sids)].start_time),
                parse_time_to_minutes(slot_map[max(sids)].end_time),
            )
    return None, None


def validate_saturday_cutoff(entry, slot_map=None):
    """Return error message if a Saturday entry starts at/after 12:30 PM or ends after 12:30 PM."""
    if str(entry.get("day") or "").strip().lower() != "saturday":
        return None
    sids = entry.get("slot_ids") or ([entry.get("slot_id")] if entry.get("slot_id") is not None else [])
    for raw_sid in sids:
        if str(raw_sid).isdigit():
            sid = int(raw_sid)
            if sid >= 6:
                return f"Saturday classes must finish by 12:30 PM (slot {sid} is prohibited on Saturday)."
            if slot_map and sid in slot_map and not getattr(slot_map[sid], "is_saturday_valid", True):
                return f"Saturday classes must finish by 12:30 PM (slot {sid} is not permitted on Saturday)."
    st, et = parse_entry_time_range(entry, slot_map)
    if st is not None and et is not None and et <= st:
        return "End time must be after start time."
    if st is not None and st >= SATURDAY_CLOSING_MINUTES:
        return f"Saturday classes cannot start at or after 12:30 PM ({entry.get('start_time') or entry.get('time')})."
    if et is not None and et > SATURDAY_CLOSING_MINUTES:
        return f"Saturday classes must finish by 12:30 PM; {entry.get('end_time') or entry.get('time')} exceeds closing time."
    return None


def connect():
    c = sqlite3.connect(DB_PATH, timeout=30.0, isolation_level=None)
    c.row_factory = sqlite3.Row
    try:
        c.execute("PRAGMA journal_mode=WAL;")
        c.execute("PRAGMA synchronous=NORMAL;")
        c.execute("PRAGMA foreign_keys=ON;")
    except sqlite3.Error:
        pass
    c.executescript("""
    CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, created_at TEXT, payload TEXT);
    CREATE TABLE IF NOT EXISTS availability(id INTEGER PRIMARY KEY AUTOINCREMENT, teacher_id TEXT, day TEXT, slot_id INTEGER, unavailable INTEGER DEFAULT 1, UNIQUE(teacher_id,day,slot_id));
    CREATE TABLE IF NOT EXISTS resources(id TEXT PRIMARY KEY, payload TEXT);
    CREATE TABLE IF NOT EXISTS elective_groups(id TEXT PRIMARY KEY, payload TEXT);
    CREATE TABLE IF NOT EXISTS edit_history(id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, before_payload TEXT, after_payload TEXT);
    CREATE TABLE IF NOT EXISTS lab_assignments(id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS day_assignments(id TEXT PRIMARY KEY, day TEXT NOT NULL, semester INTEGER NOT NULL, division_id TEXT NOT NULL, payload TEXT NOT NULL, updated_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS day_save_meta(day TEXT PRIMARY KEY, saved_at TEXT NOT NULL, count INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS catalog_state(key TEXT PRIMARY KEY, payload TEXT NOT NULL, updated_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS save_audit_log(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        action TEXT NOT NULL,
        scope TEXT NOT NULL,
        day TEXT,
        semester INTEGER,
        division_id TEXT,
        affected_count INTEGER DEFAULT 0,
        status TEXT NOT NULL,
        details TEXT,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS day_assignments_snapshot(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        reason TEXT NOT NULL,
        day TEXT,
        payload TEXT NOT NULL
    );
    """)
    # Safe additive schema migrations (preserves all existing records)
    da_cols = {r[1] for r in c.execute("PRAGMA table_info(day_assignments)").fetchall()}
    if "created_at" not in da_cols:
        c.execute("ALTER TABLE day_assignments ADD COLUMN created_at TEXT")
    if "revision" not in da_cols:
        c.execute("ALTER TABLE day_assignments ADD COLUMN revision INTEGER NOT NULL DEFAULT 1")
    meta_cols = {r[1] for r in c.execute("PRAGMA table_info(day_save_meta)").fetchall()}
    if "revision" not in meta_cols:
        c.execute("ALTER TABLE day_save_meta ADD COLUMN revision INTEGER NOT NULL DEFAULT 1")
    c.execute("CREATE INDEX IF NOT EXISTS idx_day_assignments_scope ON day_assignments(day, semester, division_id)")
    return c


def log_audit(action, scope="global", day=None, semester=None, division_id=None, affected_count=0, status="SUCCESS", details=""):
    now = datetime.now().isoformat(timespec="seconds")
    logger.info("action=%s scope=%s day=%s sem=%s div=%s count=%s status=%s %s", action, scope, day, semester, division_id, affected_count, status, details)
    try:
        c = connect()
        try:
            c.execute(
                "INSERT INTO save_audit_log(action, scope, day, semester, division_id, affected_count, status, details, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (action, scope, day, semester, division_id, int(affected_count or 0), status, str(details or "")[:1000], now),
            )
        finally:
            c.close()
    except Exception:
        pass


def list_audit_logs(limit=50):
    c = connect()
    try:
        rows = c.execute("SELECT * FROM save_audit_log ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
        return [dict(r) for r in rows]
    finally:
        c.close()


def _write_snapshot(c, reason, day=None):
    now = datetime.now().isoformat(timespec="seconds")
    if day:
        rows = c.execute("SELECT id, day, semester, division_id, payload, updated_at, COALESCE(created_at, updated_at) as created_at, COALESCE(revision, 1) as revision FROM day_assignments WHERE day=?", (day,)).fetchall()
    else:
        rows = c.execute("SELECT id, day, semester, division_id, payload, updated_at, COALESCE(created_at, updated_at) as created_at, COALESCE(revision, 1) as revision FROM day_assignments").fetchall()
    snap = [dict(r) for r in rows]
    c.execute("INSERT INTO day_assignments_snapshot(created_at, reason, day, payload) VALUES(?,?,?,?)", (now, reason, day, json.dumps(snap)))
    c.execute("DELETE FROM day_assignments_snapshot WHERE id NOT IN (SELECT id FROM day_assignments_snapshot ORDER BY id DESC LIMIT 30)")


def recover_latest_snapshot(day=None):
    now = datetime.now().isoformat(timespec="seconds")
    c = connect()
    try:
        if day:
            row = c.execute("SELECT * FROM day_assignments_snapshot WHERE day=? OR day IS NULL ORDER BY id DESC LIMIT 1", (day,)).fetchone()
        else:
            row = c.execute("SELECT * FROM day_assignments_snapshot ORDER BY id DESC LIMIT 1").fetchone()
        if not row:
            return {"status": "no_snapshot", "restored": 0}
        snap = json.loads(row["payload"])
        c.execute("BEGIN IMMEDIATE")
        target_days = [day] if day else sorted({r["day"] for r in snap})
        for d in target_days:
            c.execute("DELETE FROM day_assignments WHERE day=?", (d,))
        restored = 0
        for r in snap:
            if day and r["day"] != day:
                continue
            c.execute(
                "INSERT INTO day_assignments(id, day, semester, division_id, payload, created_at, updated_at, revision) VALUES(?,?,?,?,?,?,?,?)",
                (r["id"], r["day"], int(r["semester"]), r["division_id"], r["payload"], r.get("created_at") or now, now, int(r.get("revision") or 1) + 1),
            )
            restored += 1
        for d in target_days:
            cnt = c.execute("SELECT COUNT(*) FROM day_assignments WHERE day=?", (d,)).fetchone()[0]
            c.execute(
                "INSERT INTO day_save_meta(day, saved_at, count, revision) VALUES(?,?,?,1) ON CONFLICT(day) DO UPDATE SET saved_at=excluded.saved_at, count=excluded.count, revision=day_save_meta.revision+1",
                (d, now, cnt),
            )
        c.execute("COMMIT")
        log_audit("RECOVER_SNAPSHOT", scope="day" if day else "weekly", day=day, affected_count=restored, status="SUCCESS", details=f"Snapshot #{row['id']}")
        return {"status": "recovered", "snapshot_id": row["id"], "restored": restored}
    except Exception:
        try:
            c.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        c.close()


def dump(obj):
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "dict"):
        return obj.dict()
    return obj


def save_version(response, name="Generated timetable"):
    c = connect()
    payload = dump(response)
    now = datetime.now().isoformat(timespec="seconds")
    cur = c.execute(
        "INSERT INTO versions(name,created_at,payload) VALUES(?,?,?)",
        (name, now, json.dumps(payload, default=lambda x: dump(x))),
    )
    c.commit()
    vid = cur.lastrowid
    c.close()
    return {"id": vid, "name": name, "created_at": now}


def list_versions():
    c = connect()
    rows = c.execute("SELECT id,name,created_at FROM versions ORDER BY id DESC").fetchall()
    c.close()
    return [dict(r) for r in rows]


def get_version(vid):
    c = connect()
    row = c.execute("SELECT * FROM versions WHERE id=?", (vid,)).fetchone()
    c.close()
    if not row:
        return None
    return {"id": row["id"], "name": row["name"], "created_at": row["created_at"], "payload": json.loads(row["payload"])}


def get_latest_version():
    c = connect()
    row = c.execute("SELECT * FROM versions ORDER BY id DESC LIMIT 1").fetchone()
    c.close()
    if not row:
        return None
    return {"id": row["id"], "name": row["name"], "created_at": row["created_at"], "payload": json.loads(row["payload"])}


def set_availability(teacher_id, day, slot_id, unavailable=True):
    c = connect()
    c.execute(
        "INSERT INTO availability(teacher_id,day,slot_id,unavailable) VALUES(?,?,?,?) "
        "ON CONFLICT(teacher_id,day,slot_id) DO UPDATE SET unavailable=excluded.unavailable",
        (teacher_id, day, slot_id, int(unavailable)),
    )
    c.commit()
    c.close()
    return {"teacher_id": teacher_id, "day": day, "slot_id": slot_id, "unavailable": unavailable}


def get_availability(teacher_id=None):
    c = connect()
    rows = c.execute(
        "SELECT teacher_id,day,slot_id,unavailable FROM availability"
        + (" WHERE teacher_id=?" if teacher_id else "")
        + " ORDER BY day,slot_id",
        ((teacher_id,) if teacher_id else ()),
    ).fetchall()
    c.close()
    return [dict(r) for r in rows]


def _schedule(payload):
    return payload.get("schedule", []) if isinstance(payload, dict) else []


def _extract_elective_student_tokens(entry):
    """Return normalized set of student/group tokens & participating divisions for an entry."""
    div_id = str(entry.get("division_id") or "")
    batch_name = str(entry.get("batch_name") or "Full Class")
    stype = str(entry.get("subject_category") or entry.get("session_type") or entry.get("type") or "theory").lower()
    eg_id = entry.get("elective_group_id") or entry.get("elective_group")
    is_elective = bool(eg_id) or stype in ("open_elective", "department_elective", "professional_elective", "elective")
    raw_allocs = [str(s).strip().upper() for s in (entry.get("student_allocations") or []) if str(s).strip()]
    shared_divs = [str(d).strip() for d in (entry.get("shared_divisions") or []) if str(d).strip()]
    participating_divs = set(shared_divs)
    if div_id:
        participating_divs.add(div_id)
    for tok in raw_allocs:
        if ":" in tok:
            participating_divs.add(tok.split(":", 1)[0])

    if not is_elective:
        b_upper = batch_name.strip().upper()
        if b_upper in ("FULL CLASS", "ALL", ""):
            return True, is_elective, participating_divs, {f"DIV_FULL:{div_id}".upper()}
        sub_batches = [b.strip() for b in batch_name.split(",") if b.strip()]
        toks = {f"{div_id}:{b}".upper() for b in (sub_batches or [batch_name])}
        return False, is_elective, participating_divs, toks

    # Elective entry
    tokens = set(raw_allocs)
    sgroup = str(entry.get("student_group") or batch_name or "").strip()
    if not tokens:
        if sgroup.upper() in ("FULL CLASS", "ALL", ""):
            for d in participating_divs:
                tokens.add(f"DIV_FULL:{d}".upper())
        else:
            for d in participating_divs:
                tokens.add(f"{d}:{sgroup}".upper())
    return (sgroup.upper() in ("FULL CLASS", "ALL")), is_elective, participating_divs, tokens


def validate_schedule(payload, availability=None):
    schedule = _schedule(payload)
    av = availability if availability is not None else get_availability()
    unavailable = {(x["teacher_id"], x["day"], int(x["slot_id"])) for x in av if x["unavailable"]}

    teacher_entries = defaultdict(list)
    room_entries = defaultdict(list)
    batch_entries = defaultdict(list)
    daily_teacher_slots = defaultdict(list)
    violations = []
    soft_warnings = []
    recommendations = []

    by_day_slot = defaultdict(list)

    def _entry_summary(x):
        time_lbl = x.get("time") or f"Slot {x.get('slot_id')}"
        return (
            f"{x.get('division_name') or x.get('division_id')} · "
            f"{x.get('course_code') or ''} ({x.get('course_name') or ''}) · "
            f"{x.get('day')} {time_lbl} · "
            f"{x.get('room_name') or x.get('room_id') or ''} · "
            f"{x.get('primary_teacher_name') or x.get('primary_teacher_id') or ''}"
        )

    def _is_same_combined_session(a, b):
        if a is b:
            return True
        cg_a = a.get("combined_group_id") or a.get("elective_group_id")
        cg_b = b.get("combined_group_id") or b.get("elective_group_id")
        return bool(
            cg_a and cg_b and cg_a == cg_b
            and str(a.get("course_code") or "").strip().upper() == str(b.get("course_code") or "").strip().upper()
            and a.get("primary_teacher_id") == b.get("primary_teacher_id")
            and a.get("room_id") == b.get("room_id")
        )

    for x in schedule:
        day = x.get("day")
        slot = int(x.get("slot_id", 0))
        tid = x.get("primary_teacher_id")
        rid = x.get("room_id")
        did = x.get("division_id")
        batchname = x.get("batch_name", "Full Class")

        sat_err = validate_saturday_cutoff(x)
        if sat_err:
            violations.append({
                "type": "saturday_closing_time_violation",
                "conflict_type": "Saturday Closing Time Violation",
                "title": f"Saturday Cutoff Exceeded ({x.get('course_code')})",
                "description": sat_err,
                "semester": x.get("semester"),
                "division": x.get("division_name") or did,
                "day": day,
                "time": x.get("time") or f"Period {slot}",
                "subject": f"{x.get('course_code')} ({x.get('course_name')})",
                "involved_entity": x.get("primary_teacher_name") or tid,
                "existing_assignment": _entry_summary(x),
                "conflicting_assignment": sat_err,
                "slot_id": slot,
                "entry_id": x.get("entry_id"),
                "reason": sat_err,
            })

        if rid:
            room_entries[(day, slot, rid)].append(x)

        ids = [tid] + list(x.get("secondary_teacher_ids") or [])
        clean_ids = [v for v in ids if v]
        if len(clean_ids) != len(set(clean_ids)):
            violations.append({
                "type": "duplicate_faculty_assignment",
                "conflict_type": "Duplicate Faculty in Session",
                "title": f"Duplicate Faculty ({x.get('course_code')})",
                "description": f"{_entry_summary(x)} assigns the same faculty member to multiple roles in one session.",
                "semester": x.get("semester"),
                "division": x.get("division_name") or did,
                "day": day,
                "time": x.get("time") or f"Period {slot}",
                "subject": f"{x.get('course_code')} ({x.get('course_name')})",
                "involved_entity": ", ".join(clean_ids),
                "existing_assignment": _entry_summary(x),
                "conflicting_assignment": "Same faculty repeated as primary and additional instructor",
                "slot_id": slot,
                "entry_id": x.get("entry_id"),
            })
        for t in set(clean_ids):
            teacher_entries[(day, slot, t)].append(x)
            daily_teacher_slots[(day, t)].append((slot, x))
            if (t, day, slot) in unavailable:
                violations.append({
                    "type": "faculty_unavailable",
                    "conflict_type": "Faculty Unavailable",
                    "title": f"Unavailable Faculty Scheduled ({t})",
                    "description": f"Faculty {t} is marked unavailable on {day} Period {slot} ({x.get('time') or ''}) for {x.get('course_code')}.",
                    "semester": x.get("semester"),
                    "division": x.get("division_name") or did,
                    "day": day,
                    "time": x.get("time") or f"Period {slot}",
                    "subject": f"{x.get('course_code')} ({x.get('course_name')})",
                    "involved_entity": t,
                    "teacher_id": t,
                    "existing_assignment": _entry_summary(x),
                    "conflicting_assignment": f"Marked unavailable on {day} Period {slot}",
                    "slot_id": slot,
                    "entry_id": x.get("entry_id"),
                })

        is_full, is_elective, part_divs, tokens = _extract_elective_student_tokens(x)
        if not is_elective and not is_full:
            for b in [v.strip() for v in str(batchname).split(",") if v.strip()]:
                batch_entries[(day, slot, did, b)].append(x)

        by_day_slot[(day, slot)].append((x, is_full, is_elective, part_divs, tokens))

    for (day, slot, t), items in teacher_entries.items():
        if len(items) > 1:
            unique_items = [items[0]]
            for cand in items[1:]:
                if not any(_is_same_combined_session(u, cand) for u in unique_items):
                    unique_items.append(cand)
            if len(unique_items) > 1:
                a, b = unique_items[0], unique_items[1]
                tname = a.get("primary_teacher_name") if a.get("primary_teacher_id") == t else t
                violations.append({
                    "type": "faculty_clash",
                    "conflict_type": "Faculty Time Clash",
                    "key": [day, slot, t],
                    "count": len(unique_items),
                    "title": f"Faculty Clash: {tname} on {day} Period {slot}",
                    "description": f"{tname} is assigned to multiple classes at {day} ({a.get('time') or f'Period {slot}'}): [{_entry_summary(a)}] vs [{_entry_summary(b)}].",
                    "semester": f"{a.get('division_id')} vs {b.get('division_id')}",
                    "division": f"{a.get('division_name') or a.get('division_id')} vs {b.get('division_name') or b.get('division_id')}",
                    "day": day,
                    "time": a.get("time") or f"Period {slot}",
                    "subject": f"{a.get('course_code')} vs {b.get('course_code')}",
                    "involved_entity": tname,
                    "existing_assignment": _entry_summary(a),
                    "conflicting_assignment": _entry_summary(b),
                })

    for (day, slot, rid), items in room_entries.items():
        if len(items) > 1:
            unique_items = [items[0]]
            for cand in items[1:]:
                if not any(_is_same_combined_session(u, cand) for u in unique_items):
                    unique_items.append(cand)
            if len(unique_items) > 1:
                a, b = unique_items[0], unique_items[1]
                rname = a.get("room_name") or rid
                violations.append({
                    "type": "room_clash",
                    "conflict_type": "Room Double-Booking",
                    "key": [day, slot, rid],
                    "count": len(unique_items),
                    "title": f"Room Clash: {rname} on {day} Period {slot}",
                    "description": f"{rname} is booked twice on {day} ({a.get('time') or f'Period {slot}'}): [{_entry_summary(a)}] vs [{_entry_summary(b)}].",
                    "semester": f"{a.get('division_id')} vs {b.get('division_id')}",
                    "division": f"{a.get('division_name') or a.get('division_id')} vs {b.get('division_name') or b.get('division_id')}",
                    "day": day,
                    "time": a.get("time") or f"Period {slot}",
                    "subject": f"{a.get('course_code')} vs {b.get('course_code')}",
                    "involved_entity": rname,
                    "existing_assignment": _entry_summary(a),
                    "conflicting_assignment": _entry_summary(b),
                })

    for (day, slot, did, bname), items in batch_entries.items():
        if len(items) > 1:
            a, b = items[0], items[1]
            violations.append({
                "type": "batch_clash",
                "conflict_type": "Batch Overlap Clash",
                "key": [day, slot, did, bname],
                "count": len(items),
                "title": f"Batch Clash: {did} Batch {bname}",
                "description": f"Batch {bname} of {a.get('division_name') or did} has overlapping sessions on {day} ({a.get('time') or f'Period {slot}'}): {a.get('course_code')} vs {b.get('course_code')}.",
                "division": a.get("division_name") or did,
                "day": day,
                "time": a.get("time") or f"Period {slot}",
                "subject": f"{a.get('course_code')} vs {b.get('course_code')}",
                "involved_entity": f"{did} Batch {bname}",
                "existing_assignment": _entry_summary(a),
                "conflicting_assignment": _entry_summary(b),
            })

    # Check division full-class clashes and elective student-group clashes
    for (day, slot), entries in by_day_slot.items():
        n = len(entries)
        for i in range(n):
            xi, full_i, elec_i, divs_i, toks_i = entries[i]
            for j in range(i + 1, n):
                xj, full_j, elec_j, divs_j, toks_j = entries[j]
                if _is_same_combined_session(xi, xj):
                    continue
                if not (divs_i & divs_j) and not (toks_i & toks_j):
                    continue
                if (full_i or full_j) and (divs_i & divs_j):
                    overlap_divs = sorted(divs_i & divs_j)
                    vtype = "elective_full_class_clash" if (elec_i or elec_j) else "section_clash"
                    violations.append({
                        "type": vtype,
                        "conflict_type": "Elective / Division Student Clash" if (elec_i or elec_j) else "Division Clash",
                        "title": f"Student/Division Overlap in {', '.join(overlap_divs)}",
                        "description": f"Overlapping full-class/elective sessions on {day} ({xi.get('time') or f'Period {slot}'}) in {', '.join(overlap_divs)}: {xi.get('course_code')} vs {xj.get('course_code')}.",
                        "day": day,
                        "slot_id": slot,
                        "time": xi.get("time") or f"Period {slot}",
                        "division": ", ".join(overlap_divs),
                        "divisions": overlap_divs,
                        "subject": f"{xi.get('course_code')} vs {xj.get('course_code')}",
                        "involved_entity": ", ".join(overlap_divs),
                        "existing_assignment": _entry_summary(xi),
                        "conflicting_assignment": _entry_summary(xj),
                        "entries": [xi.get("entry_id"), xj.get("entry_id")],
                    })
                    continue
                if elec_i or elec_j:
                    overlap_tokens = sorted(toks_i & toks_j)
                    if overlap_tokens:
                        violations.append({
                            "type": "elective_student_clash",
                            "conflict_type": "Elective Student Allocation Clash",
                            "title": f"Elective Student Overlap ({', '.join(overlap_tokens[:3])})",
                            "description": f"Students ({', '.join(overlap_tokens)}) overlap on {day} ({xi.get('time') or f'Period {slot}'}) between {xi.get('course_code')} and {xj.get('course_code')}.",
                            "day": day,
                            "slot_id": slot,
                            "time": xi.get("time") or f"Period {slot}",
                            "subject": f"{xi.get('course_code')} vs {xj.get('course_code')}",
                            "involved_entity": ", ".join(overlap_tokens[:5]),
                            "overlapping_students": overlap_tokens,
                            "existing_assignment": _entry_summary(xi),
                            "conflicting_assignment": _entry_summary(xj),
                            "entries": [xi.get("entry_id"), xj.get("entry_id")],
                        })

    # Validate continuous laboratory blocks (supports both 2-hour and 3-hour continuous labs)
    lab_groups = defaultdict(list)
    for x in schedule:
        if x.get("is_lab") or x.get("type") == "lab":
            key = (x.get("course_id"), x.get("division_id"), x.get("batch_name"), x.get("day"))
            lab_groups[key].append(x)
    for key, items in lab_groups.items():
        slots = sorted({int(x.get("slot_id", 0)) for x in items})
        if len(slots) not in (2, 3):
            violations.append({
                "type": "lab_duration_invalid",
                "conflict_type": "Laboratory Duration Error",
                "title": f"Invalid Lab Duration ({key[0]} · {key[3]})",
                "description": f"Laboratory {key[0]} ({key[1]} Batch {key[2]}) on {key[3]} has {len(slots)} period(s); expected 2 or 3 continuous periods.",
                "key": list(key),
                "day": key[3],
                "division": key[1],
                "subject": key[0],
                "involved_entity": f"Batch {key[2]}",
                "existing_assignment": _entry_summary(items[0]),
                "conflicting_assignment": f"Slot count {len(slots)}",
                "entries": len(items),
            })
            continue
        is_cont = all(slots[idx + 1] == slots[idx] + 1 for idx in range(len(slots) - 1))
        if not is_cont:
            violations.append({
                "type": "lab_periods_not_consecutive",
                "conflict_type": "Non-Consecutive Lab Slots",
                "title": f"Non-Consecutive Lab Slots ({key[0]})",
                "description": f"Laboratory {key[0]} ({key[1]} Batch {key[2]}) slots {slots} on {key[3]} are not continuous.",
                "key": list(key),
                "slots": slots,
                "day": key[3],
                "division": key[1],
                "subject": key[0],
                "existing_assignment": _entry_summary(items[0]),
                "conflicting_assignment": f"Non-adjacent slots {slots}",
            })

    # Soft constraint warnings (informational only — NEVER block generation)
    for (day, t), slot_items in daily_teacher_slots.items():
        uniq_slots = sorted({s for s, _ in slot_items})
        streak = 1
        max_streak = 1
        for k in range(1, len(uniq_slots)):
            if uniq_slots[k] == uniq_slots[k - 1] + 1:
                streak += 1
                max_streak = max(max_streak, streak)
            else:
                streak = 1
        if max_streak >= 3:
            tname = slot_items[0][1].get("primary_teacher_name") or t
            soft_warnings.append({
                "type": "consecutive_teaching_hours",
                "severity": "soft_warning",
                "title": f"Consecutive Teaching Stretch: {tname} on {day}",
                "description": f"{tname} has {max_streak} consecutive teaching hours on {day} (slots {uniq_slots}).",
            })
            recommendations.append(f"Consider spreading {tname}'s {day} classes across morning and afternoon sessions.")

    return {
        "valid": not violations,
        "violations": violations,
        "unresolved_clashes": violations,
        "hard_constraint_violations": len(violations),
        "soft_warnings": soft_warnings,
        "soft_warning_count": len(soft_warnings),
        "recommendations": recommendations,
    }


def workload_report(schedule, teachers):
    # Each hourly timetable row contributes one real teaching hour. A two-hour
    # laboratory is represented by two consecutive rows, not one credit-hour.
    hours = Counter()
    credits = defaultdict(dict)
    for x in schedule:
        assigned = [x.get("primary_teacher_id")] + list(x.get("secondary_teacher_ids", []))
        for teacher_id in set(filter(None, assigned)):
            hours[teacher_id] += 1
            course_key = x.get("course_id") or x.get("course_code") or x.get("subject_code")
            credits[teacher_id][course_key] = 1 if x.get("is_lab") or x.get("type") == "lab" else int(x.get("credits", 0) or 0)
    return [
        {
            "teacher_id": t.get("id"),
            "faculty": t.get("name"),
            "hours": hours[t.get("id")],
            "periods": hours[t.get("id")],
            "assigned_course_credits": sum(credits[t.get("id")].values()),
        }
        for t in teachers
    ]


def quality_report(payload, teachers, rooms, resolved=0, missing=None):
    s = _schedule(payload)
    labs = [x for x in s if x.get("is_lab") or x.get("type") == "lab"]
    return {
        "total_subjects_scheduled": len(set(x.get("course_id") for x in s)),
        "total_theory_periods": sum(1 for x in s if x.get("type") == "theory"),
        "total_elective_periods": sum(1 for x in s if x.get("elective_group_id") or x.get("subject_category") in ("open_elective", "department_elective")),
        "total_laboratory_sessions": len(set((x.get("course_id"), x.get("day"), x.get("batch_name"), int(x.get("slot_id", 0)) - int(x.get("consecutive_index", 1)) + 1) for x in labs)),
        "total_faculty_assigned": len(set(tid for x in s for tid in [x.get("primary_teacher_id")] + list(x.get("secondary_teacher_ids", [])) if tid)),
        "total_classrooms_utilized": len(set(x.get("room_id") for x in s if x.get("room_id") and x.get("type") != "lab")),
        "total_laboratory_resources_utilized": len(set(x.get("room_id") for x in labs if x.get("room_id"))),
        "faculty_workload": workload_report(s, teachers),
        "resolved_clashes": resolved,
        "unresolved_clashes": len(validate_schedule(payload)["unresolved_clashes"]),
        "missing_or_incomplete_input_data": missing or [],
    }


def compare_versions(a, b):
    sa = _schedule(a["payload"])
    sb = _schedule(b["payload"])

    def key(x):
        return x.get("entry_id") or "|".join(str(x.get(k, "")) for k in ("course_id", "division_id", "batch_name", "consecutive_index"))

    ma = {key(x): x for x in sa}
    mb = {key(x): x for x in sb}
    changes = []
    for k in sorted(set(ma) | set(mb)):
        x, y = ma.get(k), mb.get(k)
        if x is None:
            changes.append({"change": "added", "after": y})
        elif y is None:
            changes.append({"change": "removed", "before": x})
        else:
            fields = ("day", "slot_id", "primary_teacher_id", "room_id")
            diff = {f: {"before": x.get(f), "after": y.get(f)} for f in fields if x.get(f) != y.get(f)}
            if diff:
                changes.append({"change": "modified", "entry_id": k, "fields": diff})
    return {"from_version": a["id"], "to_version": b["id"], "changes": changes}


def edit_entry(payload, entry_id, patch):
    before = json.loads(json.dumps(payload))
    found = False
    for item in payload.get("schedule", []):
        if item.get("entry_id") == entry_id:
            item.update(patch)
            found = True
            break
    if not found:
        return None
    c = connect()
    c.execute(
        "INSERT INTO edit_history(created_at,before_payload,after_payload) VALUES(?,?,?)",
        (datetime.now().isoformat(timespec="seconds"), json.dumps(before), json.dumps(payload)),
    )
    c.commit()
    c.close()
    return {"payload": payload, "validation": validate_schedule(payload)}


def revert_last():
    c = connect()
    row = c.execute("SELECT * FROM edit_history ORDER BY id DESC LIMIT 1").fetchone()
    if not row:
        c.close()
        return None
    c.execute("DELETE FROM edit_history WHERE id=?", (row["id"],))
    c.commit()
    c.close()
    return json.loads(row["before_payload"])


def upsert_resource(resource):
    rid = resource["id"]
    c = connect()
    c.execute(
        "INSERT INTO resources(id,payload) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
        (rid, json.dumps(resource)),
    )
    c.commit()
    c.close()
    return resource


def list_resources():
    c = connect()
    rows = c.execute("SELECT payload FROM resources").fetchall()
    c.close()
    return [json.loads(r[0]) for r in rows]


def delete_resource(rid):
    c = connect()
    cur = c.execute("DELETE FROM resources WHERE id=?", (rid,))
    c.commit()
    n = cur.rowcount
    c.close()
    return bool(n)


# ---------------------------------------------------------------------------
# Dynamic Elective Group CRUD (preserves lab_assignments & day_assignments)
# ---------------------------------------------------------------------------
def list_elective_groups():
    c = connect()
    rows = c.execute("SELECT id, payload FROM elective_groups ORDER BY id").fetchall()
    c.close()
    result = []
    for r in rows:
        data = json.loads(r["payload"])
        data["id"] = r["id"]
        result.append(data)
    return result


def get_elective_group(group_id: str):
    c = connect()
    row = c.execute("SELECT payload FROM elective_groups WHERE id=?", (group_id,)).fetchone()
    c.close()
    if not row:
        return None
    data = json.loads(row[0])
    data["id"] = group_id
    return data


def save_elective_group(group):
    c = connect()
    gid = str(group.get("id") or ("EG_" + uuid.uuid4().hex[:10].upper()))
    record = dict(group)
    record["id"] = gid
    payload = json.dumps({k: v for k, v in record.items() if k != "id"})
    c.execute("INSERT OR REPLACE INTO elective_groups(id, payload) VALUES(?,?)", (gid, payload))
    c.commit()
    c.close()
    return get_elective_group(gid)


def delete_elective_group(group_id: str):
    c = connect()
    cur = c.execute("DELETE FROM elective_groups WHERE id=?", (group_id,))
    c.commit()
    c.close()
    return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Laboratory Assignments CRUD
# ---------------------------------------------------------------------------
def save_lab_assignment(assignment):
    c = connect()
    c.execute(
        "INSERT INTO lab_assignments(id,payload,created_at) VALUES(?,?,?) "
        "ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,created_at=excluded.created_at",
        (assignment["id"], json.dumps(assignment), datetime.now().isoformat(timespec="seconds")),
    )
    c.commit()
    c.close()
    return assignment


def list_lab_assignments():
    c = connect()
    rows = c.execute("SELECT payload FROM lab_assignments ORDER BY created_at,id").fetchall()
    c.close()
    return [json.loads(r[0]) for r in rows]


def delete_lab_assignment(assignment_id):
    c = connect()
    cur = c.execute("DELETE FROM lab_assignments WHERE id=?", (assignment_id,))
    c.commit()
    n = cur.rowcount
    c.close()
    return bool(n)


# ---------------------------------------------------------------------------
# Day-Wise Weekly Assignments CRUD (Monday - Saturday)
# ---------------------------------------------------------------------------
def list_day_assignments(day=None):
    c = connect()
    if day:
        rows = c.execute(
            "SELECT payload FROM day_assignments WHERE day=? ORDER BY semester, division_id, updated_at, id",
            (day,),
        ).fetchall()
    else:
        rows = c.execute(
            "SELECT payload FROM day_assignments ORDER BY day, semester, division_id, updated_at, id"
        ).fetchall()
    c.close()
    return [json.loads(r[0]) for r in rows]


def get_day_assignments_grouped():
    c = connect()
    try:
        rows = c.execute(
            "SELECT day, payload FROM day_assignments ORDER BY semester, division_id, updated_at, id"
        ).fetchall()
        meta_rows = c.execute("SELECT day, saved_at, count, COALESCE(revision, 1) as revision FROM day_save_meta").fetchall()
    finally:
        c.close()
    days = {d: [] for d in WEEK_DAYS}
    for r in rows:
        if r["day"] in days:
            days[r["day"]].append(json.loads(r["payload"]))
    meta_map = {
        r["day"]: {"saved": True, "saved_at": r["saved_at"], "count": r["count"], "revision": int(r["revision"] or 1)}
        for r in meta_rows
    }
    status = {}
    for d in WEEK_DAYS:
        if d in meta_map:
            status[d] = {
                "saved": True,
                "saved_at": meta_map[d]["saved_at"],
                "count": len(days[d]),
                "revision": meta_map[d]["revision"],
            }
        else:
            status[d] = {
                "saved": len(days[d]) > 0,
                "saved_at": None,
                "count": len(days[d]),
                "revision": 0,
            }
    return {"days": days, "status": status}


def save_day_assignments(day, items, scope_semester=None, scope_division_id=None, expected_revision=None):
    now = datetime.now().isoformat(timespec="seconds")
    c = connect()
    try:
        c.execute("BEGIN IMMEDIATE")
        meta_row = c.execute("SELECT COALESCE(revision, 0) as rev FROM day_save_meta WHERE day=?", (day,)).fetchone()
        cur_rev = int(meta_row["rev"]) if meta_row else 0
        if expected_revision is not None and int(expected_revision) != cur_rev:
            raise RevisionConflictError(day, int(expected_revision), cur_rev)

        _write_snapshot(c, reason=f"pre_save:{day}", day=day)

        # Scoped replacement: ONLY update rows within the explicitly requested (day, scope_semester, scope_division_id)
        if scope_division_id:
            c.execute("DELETE FROM day_assignments WHERE day=? AND division_id=?", (day, scope_division_id))
        elif scope_semester is not None:
            c.execute("DELETE FROM day_assignments WHERE day=? AND semester=?", (day, int(scope_semester)))
        else:
            c.execute("DELETE FROM day_assignments WHERE day=?", (day,))

        for item in items:
            aid = str(item.get("id") or uuid.uuid4().hex[:12].upper())
            item["id"] = aid
            item["day"] = day
            sem = int(item.get("semester") or 1)
            div_id = str(item.get("division_id") or "")
            item["updated_at"] = now
            c.execute(
                "INSERT INTO day_assignments(id, day, semester, division_id, payload, created_at, updated_at, revision) "
                "VALUES(?,?,?,?,?,?,?,1) "
                "ON CONFLICT(id) DO UPDATE SET day=excluded.day, semester=excluded.semester, division_id=excluded.division_id, "
                "payload=excluded.payload, updated_at=excluded.updated_at, revision=day_assignments.revision+1",
                (aid, day, sem, div_id, json.dumps(item), now, now),
            )

        total_for_day = c.execute("SELECT COUNT(*) FROM day_assignments WHERE day=?", (day,)).fetchone()[0]
        new_rev = cur_rev + 1
        c.execute(
            "INSERT INTO day_save_meta(day, saved_at, count, revision) VALUES(?,?,?,?) "
            "ON CONFLICT(day) DO UPDATE SET saved_at=excluded.saved_at, count=excluded.count, revision=?",
            (day, now, total_for_day, new_rev, new_rev),
        )
        c.execute("COMMIT")
        scope_lbl = f"div:{scope_division_id}" if scope_division_id else (f"sem:{scope_semester}" if scope_semester is not None else "day")
        log_audit("SAVE_DAY", scope=scope_lbl, day=day, semester=scope_semester, division_id=scope_division_id, affected_count=len(items), status="SUCCESS", details=f"rev={new_rev}, day_total={total_for_day}")
        return {"day": day, "saved_at": now, "count": total_for_day, "revision": new_rev, "assignments": items}
    except Exception as exc:
        try:
            c.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        log_audit("SAVE_DAY", scope="day", day=day, semester=scope_semester, division_id=scope_division_id, affected_count=len(items), status="FAILED_ROLLBACK", details=str(exc))
        raise
    finally:
        c.close()


def save_all_day_assignments(by_day, days_to_update=None, expected_revisions=None):
    now = datetime.now().isoformat(timespec="seconds")
    target_days = [d for d in (days_to_update or WEEK_DAYS) if d in WEEK_DAYS]
    c = connect()
    try:
        c.execute("BEGIN IMMEDIATE")
        if expected_revisions:
            for day in target_days:
                if day in expected_revisions and expected_revisions[day] is not None:
                    meta_row = c.execute("SELECT COALESCE(revision, 0) as rev FROM day_save_meta WHERE day=?", (day,)).fetchone()
                    cur_rev = int(meta_row["rev"]) if meta_row else 0
                    if int(expected_revisions[day]) != cur_rev:
                        raise RevisionConflictError(day, int(expected_revisions[day]), cur_rev)

        _write_snapshot(c, reason="pre_save:weekly", day=None)
        total_saved = 0
        for day in target_days:
            items = by_day.get(day, [])
            meta_row = c.execute("SELECT COALESCE(revision, 0) as rev FROM day_save_meta WHERE day=?", (day,)).fetchone()
            cur_rev = int(meta_row["rev"]) if meta_row else 0
            c.execute("DELETE FROM day_assignments WHERE day=?", (day,))
            for item in items:
                aid = str(item.get("id") or uuid.uuid4().hex[:12].upper())
                item["id"] = aid
                item["day"] = day
                sem = int(item.get("semester") or 1)
                div_id = str(item.get("division_id") or "")
                item["updated_at"] = now
                c.execute(
                    "INSERT INTO day_assignments(id, day, semester, division_id, payload, created_at, updated_at, revision) "
                    "VALUES(?,?,?,?,?,?,?,1) "
                    "ON CONFLICT(id) DO UPDATE SET day=excluded.day, semester=excluded.semester, division_id=excluded.division_id, "
                    "payload=excluded.payload, updated_at=excluded.updated_at, revision=day_assignments.revision+1",
                    (aid, day, sem, div_id, json.dumps(item), now, now),
                )
                total_saved += 1
            new_rev = cur_rev + 1
            c.execute(
                "INSERT INTO day_save_meta(day, saved_at, count, revision) VALUES(?,?,?,?) "
                "ON CONFLICT(day) DO UPDATE SET saved_at=excluded.saved_at, count=excluded.count, revision=?",
                (day, now, len(items), new_rev, new_rev),
            )
        c.execute("COMMIT")
        log_audit("SAVE_WEEKLY", scope="weekly", affected_count=total_saved, status="SUCCESS", details=f"days={','.join(target_days)}")
    except Exception as exc:
        try:
            c.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        log_audit("SAVE_WEEKLY", scope="weekly", affected_count=0, status="FAILED_ROLLBACK", details=str(exc))
        raise
    finally:
        c.close()
    return get_day_assignments_grouped()


def delete_day_assignment(day, assignment_id):
    now = datetime.now().isoformat(timespec="seconds")
    c = connect()
    try:
        c.execute("BEGIN IMMEDIATE")
        cur = c.execute("DELETE FROM day_assignments WHERE day=? AND id=?", (day, assignment_id))
        deleted = cur.rowcount > 0
        if deleted:
            cnt = c.execute("SELECT COUNT(*) FROM day_assignments WHERE day=?", (day,)).fetchone()[0]
            meta_row = c.execute("SELECT COALESCE(revision, 0) as rev FROM day_save_meta WHERE day=?", (day,)).fetchone()
            new_rev = (int(meta_row["rev"]) if meta_row else 0) + 1
            c.execute(
                "INSERT INTO day_save_meta(day, saved_at, count, revision) VALUES(?,?,?,?) "
                "ON CONFLICT(day) DO UPDATE SET saved_at=excluded.saved_at, count=excluded.count, revision=?",
                (day, now, cnt, new_rev, new_rev),
            )
        c.execute("COMMIT")
        if deleted:
            log_audit("DELETE_ITEM", scope="item", day=day, affected_count=1, status="SUCCESS", details=f"id={assignment_id}")
        return deleted
    except Exception:
        try:
            c.execute("ROLLBACK")
        except sqlite3.Error:
            pass
        raise
    finally:
        c.close()


def save_catalog_state(key: str, payload):
    now = datetime.now().isoformat(timespec="seconds")
    c = connect()
    c.execute(
        "INSERT INTO catalog_state(key, payload, updated_at) VALUES(?,?,?) "
        "ON CONFLICT(key) DO UPDATE SET payload=excluded.payload, updated_at=excluded.updated_at",
        (key, json.dumps(payload), now),
    )
    c.commit()
    c.close()
    return payload


def get_catalog_state(key: str):
    c = connect()
    row = c.execute("SELECT payload FROM catalog_state WHERE key=?", (key,)).fetchone()
    c.close()
    if not row:
        return None
    return json.loads(row[0])
