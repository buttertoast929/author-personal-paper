@echo off
chcp 65001 >nul
setlocal EnableExtensions
set "PYTHONUTF8=1"
title 回声机制 - 一键启动

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "ROOT=%%~fI"
set "NO_BROWSER=0"
set "NO_PAUSE=0"
if /i "%~1"=="--no-browser" set "NO_BROWSER=1"
if /i "%~2"=="--no-pause" set "NO_PAUSE=1"

echo.
echo ==================================================
echo   回声机制 · 本地一键启动
echo ==================================================
echo.
call "%SCRIPT_DIR%check_environment.bat" --no-pause
if errorlevel 1 goto :fail

set "VENV_PY=%ROOT%\backend\.venv\Scripts\python.exe"
if not exist "%VENV_PY%" goto :need_setup
if not exist "%ROOT%\frontend\node_modules\.bin\vite.cmd" goto :need_setup

echo.
echo [1/4] 正在检查本机端口 8000 和 5173……
"%VENV_PY%" "%SCRIPT_DIR%port_check.py" 8000
if errorlevel 1 goto :ports_busy
"%VENV_PY%" "%SCRIPT_DIR%port_check.py" 5173
if errorlevel 1 goto :ports_busy

echo.
echo [2/4] 正在确认数据库结构是最新的。已有数据不会被删除……
pushd "%ROOT%\backend"
"%VENV_PY%" -m alembic upgrade head
set "MIGRATE_RESULT=%ERRORLEVEL%"
popd
if not "%MIGRATE_RESULT%"=="0" goto :migrate_failed

echo.
echo [3/4] 正在打开后端窗口并等待它就绪……
start "回声机制 · 后端（8000）" /D "%ROOT%\backend" cmd /k call "%SCRIPT_DIR%_run_backend.bat"
"%VENV_PY%" "%SCRIPT_DIR%wait_for_url.py" "http://127.0.0.1:8000/api/v1/health" 45
if errorlevel 1 goto :backend_timeout

echo.
echo [4/4] 正在打开前端窗口并等待它就绪……
start "回声机制 · 前端（5173）" /D "%ROOT%\frontend" cmd /k call "%SCRIPT_DIR%_run_frontend.bat"
"%VENV_PY%" "%SCRIPT_DIR%wait_for_url.py" "http://127.0.0.1:5173/" 45
if errorlevel 1 goto :frontend_timeout

echo.
echo ==================================================
echo   [启动成功] 回声机制已经可以访问
echo ==================================================
echo   前端页面：http://127.0.0.1:5173
echo   后端服务：http://127.0.0.1:8000
echo   接口文档：http://127.0.0.1:8000/docs
echo.
echo 正在使用两个窗口分别显示后端和前端日志。
echo 停止服务：分别在这两个窗口中按 Ctrl+C，或直接关闭它们。
echo.

if "%NO_BROWSER%"=="0" start "" "http://127.0.0.1:5173/"
if "%NO_BROWSER%"=="0" echo 已尝试用默认浏览器打开页面。若没有自动打开，请手动复制上面的前端地址。
if "%NO_PAUSE%"=="1" exit /b 0
pause
exit /b 0

:need_setup
echo [错误] 还没有完成安装或依赖不完整。
echo 请先双击运行 scripts\setup_windows.bat，等待它显示“安装和数据库初始化均已成功”。
goto :fail

:ports_busy
echo.
echo [错误] 端口检查没有通过，启动已停止，没有关闭任何已有程序。
echo 如果回声机制已经在运行，请直接访问 http://127.0.0.1:5173
echo 如果端口被别的程序占用，请关闭那个程序后再运行本脚本。
goto :fail

:migrate_failed
echo [错误] 数据库迁移失败，启动已停止。请查看上方 Alembic 的错误信息。
echo 不要删除已有数据库；可再次查看 docs\08-Windows安装教程.md 的排查说明。
goto :fail

:backend_timeout
echo [错误] 后端没有在 45 秒内就绪。请查看标题为“回声机制 · 后端（8000）”的窗口中的错误信息。
echo 如果之前已经打开过本脚本，请先关闭那次启动的窗口，再重新运行。
goto :fail

:frontend_timeout
echo [错误] 前端没有在 45 秒内就绪。请查看标题为“回声机制 · 前端（5173）”的窗口中的错误信息。
echo 关闭本次启动打开的后端和前端窗口后，再重新运行本脚本。
goto :fail

:fail
echo.
if "%NO_PAUSE%"=="1" exit /b 1
pause
exit /b 1
