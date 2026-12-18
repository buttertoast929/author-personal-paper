"""SQLite 在线备份与独立目录恢复测试。"""

from __future__ import annotations

import shutil
import sqlite3
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT
from app.db.models import Origin, User
from app.db.session import create_db_engine
from tests.factories import new_user

SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from backup_database import backup_sqlite, sqlite_path_from_url


def test_online_backup_restores_into_independent_test_database(
    migrated_database_url: str, tmp_path: Path
) -> None:
    source_engine = create_db_engine(migrated_database_url)
    try:
        with Session(source_engine) as session:
            author = new_user(session, "backup")
            origin = Origin(
                author_id=author.id,
                title="备份恢复测试",
                body="这是只用于备份测试的虚构正文。",
            )
            session.add(origin)
            session.commit()
            origin_id = origin.id

        # 备份时保持源引擎连接处于打开状态，模拟服务运行期间的备份。
        backup_dir = tmp_path / "备份 目录"
        backup_file = backup_sqlite(migrated_database_url, backup_dir)
        assert backup_file.is_file()
        assert backup_file.parent == backup_dir

        restore_dir = tmp_path / "独立 恢复环境"
        restore_dir.mkdir()
        restored_file = restore_dir / "restored.db"
        shutil.copy2(backup_file, restored_file)
        assert (
            restored_file.resolve()
            != sqlite_path_from_url(migrated_database_url).resolve()
        )

        restored_url = f"sqlite:///{restored_file.as_posix()}"
        restored_engine = create_db_engine(restored_url)
        try:
            with Session(restored_engine) as restored_session:
                restored_origin = restored_session.scalar(
                    select(Origin).where(Origin.id == origin_id)
                )
                assert restored_origin is not None
                assert restored_origin.title == "备份恢复测试"
                restored_author = restored_session.get(User, restored_origin.author_id)
                assert restored_author is not None
                assert restored_author.email == "backup@example.test"
        finally:
            restored_engine.dispose()

        with sqlite3.connect(backup_file) as connection:
            assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    finally:
        source_engine.dispose()


def test_backup_missing_database_returns_clear_error(tmp_path: Path) -> None:
    missing_url = f"sqlite:///{(tmp_path / '不存在.db').as_posix()}"
    try:
        backup_sqlite(missing_url, tmp_path / "backups")
    except FileNotFoundError as error:
        assert "请先运行 setup_windows.bat" in str(error)
    else:
        raise AssertionError("缺失的数据库不应被备份脚本悄悄创建")
