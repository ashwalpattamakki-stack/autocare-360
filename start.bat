@echo off
rem Starts AutoCare 360 on this computer, using simulated AWS.
cd /d "%~dp0backend"
if not exist .venv py -3 -m venv .venv
.venv\Scripts\python -m pip install -q -r requirements.txt || (pause & exit /b 1)
echo Open http://localhost:8000 (press Ctrl+C here to stop)
.venv\Scripts\python -m uvicorn app.main:app --port 8000
pause
