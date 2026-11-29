@echo off
rem Installs career-ops (https://github.com/career-ops-hq/career-ops, MIT) into .\app
rem and copies the example profile files in, without overwriting your own.
cd /d "%~dp0"
if not defined CAREER_OPS_VERSION set CAREER_OPS_VERSION=v1.40.0
if not exist app (
  git clone --depth 1 --branch %CAREER_OPS_VERSION% https://github.com/career-ops-hq/career-ops.git app || git clone --depth 1 https://github.com/career-ops-hq/career-ops.git app
)
if not exist app\config mkdir app\config
if not exist app\cv.md copy templates\cv.example.md app\cv.md >nul
if not exist app\config\profile.yml copy templates\profile.example.yml app\config\profile.yml >nul
if not exist app\modes\_profile.md copy templates\_profile.example.md app\modes\_profile.md >nul
if not exist app\modes\_custom.md copy templates\_custom.example.md app\modes\_custom.md >nul
if not exist app\portals.yml copy templates\portals.example.yml app\portals.yml >nul
cd app
call npm install --omit=dev --no-audit --no-fund
echo.
echo career-ops is ready in career-ops\app.
echo 1. Edit app\cv.md, app\config\profile.yml and app\modes\_profile.md with your own details.
echo 2. Check the setup:   cd career-ops\app ^&^& node doctor.mjs
echo 3. Scan portals:      node scan.mjs --since 2
echo 4. Evaluate a job:    open your AI CLI (e.g. claude) in career-ops\app and paste a job URL.
pause
