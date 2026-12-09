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

Open a terminal in `CampusFlow_SDMCET_Updated/backend` and run:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

Backend URL: `http://127.0.0.1:8000`
API documentation: `http://127.0.0.1:8000/docs`

### 2. Start the frontend

Open a second terminal in `CampusFlow_SDMCET_Updated/frontend/CampusFlow_Frontend` and run:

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

The supplied default dataset was run through the solver after these changes: 222 scheduled entries and zero reported faculty, room, division and batch clashes. Custom data is still subject to the solver's validation and scheduling capacity.

## Important existing limitation

Faculty/course additions and edits made in the Admin frontend are included in the next generation request, but this supplied project does not have a database-backed CRUD API, so those changes are not permanently saved after the browser session/backend restart. The room and preferred day/period fields on the allocation screen are preferences only; the current request model does not enforce those preferences as fixed placements.
