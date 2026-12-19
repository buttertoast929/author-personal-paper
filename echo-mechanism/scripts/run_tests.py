"""一键运行所有测试套件，分别使用隔离的解释器/环境并汇总退出状态。

默认约定：
- 后端：backend/.venv 的 Python + pytest，工作目录 backend（105+ 项）
- 预处理：当前运行此脚本的 Python（需 OpenCV+NumPy）或 ECHO_PREPROCESS_PYTHON，
  在 echo-mechanism 根目录执行 unittest discover -s preprocessing/tests -v（5 项）
- 前端：npm.cmd test 与 npm.cmd run build，工作目录 frontend（需要先 npm ci）

可通过环境变量覆盖路径（用于独立 worktree/CI 验证）：
ECHO_BACKEND_PYTHON、ECHO_PREPROCESS_PYTHON、ECHO_NPM。
每个套件独立运行，即使前面失败也继续跑完并在末尾列出失败套件。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"


def default_backend_python() -> Path | None:
    candidates = [
        Path(os.environ["ECHO_BACKEND_PYTHON"]) if os.environ.get("ECHO_BACKEND_PYTHON") else None,
        BACKEND / ".venv" / "Scripts" / "python.exe",
        BACKEND / ".venv" / "bin" / "python",
    ]
    return next((path for path in candidates if path is not None and path.exists()), None)


def default_preprocess_python() -> Path | None:
    if os.environ.get("ECHO_PREPROCESS_PYTHON"):
        path = Path(os.environ["ECHO_PREPROCESS_PYTHON"])
        return path if path.exists() else None
    # 预处理需要 OpenCV+NumPy；若 backend 环境没有，可使用项目外系统 Python。
    candidates = [BACKEND / ".venv" / "Scripts" / "python.exe", BACKEND / ".venv" / "bin" / "python", Path(sys.executable)]
    for path in candidates:
        if not path.exists():
            continue
        probe = subprocess.run(
            [str(path), "-c", "import cv2, numpy"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if probe.returncode == 0:
            return path
    return None


def npm_command() -> str | None:
    if os.environ.get("ECHO_NPM"):
        return os.environ["ECHO_NPM"]
    return shutil.which("npm.cmd") or shutil.which("npm")


def run_suite(name: str, command: list[str] | None, cwd: Path) -> tuple[str, int, str]:
    if command is None:
        print(f"\n[{name}] 跳过：未找到所需解释器/依赖环境。")
        return name, 127, "missing environment"
    print(f"\n[{name}] {' '.join(command)} (cwd={cwd})", flush=True)
    completed = subprocess.run(command, cwd=str(cwd), check=False)
    status = "PASS" if completed.returncode == 0 else f"FAIL({completed.returncode})"
    print(f"[{name}] {status}", flush=True)
    return name, completed.returncode, status


def main() -> int:
    backend_python = default_backend_python()
    preprocess_python = default_preprocess_python()
    npm = npm_command()
    suites: list[tuple[str, list[str] | None, Path]] = [
        (
            "backend-pytest",
            [str(backend_python), "-m", "pytest", "-q"] if backend_python else None,
            BACKEND,
        ),
        (
            "preprocessing-unittest",
            [str(preprocess_python), "-m", "unittest", "discover", "-s", "preprocessing/tests", "-v"]
            if preprocess_python
            else None,
            ROOT,
        ),
        ("frontend-test", [npm, "test"] if npm else None, FRONTEND),
        ("frontend-build", [npm, "run", "build"] if npm else None, FRONTEND),
    ]
    results = [run_suite(name, command, cwd) for name, command, cwd in suites]
    print("\n=== Unified test summary ===")
    for name, code, status in results:
        print(f"{name}: {status}")
    failed = [name for name, code, _ in results if code != 0]
    if failed:
        print("Failed suites: " + ", ".join(failed))
        return 1
    print("All suites passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
