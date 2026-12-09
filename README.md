# 🚀 CampusFlow – Smart Timetable Generator

<p align="center">
  <b>A smart, web-based timetable generation system designed for SDMCET.</b>
</p>

<p align="center">
  <a href="https://timetable-generator-neon-five.vercel.app/">
    <img src="https://img.shields.io/badge/Live%20Demo-Visit%20Website-7C3AED?style=for-the-badge&logo=vercel&logoColor=white" alt="Live Demo"/>
  </a>
  <a href="https://timetable-generator-3-ys9r.onrender.com/docs">
    <img src="https://img.shields.io/badge/API-Swagger%20Docs-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="API Docs"/>
  </a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Frontend-React-61DAFB?style=flat-square&logo=react&logoColor=black"/>
  <img src="https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white"/>
  <img src="https://img.shields.io/badge/Language-Python-3776AB?style=flat-square&logo=python&logoColor=white"/>
  <img src="https://img.shields.io/badge/Deployment-Vercel-black?style=flat-square&logo=vercel"/>
  <img src="https://img.shields.io/badge/Backend%20Hosting-Render-46E3B7?style=flat-square&logo=render&logoColor=black"/>
</p>

---

## 🌐 Live Application

**Try CampusFlow:** 

🔗 https://timetable-generator-neon-five.vercel.app/

**Backend API:**

🔗 https://timetable-generator-3-ys9r.onrender.com/

**API Documentation:**

🔗 https://timetable-generator-3-ys9r.onrender.com/docs

---

## 📌 About the Project

CampusFlow is a smart timetable generation system developed to simplify academic timetable management at SDM College of Engineering and Technology (SDMCET).

Creating and managing academic timetables manually can be time-consuming and challenging. Coordinating subjects, faculty members, semesters and sections requires careful planning.

CampusFlow aims to streamline this process through a web-based application with a React frontend and a Python FastAPI backend.

The system is designed around three user roles:

- **Student:** Access academic timetable information.
- **Faculty:** Access faculty-related timetable information.
- **Admin:** Manage academic timetable operations.

The project focuses on making timetable management more organized, accessible and efficient.

## 🎯 Problem Statement

Traditional timetable preparation involves several manual activities, including organizing subjects, assigning faculty and coordinating schedules across different sections.

This can result in:
- Time-consuming timetable preparation.
- Difficulty managing multiple semesters and sections.
- Challenges in coordinating academic schedules.
- Repeated manual updates.

CampusFlow aims to provide a centralized digital solution for these challenges.

## ✨ Key Features

- 📅 Smart academic timetable generation.
- 🎓 Support for multiple academic semesters.
- 🏫 Section-based timetable organization.
- 👥 Role-oriented interfaces for Students, Faculty and Admin.
- ⚡ React-based interactive frontend.
- 🔗 FastAPI backend for API communication.
- 📱 Web-based access to the application.
- ☁️ Cloud deployment for frontend and backend.

## 🏫 Academic Scope

The application is designed around the SDMCET academic structure.

| Academic Level | Sections |
|---|---|
| CSE Semester I | A, B |
| CSE Semester III | A, B |
| CSE Semester V | A, B |
| CSE Semester VII | A, B |

## 🛠️ Technology Stack

### Frontend
- React.js
- JavaScript
- HTML5
- CSS3

### Backend
- Python
- FastAPI
- REST API

### Deployment
- Vercel – Frontend hosting
- Render – Backend hosting

## 🏗️ System Architecture

CampusFlow follows a frontend-backend architecture.

```text
           USER
             |
             v
     REACT FRONTEND
       (Vercel)
             |
             | HTTP Requests
             v
      FASTAPI BACKEND
        (Render)
             |
             v
      API PROCESSING
             |
             v
       JSON RESPONSE
             |
             v
      REACT FRONTEND
             |
             v
       DISPLAY RESULTS
```

The React frontend communicates with the FastAPI backend through API requests. The backend processes requests and returns responses to the frontend.

## 📂 Project Structure

```text
TIMETABLE-GENERATOR/
│
├── backend/
│   ├── requirements.txt
│   └── Python backend source files
│
├── frontend/
│   ├── CampusFlow_Frontend/
│   │   └── React application files
│   └── package.json
│
├── .gitignore
│
└── README.md
```

*The structure above shows the main project organization. Refer to the repository for the complete source files.*

## ⚙️ Installation and Setup

Follow these steps to run the project locally.

### 1. Clone the Repository

```bash
git clone https://github.com/nayakveda84/TIMETABLE-GENERATOR.git
```

```bash
cd TIMETABLE-GENERATOR
```

### 2. Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

Start the FastAPI application using the appropriate Uvicorn module and application name from your backend entry-point file.

The local API documentation should be accessible at:

```text
http://127.0.0.1:8000/docs
```

### 3. Frontend Setup

Open another terminal and navigate to the React application directory:

```bash
cd frontend/CampusFlow_Frontend
```

Install dependencies:

```bash
npm install
```

Start the development server:

```bash
npm run dev
```

The frontend will run at the local URL provided by your development server.

### 4. Connect Frontend and Backend

Configure the frontend API base URL to point to your running backend.

For local development:

```text
http://127.0.0.1:8000
```

For production:

```text
https://timetable-generator-3-ys9r.onrender.com
```

Ensure the frontend uses the correct API configuration expected by your source code.

## 🔌 API Documentation

CampusFlow uses FastAPI to expose backend API endpoints.

Interactive API documentation is available through Swagger UI.

**Explore the API:**

https://timetable-generator-3-ys9r.onrender.com/docs

## ☁️ Deployment

The application is deployed using separate hosting platforms for the frontend and backend.

| Component | Platform | Status |
|---|---|---|
| Frontend | Vercel | Deployed |
| Backend | Render | Deployed |
| API Documentation | FastAPI Swagger | Available |

**Live Website:** https://timetable-generator-neon-five.vercel.app/

**Backend:** https://timetable-generator-3-ys9r.onrender.com/

## 🔮 Future Enhancements

Potential improvements include:

- Automated faculty and classroom conflict detection.
- More flexible timetable generation constraints.
- Timetable export as PDF.
- Improved faculty workload management.
- Notifications for timetable changes.
- Enhanced reporting and administration features.

## 🎓 Learning Outcomes

This project provides practical experience with:

- Building full-stack web applications.
- Developing REST APIs using FastAPI.
- Integrating React with a Python backend.
- Organizing frontend and backend codebases.
- Deploying applications using cloud platforms.
- Understanding real-world academic scheduling requirements.

## 👩‍💻 Contributors

Developed as an academic project for SDM College of Engineering and Technology.

## 📄 License

This project is intended for educational and academic purposes.

---

<p align="center">
  <b>Built with ❤️ to make academic scheduling smarter and simpler.</b>
</p>

<p align="center">
  ⭐ If you find this project interesting, consider giving the repository a star!
</p>
