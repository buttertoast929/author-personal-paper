@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
if not exist "backend\.venv\Scripts\python.exe" (
  echo [Missing] Run scripts\setup_windows.bat first.
  if not defined ECHO_DEMO_NO_PAUSE pause
  exit /b 1
)
"backend\.venv\Scripts\python.exe" -m demo.manage_demo start-a %*
set "RC=%ERRORLEVEL%"
if not defined ECHO_DEMO_NO_PAUSE pause
exit /b %RC%
