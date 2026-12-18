@echo off
chcp 65001 >nul
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "ROOT=%%~fI"
title 回声机制 · 前端（5173）
cd /d "%ROOT%\frontend"
echo 正在启动回声机制网页界面，仅监听本机 127.0.0.1:5173。
echo 需要停止时，请在此窗口按 Ctrl+C，或直接关闭窗口。
echo.
call npm run dev
echo.
echo [错误] 前端已经停止。请查看上面的错误信息，或重新运行 scripts\setup_windows.bat。
pause
