"""在独立控制台窗口中运行后端或前端服务。"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"


def set_console_title(title: str) -> None:
    if os.name == "nt":
        try:
            ctypes.windll.kernel32.SetConsoleTitleW(title)
        except (AttributeError, OSError):
            return


def pause_after_error() -> None:
    try:
        input("按回车键关闭窗口……")
    except (EOFError, KeyboardInterrupt):
        pass


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in {"backend", "frontend"}:
        print("[错误] 用法：run_service.py backend|frontend")
        return 2
    mode = sys.argv[1]
    comspec = os.environ.get("COMSPEC", "cmd.exe")
    if mode == "backend":
        set_console_title("回声机制 · 后端（8000）")
        print("正在启动回声机制后端，仅监听本机 127.0.0.1:8000。", flush=True)
        print("需要停止时，请在此窗口按 Ctrl+C，或直接关闭窗口。", flush=True)
        print(flush=True)
        command = [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ]
        cwd = BACKEND
    else:
        set_console_title("回声机制 · 前端（5173）")
        print("正在启动回声机制网页界面，仅监听本机 127.0.0.1:5173。", flush=True)
        print("需要停止时，请在此窗口按 Ctrl+C，或直接关闭窗口。", flush=True)
        print(flush=True)
        command = [comspec, "/d", "/c", "npm", "run", "dev"]
        cwd = FRONTEND

    try:
        result = subprocess.run(command, cwd=str(cwd), check=False)
    except KeyboardInterrupt:
        print("\n服务已停止。", flush=True)
        return 0

    if result.returncode != 0:
        print(
            "\n[错误] 服务已经停止。请查看上面的错误信息，或重新运行 scripts\\setup_windows.bat。",
            flush=True,
        )
        pause_after_error()
        return result.returncode or 1
    print("\n服务已停止。", flush=True)
    return 0


if __name__ == "__main__":
    if os.name != "nt":
        print("该脚本用于 Windows 本地启动。Linux 请参考 docs/09-部署教程.md。")
        raise SystemExit(2)
    raise SystemExit(main())
