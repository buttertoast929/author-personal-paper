@echo off
rem ASCII-only launcher. Chinese messages and startup logic are implemented in Python.
setlocal EnableExtensions
set "SCRIPT_DIR=%~dp0"
set "PYTHONUTF8=1"
call "%SCRIPT_DIR%_detect_python.bat"
if errorlevel 1 goto :no_python
%PYTHON_CMD% "%SCRIPT_DIR%start_windows.py" %*
set "EXIT_CODE=%ERRORLEVEL%"
goto :finish

:no_python
chcp 65001 >nul
type "%SCRIPT_DIR%messages\no_python.txt"
set "EXIT_CODE=1"

:finish
if /i "%~1"=="--no-pause" exit /b %EXIT_CODE%
if /i "%~2"=="--no-pause" exit /b %EXIT_CODE%
pause
exit /b %EXIT_CODE%
