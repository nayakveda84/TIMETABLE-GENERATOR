"""
SDMCET CSE Timetable Generator - Extended Pydantic Data Models
Supports all semesters (I, III, V, VII), Div A & B, 3-batch lab rotation,
elective synchronization, L-T-P curriculum structure, and specialized views.
"""

from typing import List, Optional, Dict, Any

try:
    from pydantic import BaseModel, Field
    HAS_PYDANTIC = True
except ImportError:
    HAS_PYDANTIC = False
    
    class BaseModel:
        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)
                
        def model_copy(self):
            import copy
            return copy.deepcopy(self)
            
        def dict(self):
            return self.__dict__
            
        def __repr__(self):
            attrs = ", ".join(f"{k}={v!r}" for k, v in self.__dict__.items())
            return f"{self.__class__.__name__}({attrs})"

    def Field(*args, **kwargs):
        return None


class SlotConfig(BaseModel):
    id: int
    start_time: str
    end_time: str
    is_break: bool = False
    label: Optional[str] = None
    is_saturday_valid: bool = True  # Saturday ends before lunch (1:30 PM)


class TimetableConfig(BaseModel):
    days: List[str] = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    slots: List[SlotConfig]


class Room(BaseModel):
    id: str
    name: str
    type: str = "theory"  # "theory", "lab", "drawing_hall", "seminar_hall"
    capacity: int = 70
    building: Optional[str] = "CSE Block"
    department: Optional[str] = "CSE"
    facilities: List[str] = []
    active: bool = True


class Teacher(BaseModel):
    id: str
    name: str
    designation: Optional[str] = "Assistant Professor"
    department: str = "Computer Science & Engineering"
    max_daily_hours: int = 4
    max_weekly_hours: int = 18
    concession_hours: int = 0  # Reduced workload for HOD/Deans
    email: Optional[str] = None
    eligible_subjects: List[str] = []  # Optional explicit course codes/IDs the faculty can handle


class Division(BaseModel):
    id: str
    name: str
    semester: int  # 1, 2, 3, 5, 7
    section: str   # "A" or "B"
    default_room_id: str
    batches: List[str] = ["A1", "A2", "A3"]  # Sub-batches for practical labs
    strength: int = 65


class Course(BaseModel):
    id: str
    name: str
    code: str
    division_id: str
    primary_teacher_id: str
    secondary_teacher_ids: List[str] = []  # Labs require 2 or 3 faculty simultaneously
    type: str = "theory"  # "theory", "lab", "tutorial", "audit", "project"
    subject_category: Optional[str] = None  # "regular_theory", "lab", "open_elective", "department_elective"
    elective_type: Optional[str] = None  # "open", "department", "professional", or None for regular
    elective_group_id: Optional[str] = None
    elective_group: Optional[str] = None  # If set, synchronized or grouped for elective scheduling

    # L-T-P credit structure
    lecture_hours: int = 3
    tutorial_hours: int = 0
    practical_hours: int = 0
    credits: int = 3

    # Curriculum / scheme provenance & official syllabus ordering
    academic_year: str = "2026-27"
    scheme: str = "2026-27"
    semester: Optional[int] = None
    syllabus_order: int = 0
    eligible_teacher_ids: List[str] = []  # Optional explicit eligible faculty list

    consecutive_slots: int = 1  # Labs are always 2 continuous hours
    batch_mode: str = "full"  # "full" class or "batch_rotation" (A1, A2, A3)
    target_batches: List[str] = []  # Used when assigned to specific sub-batches
    preferred_day: Optional[str] = None  # Official SDMCET default timetable preference
    preferred_start_slot: Optional[int] = None
    preferred_room_id: Optional[str] = None


class TimetableRequest(BaseModel):
    institution: Optional[str] = "SDM College of Engineering & Technology, Dharwad"
    department: Optional[str] = "Department of Computer Science & Engineering"
    config: TimetableConfig
    rooms: List[Room]
    teachers: List[Teacher]
    divisions: List[Division]
    courses: List[Course]
    day_assignments: Optional[List[Dict[str, Any]]] = None
    elective_groups: Optional[List[Dict[str, Any]]] = None
    lab_assignments: Optional[List[Dict[str, Any]]] = None
    scope_semester: Optional[int] = None
    scope_division_id: Optional[str] = None


class ScheduledClass(BaseModel):
    entry_id: str
    day: str
    slot_id: int
    time: str
    division_id: str
    division_name: str
    batch_name: str = "Full Class"  # "Full Class" or "A1" / "A2" / "A3" or elective group label
    course_id: str
    course_code: str
    course_name: str
    primary_teacher_id: str
    primary_teacher_name: str
    secondary_teacher_ids: List[str] = []
    secondary_teacher_names: List[str] = []
    room_id: str
    room_name: str
    type: str = "theory"  # "theory", "lab", "tutorial", "project", "open_elective", "department_elective"
    is_lab: bool = False
    credits: int = 3
    consecutive_index: int = 1  # 1 of 2, 2 of 2
    subject_category: str = "regular_theory"
    elective_type: Optional[str] = None
    elective_group_id: Optional[str] = None
    elective_group_name: Optional[str] = None
    student_group: Optional[str] = None
    student_allocations: List[str] = []
    shared_divisions: List[str] = []
    combined_student_count: Optional[int] = None
    combined_group_id: Optional[str] = None


class TimetableStats(BaseModel):
    total_classes_scheduled: int
    total_hours_scheduled: int
    hard_constraint_violations: int = 0
    teacher_clashes: int = 0
    room_clashes: int = 0
    division_clashes: int = 0
    batch_clashes: int = 0
    solve_time_seconds: float
    solver_status: str = "OPTIMAL"


class TimetableResponse(BaseModel):
    status: str
    message: str
    institution: str = "SDM College of Engineering & Technology, Dharwad"
    department: str = "Department of Computer Science & Engineering"
    stats: TimetableStats
    schedule: List[ScheduledClass]
    unscheduled_subjects: List[Dict[str, Any]] = []
    
    # Views
    division_view: Optional[Dict[str, List[ScheduledClass]]] = None
    faculty_view: Optional[Dict[str, List[ScheduledClass]]] = None
    room_view: Optional[Dict[str, List[ScheduledClass]]] = None
    lab_allocation_chart: Optional[List[Dict[str, Any]]] = None


class DynamicReallocationRequest(BaseModel):
    schedule: List[ScheduledClass]
    absent_teacher_id: str
    day: str
    all_teachers: List[Teacher]
    all_rooms: List[Room]
    preferred_action: str = "auto_substitute"


class SubstitutionChange(BaseModel):
    entry_id: str
    course_name: str
    division_name: str
    batch_name: str
    time: str
    original_teacher_name: str
    new_teacher_id: Optional[str] = None
    new_teacher_name: Optional[str] = None
    action_taken: str  # "SUBSTITUTED" or "RESCHEDULED"
    reason: str


class DynamicReallocationResponse(BaseModel):
    status: str
    message: str
    absent_teacher_name: str
    day: str
    affected_count: int
    changes: List[SubstitutionChange]
    updated_schedule: List[ScheduledClass]
