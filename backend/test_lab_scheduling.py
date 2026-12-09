"""Regression tests for batch-wise, two-hour SDMCET laboratory scheduling."""
from collections import defaultdict

from sdmcet_data import get_sdmcet_cse_data
from solver import SDMCETTimetableCSPSolver
import advanced_features as adv


def test_every_configured_lab_gets_two_hours_and_three_distinct_faculty():
    request = get_sdmcet_cse_data()
    response = SDMCETTimetableCSPSolver(request).solve()
    payload = response.model_dump()
    assert adv.validate_schedule(payload, availability=[])['valid']

    labs = defaultdict(list)
    for row in payload['schedule']:
        if row.get('is_lab'):
            key = (row['course_id'], row['division_id'], row['batch_name'], row['day'])
            labs[key].append(row)

    assert labs, 'At least one laboratory session should be generated'
    for key, rows in labs.items():
        assert len(rows) == 2, (key, len(rows))
        slots = sorted(row['slot_id'] for row in rows)
        assert slots[1] == slots[0] + 1, (key, slots)
        for row in rows:
            faculty = [row['primary_teacher_id'], *row['secondary_teacher_ids']]
            assert len(faculty) == 3
            assert len(set(faculty)) == 3

    # Every batch gets each batch-rotation lab; full-division labs stay full class
    # when the official timetable does not publish a batch suffix (Semester I Math).
    for division in request.divisions:
        for course in [c for c in request.courses if c.division_id == division.id and c.type == 'lab']:
            if course.batch_mode == 'batch_rotation':
                for batch in division.batches:
                    count = sum(1 for row in payload['schedule']
                                if row['course_id'] == course.id and row['batch_name'] == batch and row['is_lab'])
                    assert count == 2, (division.id, batch, course.code, count)
            else:
                count = sum(1 for row in payload['schedule']
                            if row['course_id'] == course.id and row['batch_name'] == 'Full Class' and row['is_lab'])
                assert count == 2, (division.id, course.code, count)


def test_workload_counts_two_lab_hours_for_all_three_faculty():
    schedule = [
        {'course_id': 'LAB1', 'day': 'Monday', 'slot_id': 1, 'type': 'lab', 'is_lab': True,
         'credits': 1, 'primary_teacher_id': 'T1', 'secondary_teacher_ids': ['T2', 'T3']},
        {'course_id': 'LAB1', 'day': 'Monday', 'slot_id': 2, 'type': 'lab', 'is_lab': True,
         'credits': 1, 'primary_teacher_id': 'T1', 'secondary_teacher_ids': ['T2', 'T3']},
    ]
    teachers = [{'id': f'T{i}', 'name': f'Faculty {i}'} for i in (1, 2, 3)]
    report = adv.workload_report(schedule, teachers)
    assert {x['teacher_id']: x['hours'] for x in report} == {'T1': 2, 'T2': 2, 'T3': 2}
    assert {x['teacher_id']: x['assigned_course_credits'] for x in report} == {'T1': 1, 'T2': 1, 'T3': 1}


def test_lab_validator_rejects_nonconsecutive_two_hour_periods():
    base = {'course_id': 'LAB1', 'division_id': 'DIV_A', 'batch_name': 'A1', 'day': 'Monday',
            'type': 'lab', 'is_lab': True, 'primary_teacher_id': 'T1',
            'secondary_teacher_ids': ['T2', 'T3'], 'room_id': 'LAB_A'}
    valid = {'schedule': [{**base, 'slot_id': 1}, {**base, 'slot_id': 2}]}
    invalid = {'schedule': [{**base, 'slot_id': 1}, {**base, 'slot_id': 3}]}
    assert adv.validate_schedule(valid, availability=[])['valid']
    assert not adv.validate_schedule(invalid, availability=[])['valid']


def test_all_configured_laboratory_courses_are_two_hour_sessions():
    request = get_sdmcet_cse_data()
    labs = [course for course in request.courses if course.type == "lab"]
    assert labs
    for course in labs:
        assert course.consecutive_slots == 2, (course.id, course.consecutive_slots)
        assert course.practical_hours >= 2, (course.id, course.practical_hours)
        assert course.credits == 1, (course.id, course.credits)


def test_generated_labs_use_only_the_two_requested_two_hour_blocks():
    request = get_sdmcet_cse_data()
    response = SDMCETTimetableCSPSolver(request).solve()
    starts = {row['slot_id'] for row in response.model_dump()['schedule']
              if row.get('is_lab') and row.get('consecutive_index') == 1}
    assert starts <= {1, 4, 8}, starts


def test_dashboard_day_and_period_preferences_are_used_by_generator():
    request = get_sdmcet_cse_data()
    course = next(c for c in request.courses if c.type == 'theory' and c.lecture_hours > 0)
    course.preferred_day = 'Monday'
    course.preferred_start_slot = 6
    response = SDMCETTimetableCSPSolver(request).solve()
    assigned = [row for row in response.schedule if row.course_id == course.id]
    assert assigned, course.id
    assert assigned[0].day == 'Monday'
    assert assigned[0].slot_id == 6


def test_weekday_afternoon_lab_slot_is_exactly_230_to_430_and_saturday_excludes_it():
    from fastapi import HTTPException
    import main as api
    request = get_sdmcet_cse_data()
    pair, slot_map = api._lab_slot_pair(request, "Monday", 8)
    assert pair == (8, 9)
    assert slot_map[8].start_time == "02:30 PM"
    assert slot_map[9].end_time == "04:30 PM"
    try:
        api._lab_slot_pair(request, "Saturday", 8)
    except HTTPException as exc:
        assert exc.status_code == 422
    else:
        raise AssertionError("Saturday afternoon lab slot must not be offered")
