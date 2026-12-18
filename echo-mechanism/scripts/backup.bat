@echo off
chcp 65001 >nul
setlocal EnableExtensions
set "PYTHONUTF8=1"
title 回声机制 - 备份数据库

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "ROOT=%%~fI"
set "VENV_PY=%ROOT%\backend\.venv\Scripts\python.exe"

echo.
echo ==================================================
echo   回声机制 · 备份本地数据库
echo ==================================================
echo.

if exist "%VENV_PY%" goto :ready
echo [错误] 还没有安装后端环境，无法备份。
echo 请先运行 scripts\setup_windows.bat 完成安装并创建数据库。
goto :fail

:ready
"%VENV_PY%" "%SCRIPT_DIR%backup_database.py" "%ROOT%\backups"
if errorlevel 1 goto :fail
echo.
echo 备份只读取数据库，不会改动正在使用的内容。
echo 恢复步骤请查看 docs\09-部署教程.md 中的“备份与恢复”一节。
echo.
if /i not "%~1"=="--no-pause" pause
exit /b 0

:fail
echo.
if /i not "%~1"=="--no-pause" pause
exit /b 1
