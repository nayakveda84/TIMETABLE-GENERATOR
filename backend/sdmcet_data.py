"""
SDMCET CSE Department Official Academic Dataset (ODD AY 2026-27)
Institution: Shri Dharmasthala Manjunatheshwara College of Engineering & Technology (SDMCET), Dharwad
Autonomous Institute Affiliated to VTU, Belagavi | Accredited by NBA under Tier-1 (Valid through 2025-26 / 2026-27)
Department of Computer Science & Engineering
Directly synchronized with the official departmental timetables and syllabus approved by BoS & Academic Council.
"""

from models import (
    TimetableRequest, TimetableConfig, SlotConfig,
    Room, Teacher, Division, Course
)


OFFICIAL_2026_27_FIRST_YEAR_SCHEME = {
    "academic_year": "2026-27",
    "scheme": "2026-27",
    "source_url": "https://sdmcet.ac.in/downloads/2026/cse/CSE%20Syllabus%20-%20AY%202026%20-%2027%20-%20I%20and%20II%20Semesters.pdf",
    "semesters": {
        1: [
            {"syllabus_order": 1, "code": "26UMATCS11", "name": "Mathematics - I for CS Stream", "credits": 4, "lecture_hours": 3, "tutorial_hours": 0, "practical_hours": 2, "ltp": "3-0-2", "department": "Mathematics", "type": "theory"},
            {"syllabus_order": 2, "code": "26UCHECS12", "name": "Chemistry for CS Stream", "credits": 4, "lecture_hours": 3, "tutorial_hours": 0, "practical_hours": 2, "ltp": "3-0-2", "department": "Chemistry", "type": "theory"},
            {"syllabus_order": 3, "code": "26UPCP13",   "name": "Principles of C Programming", "credits": 3, "lecture_hours": 2, "tutorial_hours": 0, "practical_hours": 2, "ltp": "2-0-2", "department": "CSE", "type": "theory"},
            {"syllabus_order": 4, "code": "26UESC141",  "name": "Introduction to Electrical Engineering", "credits": 3, "lecture_hours": 3, "tutorial_hours": 0, "practical_hours": 0, "ltp": "3-0-0", "department": "EEE", "type": "theory"},
            {"syllabus_order": 5, "code": "26UETC151",  "name": "Introduction to AI and its application", "credits": 3, "lecture_hours": 3, "tutorial_hours": 0, "practical_hours": 0, "ltp": "3-0-0", "department": "CSE", "type": "theory"},
            {"syllabus_order": 6, "code": "26UPWS16",   "name": "Professional Writing Skills in English", "credits": 1, "lecture_hours": 1, "tutorial_hours": 0, "practical_hours": 0, "ltp": "1-0-0", "department": "Humanities", "type": "theory"},
            {"syllabus_order": 7, "code": "26UICO17",   "name": "Indian Constitution", "credits": 1, "lecture_hours": 1, "tutorial_hours": 0, "practical_hours": 0, "ltp": "1-0-0", "department": "Humanities", "type": "theory"},
            {"syllabus_order": 8, "code": "26UBEC18",   "name": "Biology for Engineers", "credits": 1, "lecture_hours": 1, "tutorial_hours": 0, "practical_hours": 0, "ltp": "1-0-0", "department": "CSE", "type": "theory"},
        ],
        2: [
            {"syllabus_order": 1, "code": "26UMATCS21", "name": "Mathematics-II for CS Stream", "credits": 4, "lecture_hours": 3, "tutorial_hours": 0, "practical_hours": 2, "ltp": "3-0-2", "department": "Mathematics", "type": "theory"},
            {"syllabus_order": 2, "code": "26UPHYCS22", "name": "Physics for CS Stream", "credits": 4, "lecture_hours": 3, "tutorial_hours": 0, "practical_hours": 2, "ltp": "3-0-2", "department": "Physics", "type": "theory"},
            {"syllabus_order": 3, "code": "26UCED23",   "name": "Computer Aided Engineering Drawing", "credits": 3, "lecture_hours": 2, "tutorial_hours": 0, "practical_hours": 2, "ltp": "2-0-2", "department": "Mechanical", "type": "theory"},
            {"syllabus_order": 4, "code": "26UESC243",  "name": "Introduction to Electronics and Communication Engineering", "credits": 3, "lecture_hours": 3, "tutorial_hours": 0, "practical_hours": 0, "ltp": "3-0-0", "department": "ECE", "type": "theory"},
            {"syllabus_order": 5, "code": "26UPLC254",  "name": "Advanced C Programming", "credits": 3, "lecture_hours": 2, "tutorial_hours": 0, "practical_hours": 2, "ltp": "2-0-2", "department": "CSE", "type": "theory"},
            {"syllabus_order": 6, "code": "26UENG26",   "name": "Communicative English", "credits": 1, "lecture_hours": 1, "tutorial_hours": 0, "practical_hours": 0, "ltp": "1-0-0", "department": "Humanities", "type": "theory"},
            {"syllabus_order": 7, "code": "26UKSK27/26UKBK27", "name": "Samskrutika Kannada/ Balake Kannada", "credits": 1, "lecture_hours": 1, "tutorial_hours": 0, "practical_hours": 0, "ltp": "1-0-0", "department": "Humanities", "type": "theory"},
            {"syllabus_order": 8, "code": "26UIDT28",   "name": "Innovation and Design Thinking", "credits": 1, "lecture_hours": 1, "tutorial_hours": 0, "practical_hours": 0, "ltp": "1-0-0", "department": "CSE", "type": "theory"},
        ],
    },
}


