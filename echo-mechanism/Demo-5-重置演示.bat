@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
"backend\.venv\Scripts\python.exe" -m demo.manage_demo reset %*
set "RC=%ERRORLEVEL%"
if not defined ECHO_DEMO_NO_PAUSE pause
exit /b %RC%
