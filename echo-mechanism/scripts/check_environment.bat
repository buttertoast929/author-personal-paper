@echo off
chcp 65001 >nul
setlocal EnableExtensions
set "PYTHONUTF8=1"
title 回声机制 - 环境检查

echo.
echo ==================================================
echo   回声机制 · 基础环境检查
echo ==================================================
echo.

call "%~dp0_detect_python.bat"
if errorlevel 1 goto :no_python
echo [正常] Python：%PYTHON_VERSION%  ^(使用 %PYTHON_CMD%^)

%PYTHON_CMD% "%~dp0check_versions.py"
if errorlevel 1 goto :failed

echo.
echo [通过] 基础环境符合要求。
echo 下一步：双击 scripts\setup_windows.bat 完成安装与数据库初始化。
echo.
if /i not "%~1"=="--no-pause" pause
exit /b 0

:no_python
echo [错误] 没有找到 Python 3.11 或更高版本。
echo 请到 https://www.python.org/downloads/windows/ 安装 Python 3.11 或更高版本。
echo 安装时请勾选“Add python.exe to PATH”，安装后关闭并重新打开本窗口。
echo 如果已安装多个版本，请确认 Windows Python Launcher（py 命令）可用。
goto :failed

:failed
echo.
echo [未通过] 请先解决上面的问题，再重新运行 scripts\check_environment.bat。
echo.
if /i not "%~1"=="--no-pause" pause
exit /b 1
