@echo off
rem Internal compatibility wrapper for the frontend console window.
setlocal EnableExtensions
set "SCRIPT_DIR=%~dp0"
set "PYTHONUTF8=1"
set "VENV_PY=%SCRIPT_DIR%..\backend\.venv\Scripts\python.exe"
if not exist "%VENV_PY%" exit /b 1
"%VENV_PY%" "%SCRIPT_DIR%run_service.py" frontend
exit /b %ERRORLEVEL%
