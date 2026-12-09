# CampusFlow SDMCET — Frontend + Backend

This folder contains the React/Vite frontend and FastAPI backend together.

## Main update in this version

- Admin allocation is explicitly split by semester and division. Select a semester, then choose Division A or Division B.
- The faculty dropdowns are stored against each division's own course record. Assigning a teacher to a subject in Division A does not overwrite the corresponding subject in Division B.
- Division A and Division B can use different faculty for the same subject. If the same faculty member is selected for both, the solver must place those classes in different periods.
- One Generate action submits the full dataset for Semesters I, III, V and VII, including both divisions, in one generation request.
- The solver reserves secondary faculty for lab/project assignments and checks them for clashes as well as primary faculty.
- The backend keeps the latest generated timetable in memory. Student, faculty, room and CSV views read that generated result instead of independently regenerating the default dataset.
- The existing Admin screens and the supplied dataset/resources are retained.

## Run on Windows / VS Code

### 1. Start the backend

Open a terminal in `campusflow_work/backend` and run:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

Backend URL: `http://127.0.0.1:8000`
API documentation: `http://127.0.0.1:8000/docs`

### 2. Start the frontend

Open a second terminal in `campusflow_work/frontend/CampusFlow_Frontend` and run:

```powershell
npm install
npm run dev
```

Open the Vite URL shown in the terminal (normally `http://localhost:5173`).

If the backend is running on another URL, copy `.env.example` to `.env` and set `VITE_API_URL` to that backend URL, then restart Vite.

## How to allocate separately

1. Open **Timetable allocation**.
2. Choose Semester I, III, V or VII.
3. Choose **Division A**. Assign faculty to each subject.
4. Choose **Division B**. Assign faculty independently to the same or different subjects.
5. Repeat for every semester.
6. Click **Generate all semester timetables** once. The result includes all eight divisions.
7. Open **Generated timetables** and select each division to view its own timetable.

## Verification

From the backend folder:

```powershell
python test_backend.py
```

The supplied default dataset was run through the solver after these changes: 250 scheduled entries and zero reported faculty, room, division and batch clashes in the latest backend verification run. Custom data is still subject to the solver's validation and scheduling capacity.

## Important existing limitation

Faculty/course additions and edits made in the Admin frontend are included in the next generation request, but this supplied project does not have a database-backed CRUD API, so those changes are not permanently saved after the browser session/backend restart. The timetable allocation screen now sends the selected day, period and room to the backend as generation preferences. The solver uses those values as first-choice placements, subject to valid resource and clash constraints; laboratory rotation fallbacks remain available when a preferred combination cannot be placed.


## Advanced timetable administration (added)
The backend now includes SQLite-persisted administrative APIs:
- `/api/admin/versions` list generated snapshots; `/api/admin/versions/{id}` read; `/restore` restore; `/compare/{id1}/{id2}` compare.
- `/api/admin/faculty-availability` GET/PUT unavailable faculty day/period records.
- `/api/admin/faculty-suggestions/{course_id}` ranks eligible CSE faculty by current scheduled workload for administrator review.
- `/api/admin/elective-groups` GET/POST stores configurable elective group definitions.
- `/api/admin/resources` GET/POST/DELETE stores shared resource records including type and capacity.
- `/api/admin/validate` performs hard-clash and availability validation.
- `/api/admin/quality-report` returns schedule coverage, resource use, workload and unresolved-clash metrics.
- `/api/admin/timetable/{entry_id}` PATCH supports manual day/period/faculty/room changes and returns immediate validation warnings.
- `/api/admin/timetable/revert` reverts the most recent manual edit.

Persistence is in `backend/campusflow_admin.db` (created on first use). Back up this file with department data.
Important implementation note: the existing CSP solver remains responsible for timetable construction and its existing forward-checking/MRV search. The new administrative APIs add persistence, workload-ranked faculty suggestions, version history, edits and post-generation validation. Availability is validated after generation; this release does not yet feed availability into the solver's search/backtracking loop, nor does it automatically repair every infeasible clash. A result with detected hard violations is explicitly marked `INVALID`, not clash-free. Administrators should review validation before publishing.


## Official SDMCET reference update (AY 2026-27)
Semester-I CSE course codes, subjects, faculty and timetable slots were cross-checked against the official CSE department page and the published I-Sem A/B timetable (w.e.f. 03-08-2026). Mathematics-I practical sessions are now explicitly represented as a lab component for both divisions. The official syllabus records Mathematics-I as an integrated 4-credit course with practical instruction hours; the lab component is shown separately for scheduling and its 1-credit workload label is not an additional credit on top of the integrated course total.

Official sources: https://sdmcet.ac.in/ug/computer-science-engineering/ and https://sdmcet.ac.in/downloads/2026/cse/UG_TT_%20I%20Sem%20_CSE_2026-27_Odd_Sem.pdf

