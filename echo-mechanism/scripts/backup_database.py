"""用 SQLite 在线备份 API 创建一致性备份，并校验备份完整性。

只支持项目当前使用的 SQLite。PostgreSQL 正式部署请使用 pg_dump。
"""

from __future__ import annotations

import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
BACKEND_ROOT = ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy.engine import make_url


def _next_destination(backup_dir: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    destination = backup_dir / f"echo-mechanism-{stamp}.db"
    counter = 2
    while destination.exists():
        destination = backup_dir / f"echo-mechanism-{stamp}-{counter}.db"
        counter += 1
    return destination


def sqlite_path_from_url(database_url: str) -> Path:
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite":
        raise ValueError(
            "backup.bat 当前只支持本地 SQLite；PostgreSQL 请按部署教程使用 pg_dump。"
        )
    if not url.database or url.database == ":memory:":
        raise ValueError("内存数据库无法用此脚本备份。")
    database_path = Path(url.database)
    if not database_path.is_absolute():
        database_path = (BACKEND_ROOT / database_path).resolve()
    return database_path


def backup_sqlite(database_url: str, backup_dir: Path) -> Path:
    source_path = sqlite_path_from_url(database_url)
    if not source_path.exists():
        raise FileNotFoundError(
            f"没有找到数据库文件：{source_path}。请先运行 setup_windows.bat 或 start_windows.bat。"
        )
    backup_dir.mkdir(parents=True, exist_ok=True)
    destination = _next_destination(backup_dir)

    try:
        with (
            closing(
                sqlite3.connect(f"{source_path.as_uri()}?mode=ro", uri=True, timeout=15)
            ) as source,
            closing(sqlite3.connect(destination)) as target,
        ):
            source.backup(target)
            integrity = target.execute("PRAGMA integrity_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise sqlite3.DatabaseError("备份文件未通过完整性校验")
            tables = target.execute(
                "SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name = 'origins'"
            ).fetchone()
            if not tables or tables[0] != 1:
                raise sqlite3.DatabaseError("备份中缺少预期的核心数据表")
    except Exception:
        if destination.exists():
            destination.unlink()
        raise
    return destination


def main() -> int:
    from app.core.config import get_settings

    backup_dir = ROOT / "backups"
    if len(sys.argv) >= 2:
        backup_dir = Path(sys.argv[1])
    try:
        settings = get_settings()
        destination = backup_sqlite(settings.database_url, backup_dir)
    except Exception as error:  # noqa: BLE001 - 命令行入口把备份异常转成中文提示和非零退出码
        print(f"[错误] 备份未完成：{error}", file=sys.stderr)
        return 1
    size_kib = destination.stat().st_size / 1024
    print("[完成] 备份已保存并通过完整性校验。")
    print(f"备份文件：{destination}")
    print(f"文件大小：{size_kib:.1f} KiB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
