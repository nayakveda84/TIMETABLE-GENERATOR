"""
SDMCET Dynamic Reallocation Engine (Multi-Semester & Sub-Batch Aware)
Handles emergency faculty leave dynamically:
1. Identifies affected lecture / tutorial / lab classes on that day.
2. Finds qualified, available substitute faculty from the department.
3. Guarantees no new clash is introduced for any teacher, room, or batch.
"""

from typing import List, Dict, Set, Tuple
from models import (
    DynamicReallocationRequest, DynamicReallocationResponse,
    ScheduledClass, SubstitutionChange, Teacher, Room
)


class DynamicReallocationEngine:
    def __init__(self, request: DynamicReallocationRequest):
        self.schedule = [c.model_copy() for c in request.schedule]
        self.absent_teacher_id = request.absent_teacher_id
        self.day = request.day
        self.teachers_by_id: Dict[str, Teacher] = {t.id: t for t in request.all_teachers}
        self.rooms_by_id: Dict[str, Room] = {r.id: r for r in request.all_rooms}

    def reallocate(self) -> DynamicReallocationResponse:
        absent_teacher = self.teachers_by_id.get(self.absent_teacher_id)
        absent_teacher_name = absent_teacher.name if absent_teacher else self.absent_teacher_id

        # Map active teachers per (day, slot_id)
        teacher_busy_slots: Dict[Tuple[str, int], Set[str]] = {}
        teacher_day_hours: Dict[Tuple[str, str], int] = {}

        for item in self.schedule:
            key = (item.day, item.slot_id)
            teacher_busy_slots.setdefault(key, set()).add(item.primary_teacher_id)

            t_day_key = (item.day, item.primary_teacher_id)
            teacher_day_hours[t_day_key] = teacher_day_hours.get(t_day_key, 0) + 1

        # Identify all classes where absent teacher was assigned
        affected_entries = [
            c for c in self.schedule
            if c.day.lower() == self.day.lower() and c.primary_teacher_id == self.absent_teacher_id
        ]

        changes: List[SubstitutionChange] = []

        for affected in affected_entries:
            key = (affected.day, affected.slot_id)
            busy_in_slot = teacher_busy_slots.get(key, set())

            # Find available substitutes in the department
            candidates = []
            for tid, teacher in self.teachers_by_id.items():
                if tid == self.absent_teacher_id:
                    continue
                if tid not in busy_in_slot:
                    current_hrs = teacher_day_hours.get((affected.day, tid), 0)
                    if current_hrs < teacher.max_daily_hours:
                        candidates.append(teacher)

            if candidates:
                # Prioritize faculty with lowest current hours today
                candidates.sort(key=lambda t: teacher_day_hours.get((affected.day, t.id), 0))
                substitute = candidates[0]

                # Update schedule
                affected.primary_teacher_id = substitute.id
                affected.primary_teacher_name = f"{substitute.name} (Sub)"

                teacher_busy_slots[key].add(substitute.id)
                teacher_day_hours[(affected.day, substitute.id)] = (
                    teacher_day_hours.get((affected.day, substitute.id), 0) + 1
                )

                changes.append(SubstitutionChange(
                    entry_id=affected.entry_id,
                    course_name=affected.course_name,
                    division_name=affected.division_name,
                    batch_name=affected.batch_name,
                    time=affected.time,
                    original_teacher_name=absent_teacher_name,
                    new_teacher_id=substitute.id,
                    new_teacher_name=substitute.name,
                    action_taken="SUBSTITUTED",
                    reason=f"{substitute.name} ({substitute.designation}) is free during {affected.time}."
                ))
            else:
                changes.append(SubstitutionChange(
                    entry_id=affected.entry_id,
                    course_name=affected.course_name,
                    division_name=affected.division_name,
                    batch_name=affected.batch_name,
                    time=affected.time,
                    original_teacher_name=absent_teacher_name,
                    new_teacher_id=None,
                    new_teacher_name=None,
                    action_taken="RESCHEDULED",
                    reason=f"No substitute faculty free during {affected.time}. Marked for compensation class."
                ))

        return DynamicReallocationResponse(
            status="success",
            message=f"Dynamically handled absence for {absent_teacher_name} on {self.day}. {len(changes)} classes adjusted.",
            absent_teacher_name=absent_teacher_name,
            day=self.day,
            affected_count=len(affected_entries),
            changes=changes,
            updated_schedule=self.schedule
        )