## Batch-wise laboratory scheduling update (2026-27)

The Advanced timetable administration page now includes **Batch-wise laboratory scheduling**. It provides semester, division, actual configured batch, laboratory subject, laboratory room, day, continuous two-hour slot, Course Instructor, Additional Faculty 1 and Additional Faculty 2 controls. The two additional faculty dropdowns show current scheduled workload in hours, prioritize lower workloads, and exclude staff who are busy, marked unavailable, or over the daily/weekly limit for the selected block.

### Batch configuration and official timetable defaults

- Semester I: Division A has A1/A2; Division B has B1/B2.
- Semesters III, V and VII: each division has three batches (A1/A2/A3 or B1/B2/B3).
- Semester I Mathematics-I Laboratory remains a full-division session in the generated default because the published timetable does not mark it with an A1/A2 batch suffix. Administrators can instead allocate it batch-by-batch in the laboratory administration panel.
- Semester V Minor Project-I and Semester VII Major Project-I remain project-type practical courses, separate from laboratory subjects; the generator places their practical blocks in continuous two-hour sessions.
- The solver tries the published day/time defaults first. If a faculty member or room is already committed, it tries deterministic alternative two-hour blocks and still enforces faculty, batch and room clashes.

### Two-hour SDMCET period options

The laboratory slot selector offers exactly the two requested continuous blocks: 8:00–10:00 AM (periods 1–2) and 10:30 AM–12:30 PM (periods 4–5). The 10:00–10:30 AM tea break is never crossed. Other theory timetable periods and the lunch break remain in the official bell-time grid.

### Laboratory administration API

- `GET /api/admin/laboratory-options` — divisions, batch lists, lab subjects, lab rooms and period slots.
- `GET /api/admin/laboratory-assignments` — saved batch-wise assignments.
- `GET /api/admin/laboratory-faculty-suggestions` — workload-ranked staff who are available for both selected periods.
- `POST /api/admin/laboratory-assignments` — save a two-hour session with three distinct faculty members.
- `DELETE /api/admin/laboratory-assignments/{assignment_id}` — remove an assignment and recalculate the schedule workload.

Manual lab assignments and administrative records are stored in `backend/campusflow_admin.db`; the latest timetable itself remains in backend memory, as in the existing application. The database is created automatically on first use.

### Verification

From the backend directory:

```powershell
python -m pytest -q
python test_backend.py
```

The regression tests check that each configured laboratory session has two consecutive periods, three distinct faculty members, and the required batch coverage. The manual assignment API was also tested for simultaneous different-batch sessions, batch-clash rejection, and two-hour workload accounting.

Official CSE AY 2026-27 timetable references:
- Department page: https://sdmcet.ac.in/ug/computer-science-engineering/
- Semester I: https://sdmcet.ac.in/downloads/2026/cse/UG_TT_%20I%20Sem%20_CSE_2026-27_Odd_Sem.pdf
- Semester III: https://sdmcet.ac.in/downloads/2026/cse/UG_TT_%20III%20Sem%20_CSE_2026-27_Odd_Sem.pdf
- Semester V: https://sdmcet.ac.in/downloads/2026/cse/UG_TT_%20V%20Sem%20_CSE_2026-27_Odd_Sem.pdf
- Semester VII: https://sdmcet.ac.in/downloads/2026/cse/UG_TT_%20VII%20Sem%20_CSE_2026-27_Odd_Sem.pdf

Frontend verification note: the updated React JSX files were transpiled for syntax validation successfully. A full Vite production build could not be run in this environment because `npm install` timed out before dependencies were downloaded. On the target computer, run `npm install` and `npm run build` in `frontend/CampusFlow_Frontend`.


## Timetable presentation and dashboard time allocation (latest update)

- The generated timetable prints six independent weekday rows: Monday through Saturday.
- The timetable grid follows the uploaded official CSE timetable structure: college and department heading, semester/division title, period-time columns, separate tea/lunch breaks, course table with credits and L–T–P, and instructor details.
- A two-hour lab is displayed as one merged cell spanning both consecutive periods, with its complete time interval.
- The dashboard's day, time-period and room selections are included in the Generate Timetable request. Lab dashboard choices are restricted to 8:00–10:00 AM or 10:30 AM–12:30 PM.
- Backend regression suite: 7 tests passed. API smoke checks returned HTTP 200 for health, data, lab options and timetable generation. The generated schedule contained 46 lab sessions, all starting in one of the two requested blocks, with zero reported hard clashes.
- Frontend JSX syntax validation passed. A full Vite build was not completed in this environment because npm dependency installation timed out; run `npm install` and `npm run build` locally to complete the production build.
