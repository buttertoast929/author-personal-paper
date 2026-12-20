@echo off
setlocal EnableExtensions
set "SCRIPT_DIR=%~dp0"
set "PYTHONUTF8=1"
call "%SCRIPT_DIR%_detect_python.bat"
if errorlevel 1 goto :no_python
%PYTHON_CMD% "%SCRIPT_DIR%check_ocr_environment.py" %*
set "EXIT_CODE=%ERRORLEVEL%"
goto :finish

:no_python
echo Python 3.11 was not found. Install Python 3.11 first.
set "EXIT_CODE=1"

:finish
if /i "%~1"=="--no-pause" exit /b %EXIT_CODE%
pause
exit /b %EXIT_CODE%
