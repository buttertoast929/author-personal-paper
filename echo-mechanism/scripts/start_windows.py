"""Windows 一键启动的中文实现。"""

from __future__ import annotations

import os
import platform
import subprocess
import sys
import webbrowser
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV_PYTHON = BACKEND / ".venv" / "Scripts" / "python.exe"
VITE_CMD = FRONTEND / "node_modules" / ".bin" / "vite.cmd"

import check_versions
from port_check import is_port_free


def run(command: list[str | Path], *, cwd: Path | None = None) -> int:
    return subprocess.run(
        [str(part) for part in command],
        cwd=str(cwd) if cwd is not None else None,
        check=False,
    ).returncode


def wait_for_url(url: str, timeout_seconds: int = 45) -> bool:
    return (
        run([VENV_PYTHON, SCRIPT_DIR / "wait_for_url.py", url, str(timeout_seconds)])
        == 0
    )


def spawn_service(mode: str) -> subprocess.Popen[bytes]:
    flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    cwd = BACKEND if mode == "backend" else FRONTEND
    return subprocess.Popen(
        [str(VENV_PYTHON), str(SCRIPT_DIR / "run_service.py"), mode],
        cwd=str(cwd),
        creationflags=flags,
        close_fds=True,
    )


def main() -> int:
    print()
    print("=" * 50)
    print("  回声机制 · 本地一键启动")
    print("=" * 50)
    print()
    print(f"[正常] Python：{platform.python_version()}")
    if check_versions.main() != 0:
        print()
        print(
            "[未通过] 请先解决上面的环境问题，再重新运行 scripts\\start_windows.bat。"
        )
        return 1

    if not VENV_PYTHON.exists() or not VITE_CMD.exists():
        print()
        print("[错误] 还没有完成安装或依赖不完整。")
        print(
            "请先运行 scripts\\setup_windows.bat，等待它显示“安装和数据库初始化均已成功”。"
        )
        return 1

    print()
    print("[1/4] 正在检查本机端口 8000 和 5173……")
    for port in (8000, 5173):
        if is_port_free(port):
            print(f"[正常] 本机端口 {port} 空闲。")
        else:
            print(f"[冲突] 本机端口 {port} 已被其他程序占用。", flush=True)
            print()
            print("[错误] 端口检查没有通过，启动已停止，没有关闭任何已有程序。")
            print("如果回声机制已经在运行，请直接访问 http://127.0.0.1:5173")
            print("如果端口被别的程序占用，请关闭那个程序后再运行本脚本。")
            return 1

    print()
    print("[2/4] 正在确认数据库结构是最新的。已有数据不会被删除……", flush=True)
    if run([VENV_PYTHON, "-m", "alembic", "upgrade", "head"], cwd=BACKEND) != 0:
        print("[错误] 数据库迁移失败，启动已停止。请查看上方 Alembic 的错误信息。")
        print("不要删除已有数据库；可再次查看 docs\\08-Windows安装教程.md 的排查说明。")
        return 1

    print()
    print("[3/4] 正在打开后端窗口并等待它就绪……", flush=True)
    backend_process = spawn_service("backend")
    if not wait_for_url("http://127.0.0.1:8000/api/v1/health"):
        print("[错误] 后端没有在 45 秒内就绪。请查看新打开的后端窗口中的错误信息。")
        print("如果之前已经打开过本脚本，请先关闭那次启动的窗口，再重新运行。")
        return 1
    print(f"[正常] 后端已响应（启动进程 PID {backend_process.pid}）。")

    print()
    print("[4/4] 正在打开前端窗口并等待它就绪……", flush=True)
    frontend_process = spawn_service("frontend")
    if not wait_for_url("http://127.0.0.1:5173/"):
        print("[错误] 前端没有在 45 秒内就绪。请查看新打开的前端窗口中的错误信息。")
        print("关闭本次启动打开的后端和前端窗口后，再重新运行本脚本。")
        return 1
    print(f"[正常] 前端已响应（启动进程 PID {frontend_process.pid}）。")

    print()
    print("=" * 50)
    print("  [启动成功] 回声机制已经可以访问")
    print("=" * 50)
    print("  前端页面：http://127.0.0.1:5173")
    print("  后端服务：http://127.0.0.1:8000")
    print("  接口文档：http://127.0.0.1:8000/docs")
    print()
    print("正在使用两个窗口分别显示后端和前端日志。")
    print("停止服务：分别在这两个窗口中按 Ctrl+C，或直接关闭它们。")
    print()
    if "--no-browser" not in sys.argv[1:]:
        try:
            webbrowser.open("http://127.0.0.1:5173/")
            print(
                "已尝试用默认浏览器打开页面。若没有自动打开，请手动复制上面的前端地址。"
            )
        except Exception:  # noqa: BLE001 - 浏览器打不开不应导致已经成功的启动失败
            print("未能自动打开浏览器，请手动复制上面的前端地址。")
    return 0


if __name__ == "__main__":
    if os.name != "nt":
        print("该脚本用于 Windows 本地启动。Linux 请参考 docs/09-部署教程.md。")
        raise SystemExit(2)
    raise SystemExit(main())
