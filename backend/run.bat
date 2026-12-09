@echo off
echo ======================================================================
echo  SDMCET DHARWAD - CSE DEPARTMENT AI TIMETABLE GENERATOR
echo ======================================================================
echo.
echo Installing requirements (if not installed)...
pip install -r requirements.txt
echo.
echo Starting FastAPI Backend Server on http://127.0.0.1:8000 ...
echo Interactive Swagger Docs will be available at http://127.0.0.1:8000/docs
echo.
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
pause
