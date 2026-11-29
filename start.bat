@echo off
rem Werkstudent Copilot: double-click to start. Close this window to stop the app.
title Werkstudent Copilot
cd /d "%~dp0backend"
set "COPILOT_DATA_DIR=%~dp0data"

where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")
%PY% --version >nul 2>nul || (
  echo Python is not installed. Install Python 3.11 or newer from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH" during setup. Then double-click start.bat again.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo First start: setting up. This takes a minute...
  %PY% -m venv .venv || (echo Could not create the Python environment. & pause & exit /b 1)
)
fc /b requirements.txt ".venv\installed-requirements.txt" >nul 2>nul || (
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || (echo Installing failed. Check your internet connection. & pause & exit /b 1)
  copy /y requirements.txt ".venv\installed-requirements.txt" >nul
)

echo.
echo Werkstudent Copilot is running at http://127.0.0.1:8000
echo Your data is in: %COPILOT_DATA_DIR%
echo Close this window to stop it.
start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:8000/"
".venv\Scripts\python.exe" -m uvicorn copilot.api:app --host 127.0.0.1 --port 8000
pause
