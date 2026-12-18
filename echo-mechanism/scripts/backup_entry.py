"""Windows 备份入口：选择项目虚拟环境并显示中文提示。"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
VENV_PYTHON = ROOT / "backend" / ".venv" / "Scripts" / "python.exe"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    print()
    print("=" * 50)
    print("  回声机制 · 备份本地数据库与档案图片")
    print("=" * 50)
    print()
    if not VENV_PYTHON.exists():
        print("[错误] 还没有安装后端环境，无法备份。")
        print("请先运行 scripts\\setup_windows.bat 完成安装并创建数据库。")
        return 1
    result = subprocess.run(
        [
            str(VENV_PYTHON),
            str(SCRIPT_DIR / "backup_database.py"),
            str(ROOT / "backups"),
        ],
        check=False,
    )
    if result.returncode != 0:
        return result.returncode
    print()
    print("备份只读取数据，不会改动正在使用的内容。")
    print("若有档案图片，会在数据库备份旁另存同时间戳的 -archive_files 目录。")
    print("恢复时数据库备份与图片目录必须一起复制；步骤见 docs\\09-部署教程.md。")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
