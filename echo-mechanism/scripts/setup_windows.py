"""Windows 安装流程的中文实现。

批处理入口只保留 ASCII 命令，避免 cmd.exe 在中文代码页下解析 UTF-8 文本时错位。
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
ENV_FILE = ROOT / ".env"
ENV_EXAMPLE = ROOT / ".env.example"

import check_versions


def run(
    command: list[str | Path],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
) -> int:
    child_env = os.environ.copy() if env is None else dict(env)
    child_env.setdefault("PYTHONUTF8", "1")
    return subprocess.run(
        [str(part) for part in command],
        cwd=str(cwd) if cwd is not None else None,
        env=child_env,
        check=False,
    ).returncode


def sqlalchemy_imports(venv_python: Path) -> bool:
    result = subprocess.run(
        [str(venv_python), "-c", "import sqlalchemy"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def fail_detail(message: str) -> int:
    print(message)
    return 1


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    print()
    print("=" * 50)
    print("  回声机制 · Windows 安装与初始化")
    print("=" * 50)
    print(f"项目目录：{ROOT}")
    print("所有依赖都安装在本项目的独立文件夹内，不会修改系统 PATH。")
    print()

    print(f"[正常] Python：{platform.python_version()}")
    if check_versions.main() != 0:
        return fail_detail(
            "[未完成] 请先解决上面的环境问题，再重新运行 scripts\\setup_windows.bat。"
        )

    if ENV_FILE.exists():
        print("[保留] 已存在 .env，不会覆盖你的配置。")
    else:
        try:
            shutil.copyfile(ENV_EXAMPLE, ENV_FILE)
        except OSError as error:
            return fail_detail(
                f"[错误] 无法创建 .env：{error}。请确认项目目录可写，或手动将 .env.example 复制为 .env。"
            )
        print("[创建] 已根据 .env.example 创建本地 .env 配置文件。")

    try:
        (ROOT / "data").mkdir(exist_ok=True)
        (ROOT / "backups").mkdir(exist_ok=True)
    except OSError as error:
        return fail_detail(f"[错误] 无法创建设备/备份目录：{error}。")

    venv_dir = BACKEND / ".venv"
    venv_python = venv_dir / "Scripts" / "python.exe"
    if venv_python.exists():
        pass
    elif venv_dir.exists():
        return fail_detail(
            f"[错误] 检测到不完整的虚拟环境文件夹：{venv_dir}\n"
            "为保护你的文件，脚本不会自动删除它。请先将其重命名备份，再重新运行本脚本。"
        )
    else:
        print()
        print("[1/4] 正在创建独立的 Python 虚拟环境……")
        if (
            run([sys.executable, "-m", "venv", venv_dir]) != 0
            or not venv_python.exists()
        ):
            return fail_detail(
                "[错误] 无法创建 Python 虚拟环境。请检查磁盘空间和目录写入权限。"
            )

    print()
    print("[2/4] 正在安装后端依赖……")
    print("首次下载可能需要几分钟，请保持网络连接并耐心等待。")
    pip_result = run(
        [
            venv_python,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--no-input",
            "--no-cache-dir",
            "--no-deps",
            "--use-deprecated=legacy-resolver",
            "--upgrade",
            "pip==26.3.1",
        ]
    )
    if pip_result != 0:
        return fail_detail(
            "[错误] 后端依赖安装失败（pip 升级未成功）。请检查网络，稍后重新运行本脚本；已有文件不会被删除。"
        )
    if (
        run(
            [
                venv_python,
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "--no-input",
                "--requirement",
                BACKEND / "requirements.lock",
            ]
        )
        != 0
    ):
        return fail_detail(
            "[错误] 后端依赖安装失败。请检查网络，稍后重新运行本脚本；已有文件不会被删除。"
        )

    if not sqlalchemy_imports(venv_python):
        print("[提示] Windows 的应用控制策略阻止了 SQLAlchemy 的预编译扩展。")
        print("正在自动改用 SQLAlchemy 官方纯 Python 安装模式，功能不变，仅运行稍慢……")
        fallback_env = os.environ.copy()
        fallback_env["DISABLE_SQLALCHEMY_CEXT"] = "1"
        fallback_result = run(
            [
                venv_python,
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "--no-input",
                "--no-cache-dir",
                "--force-reinstall",
                "--no-deps",
                "--no-binary",
                "SQLAlchemy",
                "SQLAlchemy==2.1.10",
            ],
            env=fallback_env,
        )
        if fallback_result != 0 or not sqlalchemy_imports(venv_python):
            return fail_detail(
                "[错误] 后端依赖安装失败。请检查网络，稍后重新运行本脚本；已有文件不会被删除。"
            )

    print()
    print("[3/4] 正在执行数据库迁移。已有数据库不会被删除或重建……")
    if run([venv_python, "-m", "alembic", "upgrade", "head"], cwd=BACKEND) != 0:
        return fail_detail(
            "[错误] 数据库迁移失败。请查看上方 Alembic 的提示；不要手动删除数据库，先保留现场。"
        )

    print()
    print("[4/4] 正在安装前端依赖……")
    comspec = os.environ.get("COMSPEC", "cmd.exe")
    if (
        run([comspec, "/d", "/c", "npm", "ci", "--no-audit", "--no-fund"], cwd=FRONTEND)
        != 0
    ):
        return fail_detail("[错误] 前端依赖安装失败。请检查网络，稍后重新运行本脚本。")

    print()
    print("=" * 50)
    print("  [完成] 安装和数据库初始化均已成功！")
    print("=" * 50)
    print("下一步：运行 scripts\\start_windows.bat 启动回声机制。")
    print("启动后浏览器会打开 http://127.0.0.1:5173")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