def get_official_first_year_scheme():
    return OFFICIAL_2026_27_FIRST_YEAR_SCHEME


def get_sdmcet_cse_data(include_sem2: bool = False) -> TimetableRequest:
    # -------------------------------------------------------------------------
    # 1. SDMCET Standard Bell Timings (Mon to Sat)
    # Official CSE timetable 2026-27: w.e.f. 03-08-2026 (Semester I)
    # Saturday half-day strictly ends by 12:30 PM (12:30 PM - 01:30 PM prohibited)
    # -------------------------------------------------------------------------
    slots = [
        SlotConfig(id=1, start_time="08:00 AM", end_time="09:00 AM", is_break=False, label="Period 1 (Early Morning)", is_saturday_valid=True),
        SlotConfig(id=2, start_time="09:00 AM", end_time="10:00 AM", is_break=False, label="Period 2 (Morning)", is_saturday_valid=True),
        SlotConfig(id=3, start_time="10:00 AM", end_time="10:30 AM", is_break=True,  label="TEA BREAK", is_saturday_valid=True),
        SlotConfig(id=4, start_time="10:30 AM", end_time="11:30 AM", is_break=False, label="Period 3 (Mid-Morning)", is_saturday_valid=True),
        SlotConfig(id=5, start_time="11:30 AM", end_time="12:30 PM", is_break=False, label="Period 4 (Noon)", is_saturday_valid=True),
        SlotConfig(id=6, start_time="12:30 PM", end_time="01:30 PM", is_break=False, label="Period 5 (Pre-Lunch)", is_saturday_valid=False),
        SlotConfig(id=7, start_time="01:30 PM", end_time="02:30 PM", is_break=True,  label="LUNCH BREAK", is_saturday_valid=False),
        SlotConfig(id=8, start_time="02:30 PM", end_time="03:30 PM", is_break=False, label="Period 6 (Afternoon)", is_saturday_valid=False),
        SlotConfig(id=9, start_time="03:30 PM", end_time="04:30 PM", is_break=False, label="Period 7 (Afternoon)", is_saturday_valid=False),
        SlotConfig(id=10, start_time="04:30 PM", end_time="05:00 PM", is_break=False, label="Period 8 (Late Afternoon)", is_saturday_valid=False)
    ]

    config = TimetableConfig(
        days=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
        slots=slots
    )

    # -------------------------------------------------------------------------
    # 2. SDMCET CSE Lecture Theatres & Specialized Laboratories
    # As identified in official departmental room allocation records
    # -------------------------------------------------------------------------
    rooms = [
        # Designated Classrooms
        Room(id="HALL_1", name="Hall No. 1", type="theory", capacity=75, building="Main Block"),
        Room(id="HALL_18", name="Hall No. 18", type="theory", capacity=75, building="CSE 1st Floor"),
        Room(id="HALL_19", name="Hall No. 19", type="theory", capacity=75, building="CSE 1st Floor"),
        Room(id="HALL_20", name="Hall No. 20", type="theory", capacity=75, building="CSE 2nd Floor"),
        Room(id="HALL_21", name="Hall No. 21", type="theory", capacity=75, building="CSE 2nd Floor"),
        Room(id="HALL_22", name="Hall No. 22", type="theory", capacity=75, building="CSE 3rd Floor"),
        Room(id="HALL_SEMINAR", name="CSE Seminar Hall", type="theory", capacity=120, building="CSE Block"),
        Room(id="ROOM_1", name="Room No. 1", type="theory", capacity=60, building="Main Block"),
        Room(id="ROOM_2", name="Room No. 2", type="theory", capacity=60, building="Main Block"),
        Room(id="ROOM_4", name="Room No. 4", type="theory", capacity=60, building="Main Block"),
        Room(id="ROOM_5", name="Room No. 5", type="theory", capacity=60, building="Main Block"),
        Room(id="ROOM_6", name="Room No. 6", type="theory", capacity=60, building="Main Block"),

        # Specialized Practical Laboratories (Continuous 2-Hour Labs)
        Room(id="LAB_POP", name="Programming in C (POP) Lab", type="lab", capacity=40, building="Computer Center", department="CSE"),
        Room(id="LAB_DS", name="Data Structures & Algorithms Lab", type="lab", capacity=40, building="CSE 2nd Floor", department="CSE"),
        Room(id="LAB_DIGITAL", name="Digital Systems & Microprocessor Lab", type="lab", capacity=40, building="CSE 2nd Floor", department="CSE"),
        Room(id="LAB_UNIX", name="Unix Shell Programming Lab", type="lab", capacity=40, building="CSE 3rd Floor", department="CSE"),
        Room(id="LAB_DBMS", name="Database Management Systems Lab", type="lab", capacity=40, building="CSE 2nd Floor", department="CSE"),
        Room(id="LAB_PYTHON", name="Python Programming & AI Lab", type="lab", capacity=40, building="CSE 3rd Floor", department="CSE"),
        Room(id="LAB_IOT", name="IoT & Embedded Systems Lab", type="lab", capacity=40, building="CSE 3rd Floor", department="CSE"),
        Room(id="LAB_CRYPTO", name="Network Security & Cryptography Lab", type="lab", capacity=40, building="CSE 3rd Floor", department="CSE"),
        Room(id="LAB_PROJECT", name="Major Project-I Center", type="lab", capacity=80, building="CSE 3rd Floor", department="CSE"),
        Room(id="LAB_CHEM", name="Chemistry Laboratory", type="lab", capacity=40, building="Science Block", department="Chemistry"),
        Room(id="LAB_MATH", name="Mathematics-I Laboratory", type="lab", capacity=70, building="Mathematics / Computer Laboratory", department="Mathematics")
    ]

    # -------------------------------------------------------------------------
    # 3. Authentic Faculty Roster from SDMCET Timetables (2025-26 / 2026-27)
    # Verified against Department of CSE official website & signed timetables
    # -------------------------------------------------------------------------
    teachers = [
        # CSE Leadership & Core Faculty
        Teacher(id="T_UPK", name="Dr. U P Kulkarni", designation="Professor & HOD", department="CSE", max_daily_hours=3, max_weekly_hours=12, concession_hours=6, email="upkulkarni@sdmcet.ac.in"),
        Teacher(id="T_SMJ", name="Dr. S M Joshi", designation="Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="smjoshi@sdmcet.ac.in"),
        Teacher(id="T_RP", name="Dr. Ravinder Prakash", designation="Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="rprakash@sdmcet.ac.in"),
        Teacher(id="T_SHN", name="Dr. Sharada H N", designation="Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="hnsharada@sdmcet.ac.in"),
        Teacher(id="T_SSV", name="Dr. Sandhya S V", designation="Associate Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="sandhyasv@sdmcet.ac.in"),
        Teacher(id="T_AV", name="Dr. Anand Vaidya", designation="Associate Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="anandvaidya@sdmcet.ac.in"),
        Teacher(id="T_RGY", name="Dr. R G Yadawad", designation="Associate Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="rgyadawad@sdmcet.ac.in"),
        Teacher(id="T_SGY", name="Dr. S G Yadawad", designation="Associate Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="sgyadawad@sdmcet.ac.in"),
        Teacher(id="T_NGK", name="Dr. Nita G Kulkarni", designation="Associate Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="nitagk@sdmcet.ac.in"),
        Teacher(id="T_VGK", name="Dr. Vidyagouri Kulkarni", designation="Associate Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="vgkulkarni@sdmcet.ac.in"),
        Teacher(id="T_SDP", name="Dr. Smitesh D Patravali", designation="Associate Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="smiteshdp@sdmcet.ac.in"),
        Teacher(id="T_RGS", name="Dr. Raghavendra G S", designation="Associate Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="raghavendrags@sdmcet.ac.in"),
        Teacher(id="T_RS", name="Dr. Rani Shetty", designation="Associate Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="ranishetty@sdmcet.ac.in"),
        Teacher(id="T_SBK", name="Dr. S B Kulkarni", designation="Assistant Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="sbkulkarni@sdmcet.ac.in"),
        Teacher(id="T_IU", name="Prof. Indira Umarji", designation="Assistant Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="indiraumarji@sdmcet.ac.in"),
        Teacher(id="T_RPAT", name="Prof. Rashmi Patil", designation="Assistant Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="rashmipatil@sdmcet.ac.in"),
        Teacher(id="T_BV", name="Prof. Basavaraj Vaddatti", designation="Assistant Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="bvaddatti@sdmcet.ac.in"),
        Teacher(id="T_JVV", name="Prof. J V Vadavi", designation="Assistant Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="jvvadavi@sdmcet.ac.in"),
        Teacher(id="T_CC", name="Prof. Chaitali Chate", designation="Assistant Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="chaitalichate@sdmcet.ac.in"),
        Teacher(id="T_GN", name="Prof. Govind Neglur", designation="Assistant Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="govindneglur@sdmcet.ac.in"),
        Teacher(id="T_RA", name="Prof. Radhika Amashi", designation="Assistant Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="radhikaamashi@sdmcet.ac.in"),
        Teacher(id="T_PMK", name="Prof. Pratapkumar M K", designation="Assistant Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="pratapkumarmk@sdmcet.ac.in"),
        Teacher(id="T_ASP", name="Prof. Anand S P", designation="Assistant Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16, email="anandsp@sdmcet.ac.in"),

        # First-year instructors transcribed from official CSE I-Sem timetable 2026-27
        Teacher(id="T_MATH_A", name="Dr. Shrikant Kanguri", designation="Mathematics Faculty", department="Mathematics", max_daily_hours=4, max_weekly_hours=16),
        Teacher(id="T_MATH_B", name="Dr. Prakash Badiger", designation="Mathematics Faculty", department="Mathematics", max_daily_hours=4, max_weekly_hours=16),
        Teacher(id="T_CHEM_A", name="Prof. Priyanka Betageri", designation="Chemistry Faculty", department="Chemistry", max_daily_hours=4, max_weekly_hours=16),
        Teacher(id="T_CHEM_B", name="Dr. Asma Tatagar", designation="Chemistry Faculty", department="Chemistry", max_daily_hours=4, max_weekly_hours=16),
        Teacher(id="T_C_A", name="Prof. Basavaraj Vaddatti", designation="Assistant Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16),
        Teacher(id="T_C_B", name="Dr. Rani Shetty", designation="Assistant Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16),
        Teacher(id="T_EEE_A", name="Department of Electrical", designation="Electrical Faculty", department="EEE", max_daily_hours=4, max_weekly_hours=16),
        Teacher(id="T_EEE_B", name="Prof. Kavya", designation="Electrical Faculty", department="EEE", max_daily_hours=4, max_weekly_hours=16),
        Teacher(id="T_AI_A", name="Dr. Raghavendra G S", designation="Associate Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16),
        Teacher(id="T_AI_B", name="Prof. Govind Negalur", designation="Assistant Professor", department="CSE", max_daily_hours=4, max_weekly_hours=16),
        Teacher(id="T_BIO", name="Prof. Tanveer Ahmed", designation="Humanities Faculty", department="Humanities", max_daily_hours=4, max_weekly_hours=16),
        # Allied Basic Sciences & Humanities Faculty from SDMCET Timetables
        Teacher(id="T_DPB", name="Dr. D P Basti", designation="Mathematics Faculty", department="Mathematics", max_daily_hours=4),
        Teacher(id="T_JJK", name="Dr. Jenifer J. Karnel", designation="Mathematics Faculty", department="Mathematics", max_daily_hours=4),
        Teacher(id="T_SS", name="Dr. Shailaja Shirkol", designation="Mathematics Faculty", department="Mathematics", max_daily_hours=4),
        Teacher(id="T_VJ", name="Dr. Varsha Joshi", designation="Mathematics Faculty", department="Mathematics", max_daily_hours=4),
        Teacher(id="T_PRI", name="Prof. Priyanka", designation="Chemistry Faculty", department="Chemistry", max_daily_hours=4),
        Teacher(id="T_SHASH", name="Dr. Shashidhar", designation="Chemistry Faculty", department="Chemistry", max_daily_hours=4),
        Teacher(id="T_KAV", name="Prof. Kavya K", designation="Electrical Faculty", department="EEE", max_daily_hours=4),
        Teacher(id="T_NANC", name="Prof. Nandakumara C.", designation="Electrical Faculty", department="EEE", max_daily_hours=4),
        Teacher(id="T_SK", name="Dr. Shashikant Kurodi", designation="Humanities Faculty", department="Humanities", max_daily_hours=4),
        Teacher(id="T_MPV", name="Prof. M P Vastrad", designation="Law/Constitution Faculty", department="Humanities", max_daily_hours=4),
        Teacher(id="T_MANJ", name="Dr. Manjunath", designation="Physical Education Director", department="Sports", max_daily_hours=4)
    ]

    # -------------------------------------------------------------------------
    # 4. SDMCET CSE Student Divisions (ODD AY 2026-27)
    # -------------------------------------------------------------------------
    divisions = [
        Division(id="SEM1_DIV_A", name="SEM I - Div A", semester=1, section="A", default_room_id="HALL_1", batches=["A1", "A2"], strength=60),
        Division(id="SEM1_DIV_B", name="SEM I - Div B", semester=1, section="B", default_room_id="ROOM_4", batches=["B1", "B2"], strength=60),
        Division(id="SEM3_DIV_A", name="SEM III - Div A", semester=3, section="A", default_room_id="HALL_18", batches=["A1", "A2", "A3"], strength=65),
        Division(id="SEM3_DIV_B", name="SEM III - Div B", semester=3, section="B", default_room_id="HALL_19", batches=["B1", "B2", "B3"], strength=65),
        Division(id="SEM5_DIV_A", name="SEM V - Div A", semester=5, section="A", default_room_id="HALL_20", batches=["A1", "A2", "A3"], strength=65),
        Division(id="SEM5_DIV_B", name="SEM V - Div B", semester=5, section="B", default_room_id="HALL_21", batches=["B1", "B2", "B3"], strength=65),
        Division(id="SEM7_DIV_A", name="SEM VII - Div A", semester=7, section="A", default_room_id="HALL_22", batches=["A1", "A2", "A3"], strength=65),
        Division(id="SEM7_DIV_B", name="SEM VII - Div B", semester=7, section="B", default_room_id="HALL_SEMINAR", batches=["B1", "B2", "B3"], strength=65)
    ]

    # -------------------------------------------------------------------------
    # 5. SDMCET Courses with Exact L-T-P & Course Instructors
    # -------------------------------------------------------------------------
    courses = [
        # =====================================================================
        # SEMESTER I - DIV A (official CSE I-Sem timetable 2026-27, w.e.f. 03-08-2026)
        Course(id="S1A_MAT", name="Mathematics - I for CS Stream", code="26UMATCS11", division_id="SEM1_DIV_A", primary_teacher_id="T_MATH_A", type="theory", lecture_hours=3, practical_hours=2, credits=4),
        Course(id="S1A_CHEM", name="Chemistry for CS Stream", code="26UCHECS12", division_id="SEM1_DIV_A", primary_teacher_id="T_CHEM_A", type="theory", lecture_hours=3, practical_hours=2, credits=4),
        Course(id="S1A_POP", name="Principles of C Programming", code="26UPCP13", division_id="SEM1_DIV_A", primary_teacher_id="T_C_A", type="theory", lecture_hours=2, practical_hours=2, credits=3),
        Course(id="S1A_EEE", name="Introduction to Electrical Engineering", code="26UESC141", division_id="SEM1_DIV_A", primary_teacher_id="T_EEE_A", type="theory", lecture_hours=3, credits=3),
        Course(id="S1A_AI", name="Introduction to AI and its application", code="26UETC151", division_id="SEM1_DIV_A", primary_teacher_id="T_AI_A", type="theory", lecture_hours=3, credits=3),
        Course(id="S1A_PWS", name="Professional Writing Skills in English", code="26UPWS16", division_id="SEM1_DIV_A", primary_teacher_id="T_SK", type="theory", lecture_hours=1, credits=1),
        Course(id="S1A_ICO", name="Indian Constitution", code="26UICO17", division_id="SEM1_DIV_A", primary_teacher_id="T_MPV", type="theory", lecture_hours=1, credits=1),
        Course(id="S1A_BIO", name="Biology for Engineers", code="26UBEC18", division_id="SEM1_DIV_A", primary_teacher_id="T_BIO", type="theory", lecture_hours=1, credits=1),
        # Separate practical components for scheduling; the official integrated Mathematics-I course remains 4 credits.
        Course(id="S1A_MATLAB", name="Mathematics-I Laboratory", code="26UMATCS11", division_id="SEM1_DIV_A", primary_teacher_id="T_MATH_A", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="full", credits=1, preferred_day="Tuesday", preferred_start_slot=4),
        Course(id="S1A_POPLAB", name="Principles of C Programming Laboratory", code="26UPCP13", division_id="SEM1_DIV_A", primary_teacher_id="T_C_A", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),
        Course(id="S1A_CHEMLAB", name="Chemistry for CS Stream Laboratory", code="26UCHECS12", division_id="SEM1_DIV_A", primary_teacher_id="T_CHEM_A", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),

        # SEMESTER I - DIV B (official CSE I-Sem timetable 2026-27)
        Course(id="S1B_MAT", name="Mathematics - I for CS Stream", code="26UMATCS11", division_id="SEM1_DIV_B", primary_teacher_id="T_MATH_B", type="theory", lecture_hours=3, practical_hours=2, credits=4),
        Course(id="S1B_CHEM", name="Chemistry for CS Stream", code="26UCHECS12", division_id="SEM1_DIV_B", primary_teacher_id="T_CHEM_B", type="theory", lecture_hours=3, practical_hours=2, credits=4),
        Course(id="S1B_POP", name="Principles of C Programming", code="26UPCP13", division_id="SEM1_DIV_B", primary_teacher_id="T_C_B", type="theory", lecture_hours=2, practical_hours=2, credits=3),
        Course(id="S1B_EEE", name="Introduction to Electrical Engineering", code="26UESC141", division_id="SEM1_DIV_B", primary_teacher_id="T_EEE_B", type="theory", lecture_hours=3, credits=3),
        Course(id="S1B_AI", name="Introduction to AI and its application", code="26UETC151", division_id="SEM1_DIV_B", primary_teacher_id="T_AI_B", type="theory", lecture_hours=3, credits=3),
        Course(id="S1B_PWS", name="Professional Writing Skills in English", code="26UPWS16", division_id="SEM1_DIV_B", primary_teacher_id="T_SK", type="theory", lecture_hours=1, credits=1),
        Course(id="S1B_ICO", name="Indian Constitution", code="26UICO17", division_id="SEM1_DIV_B", primary_teacher_id="T_MPV", type="theory", lecture_hours=1, credits=1),
        Course(id="S1B_BIO", name="Biology for Engineers", code="26UBEC18", division_id="SEM1_DIV_B", primary_teacher_id="T_BIO", type="theory", lecture_hours=1, credits=1),
        Course(id="S1B_MATLAB", name="Mathematics-I Laboratory", code="26UMATCS11", division_id="SEM1_DIV_B", primary_teacher_id="T_MATH_B", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="full", credits=1, preferred_day="Saturday", preferred_start_slot=1),
        Course(id="S1B_POPLAB", name="Principles of C Programming Laboratory", code="26UPCP13", division_id="SEM1_DIV_B", primary_teacher_id="T_C_B", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),
        Course(id="S1B_CHEMLAB", name="Chemistry for CS Stream Laboratory", code="26UCHECS12", division_id="SEM1_DIV_B", primary_teacher_id="T_CHEM_B", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),

        # =====================================================================
        # SEMESTER III - DIV A (Hall No. 18)
        # =====================================================================
        Course(id="S3A_MAT", name="Engineering Mathematics - III", code="22UMAC300", division_id="SEM3_DIV_A", primary_teacher_id="T_SS", type="theory", lecture_hours=3, credits=3),
        Course(id="S3A_DS", name="Data Structures and Applications", code="22UCSC300", division_id="SEM3_DIV_A", primary_teacher_id="T_AV", type="theory", lecture_hours=4, credits=4),
        Course(id="S3A_DSCA", name="Digital Systems & Computer Arch", code="22UCSC301", division_id="SEM3_DIV_A", primary_teacher_id="T_JVV", type="theory", lecture_hours=3, credits=3),
        Course(id="S3A_OS", name="Operating Systems", code="22UCSC302", division_id="SEM3_DIV_A", primary_teacher_id="T_BV", type="theory", lecture_hours=3, credits=3),
        Course(id="S3A_DSCS", name="Discrete Structures in CS", code="22USCSC305", division_id="SEM3_DIV_A", primary_teacher_id="T_PMK", type="theory", lecture_hours=3, credits=3),
        Course(id="S3A_UHV", name="Universal Human Values-I", code="22UHVK306", division_id="SEM3_DIV_A", primary_teacher_id="T_SK", type="theory", lecture_hours=1, credits=1),
        Course(id="S3A_MBA", name="Mathematics (Audit)", code="22UMBA301", division_id="SEM3_DIV_A", primary_teacher_id="T_SS", type="theory", lecture_hours=3, credits=0),
        # 3-Batch Lab Rotation (A1, A2, A3)
        Course(id="S3A_DSLAB", name="Data Structures Lab", code="22UCSL303", division_id="SEM3_DIV_A", primary_teacher_id="T_IU", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),
        Course(id="S3A_DSYSLAB", name="Digital Systems Lab", code="22UCSL304", division_id="SEM3_DIV_A", primary_teacher_id="T_JVV", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),
        Course(id="S3A_UNIXLAB", name="Unix Shell Programming Lab", code="22UCSE321", division_id="SEM3_DIV_A", primary_teacher_id="T_SGY", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),

        # =====================================================================
        # SEMESTER III - DIV B (Hall No. 19)
        # =====================================================================
        Course(id="S3B_MAT", name="Engineering Mathematics - III", code="22UMAC300", division_id="SEM3_DIV_B", primary_teacher_id="T_VJ", type="theory", lecture_hours=3, credits=3),
        Course(id="S3B_DS", name="Data Structures and Applications", code="22UCSC300", division_id="SEM3_DIV_B", primary_teacher_id="T_IU", type="theory", lecture_hours=4, credits=4),
        Course(id="S3B_DSCA", name="Digital Systems & Computer Arch", code="22UCSC301", division_id="SEM3_DIV_B", primary_teacher_id="T_SBK", type="theory", lecture_hours=3, credits=3),
        Course(id="S3B_OS", name="Operating Systems", code="22UCSC302", division_id="SEM3_DIV_B", primary_teacher_id="T_NGK", type="theory", lecture_hours=3, credits=3),
        Course(id="S3B_DSCS", name="Discrete Structures in CS", code="22USCSC305", division_id="SEM3_DIV_B", primary_teacher_id="T_RPAT", type="theory", lecture_hours=3, credits=3),
        Course(id="S3B_UHV", name="Universal Human Values-I", code="22UHVK306", division_id="SEM3_DIV_B", primary_teacher_id="T_SK", type="theory", lecture_hours=1, credits=1),
        Course(id="S3B_MBA", name="Mathematics (Audit)", code="22UMBA301", division_id="SEM3_DIV_B", primary_teacher_id="T_VJ", type="theory", lecture_hours=3, credits=0),
        # 3-Batch Lab Rotation (B1, B2, B3)
        Course(id="S3B_DSLAB", name="Data Structures Lab", code="22UCSL303", division_id="SEM3_DIV_B", primary_teacher_id="T_AV", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),
        Course(id="S3B_DSYSLAB", name="Digital Systems Lab", code="22UCSL304", division_id="SEM3_DIV_B", primary_teacher_id="T_SHN", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),
        Course(id="S3B_UNIXLAB", name="Unix Shell Programming Lab", code="22UCSE321", division_id="SEM3_DIV_B", primary_teacher_id="T_GN", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),

        # =====================================================================
        # SEMESTER V - DIV A (Hall No. 20)
        # =====================================================================
        Course(id="S5A_SEPM", name="Software Engg & Project Mgmt", code="22UCSC500", division_id="SEM5_DIV_A", primary_teacher_id="T_RPAT", type="theory", lecture_hours=3, credits=3),
        Course(id="S5A_DBMS", name="Database Management Systems", code="22UCSC501", division_id="SEM5_DIV_A", primary_teacher_id="T_RGY", type="theory", lecture_hours=4, credits=4),
        Course(id="S5A_CN", name="Computer Networks", code="22UCSC502", division_id="SEM5_DIV_A", primary_teacher_id="T_JVV", type="theory", lecture_hours=4, credits=4),
        # Synchronized Professional Electives (IoT / DIP)
        Course(id="S5A_IOT", name="Internet of Things", code="22UCSE521", division_id="SEM5_DIV_A", primary_teacher_id="T_NGK", type="theory", lecture_hours=3, credits=4, elective_group="SEM5_ELEC1"),
        Course(id="S5A_DIP", name="Digital Image Processing", code="22UCSE523", division_id="SEM5_DIV_A", primary_teacher_id="T_SHN", type="theory", lecture_hours=3, credits=4, elective_group="SEM5_ELEC1"),
        Course(id="S5A_RMIPR", name="Research Methodology and IPR", code="22URMK506", division_id="SEM5_DIV_A", primary_teacher_id="T_RGS", type="theory", lecture_hours=2, credits=2),
        Course(id="S5A_EVS", name="Environmental Studies", code="22UESK507", division_id="SEM5_DIV_A", primary_teacher_id="T_AV", type="theory", lecture_hours=1, credits=1),
        # 3-Batch Lab Rotation (Python Lab, DBMS Lab, Minor Project)
        Course(id="S5A_PYTHONLAB", name="Python Programming Lab", code="22UCSL503", division_id="SEM5_DIV_A", primary_teacher_id="T_IU", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),
        Course(id="S5A_DBMSLAB", name="DBMS Laboratory", code="22UCSL504", division_id="SEM5_DIV_A", primary_teacher_id="T_RPAT", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),
        Course(id="S5A_MINPROJ", name="Minor Project-I", code="22UCSL505", division_id="SEM5_DIV_A", primary_teacher_id="T_RGY", secondary_teacher_ids=["T_AV"], type="project", practical_hours=4, consecutive_slots=2, batch_mode="full", credits=2),

        # =====================================================================
        # SEMESTER V - DIV B (Hall No. 21)
        # =====================================================================
        Course(id="S5B_SEPM", name="Software Engg & Project Mgmt", code="22UCSC500", division_id="SEM5_DIV_B", primary_teacher_id="T_SDP", type="theory", lecture_hours=3, credits=3),
        Course(id="S5B_DBMS", name="Database Management Systems", code="22UCSC501", division_id="SEM5_DIV_B", primary_teacher_id="T_UPK", type="theory", lecture_hours=4, credits=4),
        Course(id="S5B_CN", name="Computer Networks", code="22UCSC502", division_id="SEM5_DIV_B", primary_teacher_id="T_CC", type="theory", lecture_hours=4, credits=4),
        # Synchronized Professional Electives (IoT / DIP)
        Course(id="S5B_IOT", name="Internet of Things", code="22UCSE521", division_id="SEM5_DIV_B", primary_teacher_id="T_NGK", type="theory", lecture_hours=3, credits=4, elective_group="SEM5_ELEC1"),
        Course(id="S5B_DIP", name="Digital Image Processing", code="22UCSE523", division_id="SEM5_DIV_B", primary_teacher_id="T_SHN", type="theory", lecture_hours=3, credits=4, elective_group="SEM5_ELEC1"),
        Course(id="S5B_RMIPR", name="Research Methodology and IPR", code="22URMK506", division_id="SEM5_DIV_B", primary_teacher_id="T_RA", type="theory", lecture_hours=2, credits=2),
        Course(id="S5B_EVS", name="Environmental Studies", code="22UESK507", division_id="SEM5_DIV_B", primary_teacher_id="T_AV", type="theory", lecture_hours=1, credits=1),
        # 3-Batch Lab Rotation (Python Lab, DBMS Lab, Minor Project)
        Course(id="S5B_PYTHONLAB", name="Python Programming Lab", code="22UCSL503", division_id="SEM5_DIV_B", primary_teacher_id="T_CC", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),
        Course(id="S5B_DBMSLAB", name="DBMS Laboratory", code="22UCSL504", division_id="SEM5_DIV_B", primary_teacher_id="T_RGY", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),
        Course(id="S5B_MINPROJ", name="Minor Project-I", code="22UCSL505", division_id="SEM5_DIV_B", primary_teacher_id="T_RGY", secondary_teacher_ids=["T_AV"], type="project", practical_hours=4, consecutive_slots=2, batch_mode="full", credits=2),

        # =====================================================================
        # SEMESTER VII - DIV A (Hall No. 22)
        # =====================================================================
        Course(id="S7A_CNS", name="Cryptography & Network Security", code="22UCSC700", division_id="SEM7_DIV_A", primary_teacher_id="T_SMJ", type="theory", lecture_hours=4, credits=4),
        # Synchronized Elective Basket 1 (Distributed Systems vs NLP)
        Course(id="S7A_DSA", name="Distributed Systems & Apps", code="22UCSE720", division_id="SEM7_DIV_A", primary_teacher_id="T_SGY", type="theory", lecture_hours=3, credits=3, elective_group="SEM7_ELEC1"),
        Course(id="S7A_NLP", name="Natural Language Processing", code="22UCSE721", division_id="SEM7_DIV_A", primary_teacher_id="T_VGK", type="theory", lecture_hours=3, credits=3, elective_group="SEM7_ELEC1"),
        Course(id="S7A_ST", name="Software Testing", code="22UCSE731", division_id="SEM7_DIV_A", primary_teacher_id="T_SDP", type="theory", lecture_hours=3, credits=3),
        Course(id="S7A_BCT", name="Blockchain Technology (Open Elec)", code="22UCSO740", division_id="SEM7_DIV_A", primary_teacher_id="T_ASP", type="theory", lecture_hours=3, credits=3),
        Course(id="S7A_CNSLAB", name="CNS Laboratory", code="22UCSL701", division_id="SEM7_DIV_A", primary_teacher_id="T_SMJ", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),
        Course(id="S7A_MAJPROJ", name="Major Project-I (Full Class)", code="22UCSL702", division_id="SEM7_DIV_A", primary_teacher_id="T_RS", secondary_teacher_ids=["T_PMK"], type="project", practical_hours=4, consecutive_slots=2, batch_mode="full", credits=6),

        # =====================================================================
        # SEMESTER VII - DIV B (CSE Seminar Hall)
        # =====================================================================
        Course(id="S7B_CNS", name="Cryptography & Network Security", code="22UCSC700", division_id="SEM7_DIV_B", primary_teacher_id="T_SSV", type="theory", lecture_hours=4, credits=4),
        Course(id="S7B_DSA", name="Distributed Systems & Apps", code="22UCSE720", division_id="SEM7_DIV_B", primary_teacher_id="T_SGY", type="theory", lecture_hours=3, credits=3, elective_group="SEM7_ELEC1"),
        Course(id="S7B_NLP", name="Natural Language Processing", code="22UCSE721", division_id="SEM7_DIV_B", primary_teacher_id="T_VGK", type="theory", lecture_hours=3, credits=3, elective_group="SEM7_ELEC1"),
        Course(id="S7B_ST", name="Software Testing", code="22UCSE731", division_id="SEM7_DIV_B", primary_teacher_id="T_RA", type="theory", lecture_hours=3, credits=3),
        Course(id="S7B_BCT", name="Blockchain Technology (Open Elec)", code="22UCSO740", division_id="SEM7_DIV_B", primary_teacher_id="T_ASP", type="theory", lecture_hours=3, credits=3),
        Course(id="S7B_CNSLAB", name="CNS Laboratory", code="22UCSL701", division_id="SEM7_DIV_B", primary_teacher_id="T_SSV", type="lab", practical_hours=2, consecutive_slots=2, batch_mode="batch_rotation", credits=1),
        Course(id="S7B_MAJPROJ", name="Major Project-I (Full Class)", code="22UCSL702", division_id="SEM7_DIV_B", primary_teacher_id="T_RS", secondary_teacher_ids=["T_PMK"], type="project", practical_hours=4, consecutive_slots=2, batch_mode="full", credits=6)
    ]

    # Tag academic year, curriculum scheme, semester, and official syllabus order
    # without overwriting older academic scheme records (22U* remains "2022 Scheme").
    div_sem_map = {d.id: d.semester for d in divisions}
    sem_order_counter = {}
    first_year_orders = {
        sem: {item["code"]: item["syllabus_order"] for item in items}
        for sem, items in OFFICIAL_2026_27_FIRST_YEAR_SCHEME["semesters"].items()
    }
    for c in courses:
        sem = div_sem_map.get(c.division_id, 1)
        c.semester = sem
        c.academic_year = "2026-27"
        c.scheme = "2026-27" if str(c.code).startswith("26U") else "2022 Scheme"
        if sem in first_year_orders and c.code in first_year_orders[sem]:
            c.syllabus_order = first_year_orders[sem][c.code]
        else:
            key = (c.division_id, c.code)
            if key not in sem_order_counter:
                sem_order_counter[key] = len([k for k in sem_order_counter if k[0] == c.division_id]) + 1
            c.syllabus_order = sem_order_counter[key]

    if include_sem2:
        divisions.extend([
            Division(id="SEM2_DIV_A", name="SEM II - Div A", semester=2, section="A", default_room_id="HALL_1", batches=["A1", "A2"], strength=60),
            Division(id="SEM2_DIV_B", name="SEM II - Div B", semester=2, section="B", default_room_id="ROOM_4", batches=["B1", "B2"], strength=60),
        ])
        sem2_teachers_a = {
            "26UMATCS21": "T_MATH_A", "26UPHYCS22": "T_SHASH", "26UCED23": "T_JVV",
            "26UESC243": "T_KAV", "26UPLC254": "T_C_A", "26UENG26": "T_SK",
            "26UKSK27/26UKBK27": "T_MPV", "26UIDT28": "T_AI_A",
        }
        sem2_teachers_b = {
            "26UMATCS21": "T_MATH_B", "26UPHYCS22": "T_PRI", "26UCED23": "T_SBK",
            "26UESC243": "T_NANC", "26UPLC254": "T_C_B", "26UENG26": "T_SK",
            "26UKSK27/26UKBK27": "T_MPV", "26UIDT28": "T_AI_B",
        }
        for div_id, tmap in (("SEM2_DIV_A", sem2_teachers_a), ("SEM2_DIV_B", sem2_teachers_b)):
            for item in OFFICIAL_2026_27_FIRST_YEAR_SCHEME["semesters"][2]:
                code = item["code"]
                courses.append(Course(
                    id=f"{div_id}_{code.replace('/', '_')}",
                    name=item["name"],
                    code=code,
                    division_id=div_id,
                    primary_teacher_id=tmap[code],
                    type="theory",
                    lecture_hours=item["lecture_hours"],
                    tutorial_hours=item["tutorial_hours"],
                    practical_hours=item["practical_hours"],
                    credits=item["credits"],
                    academic_year="2026-27",
                    scheme="2026-27",
                    semester=2,
                    syllabus_order=item["syllabus_order"],
                ))

    # Ensure each lab has three distinct faculty members. For parallel batch
    # rotations in a division, reserve every lab's course instructor first and
    # avoid reusing an additional instructor across that division's lab courses.
    faculty_loads = {teacher.id: 0 for teacher in teachers}
    reserved_lab_instructors = {c.primary_teacher_id for c in courses if c.type == "lab"}
    for division in divisions:
        division_labs = [c for c in courses if c.division_id == division.id and c.type == "lab"]
        used_additional = set()
        for course in division_labs:
            course.credits = 1
            assigned = [course.primary_teacher_id]
            is_chem_lab = ("CHEM" in (course.code or "").upper()) or ("CHEMISTRY" in (course.name or "").upper())
            if is_chem_lab:
                eligible = [
                    teacher for teacher in teachers
                    if "CHEM" in (teacher.department or "").upper()
                    and teacher.id != course.primary_teacher_id
                    and teacher.id not in used_additional
                ]
            else:
                eligible = [teacher for teacher in teachers
                            if teacher.department == "CSE"
                            and teacher.id not in reserved_lab_instructors
                            and teacher.id not in used_additional]
            eligible.sort(key=lambda teacher: (0 if teacher.id not in reserved_lab_instructors else 1, faculty_loads.get(teacher.id, 0), teacher.name))
            for teacher in eligible:
                if len(assigned) >= 3: break
                assigned.append(teacher.id)
                used_additional.add(teacher.id)
            course.secondary_teacher_ids = assigned[1:3]
            for teacher_id in assigned:
                faculty_loads[teacher_id] = faculty_loads.get(teacher_id, 0) + 2

    return TimetableRequest(
        institution="Shri Dharmasthala Manjunatheshwara College of Engineering & Technology (SDMCET), Dharwad",
        department="Department of Computer Science & Engineering",
        config=config,
        rooms=rooms,
        teachers=teachers,
        divisions=divisions,
        courses=courses
    )
