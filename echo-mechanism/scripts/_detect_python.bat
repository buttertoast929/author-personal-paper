@echo off
rem 内部辅助脚本：依次尝试 Windows Python Launcher 与 PATH 中的 python。
rem 成功后在本脚本调用者的环境中设置 PYTHON_CMD 和 PYTHON_VERSION。
set "PYTHON_CHECK=%~dp0python_ok.py"
set "PYTHON_CMD="
set "PYTHON_VERSION="

where py >nul 2>nul
if errorlevel 1 goto :try_python
py -3 "%PYTHON_CHECK%" >nul 2>nul
if errorlevel 1 goto :try_python
set "PYTHON_CMD=py -3"
for /f "delims=" %%v in ('py -3 --version 2^>^&1') do set "PYTHON_VERSION=%%v"
exit /b 0

:try_python
where python >nul 2>nul
if errorlevel 1 exit /b 1
python "%PYTHON_CHECK%" >nul 2>nul
if errorlevel 1 exit /b 1
set "PYTHON_CMD=python"
for /f "delims=" %%v in ('python --version 2^>^&1') do set "PYTHON_VERSION=%%v"
exit /b 0
