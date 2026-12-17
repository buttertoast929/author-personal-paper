@echo off
chcp 65001 >nul
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "ROOT=%%~fI"
title 回声机制 · 后端（8000）
cd /d "%ROOT%\backend"
echo 正在启动回声机制后端，仅监听本机 127.0.0.1:8000。
echo 需要停止时，请在此窗口按 Ctrl+C，或直接关闭窗口。
echo.
"%ROOT%\backend\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
echo.
echo [错误] 后端已经停止。请查看上面的错误信息，或重新运行 scripts\setup_windows.bat。
pause
