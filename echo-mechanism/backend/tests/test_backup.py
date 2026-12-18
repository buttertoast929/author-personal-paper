"""SQLite 在线备份与独立目录恢复测试。"""

from __future__ import annotations

import shutil
import sqlite3
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT, Settings
from app.db.models import ArchiveFile, Origin, User
from app.db.session import create_db_engine
from app.services.archive_import import archive_file_path
from tests.api_helpers import register_account
from tests.archive_helpers import build_fictional_archive, import_payload
from tests.factories import new_user

SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from backup_database import backup_sqlite, create_backup, sqlite_path_from_url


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


def _import_fictional_archive(client: TestClient, tmp_path: Path) -> dict:
    fixture = build_fictional_archive(tmp_path, with_ocr=False)
    admin = register_account(client, "BackupAdmin")
    payload = import_payload(fixture)
    preview = admin.post("/api/v1/admin/archive/imports/preview", json=payload)
    assert preview.status_code == 200, preview.text
    preview_body = preview.json()
    response = admin.post(
        "/api/v1/admin/archive/imports",
        json={
            **payload,
            "expected_manifest_sha256": preview_body["manifest_sha256"],
            "expected_preview_token": preview_body["preview_token"],
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["imported_pages"] == 1
    return fixture


def test_complete_backup_restores_archive_files_in_independent_directory(
    client: TestClient, test_settings: Settings, tmp_path: Path
) -> None:
    """数据库备份 + 受保护图片目录一起恢复后，档案图片仍可按记录读取。"""

    _import_fictional_archive(client, tmp_path)
    backup_dir = tmp_path / "完整备份 目录"
    result = create_backup(
        test_settings.database_url,
        backup_dir,
        Path(test_settings.archive_storage_dir),
    )
    assert result.database.is_file()
    assert result.archive_files is not None
    assert result.archive_files.is_dir()
    assert (
        len([path for path in result.archive_files.rglob("*") if path.is_file()]) == 3
    )

    restore_root = tmp_path / "独立 恢复环境"
    restore_root.mkdir()
    restored_database = restore_root / "restored.db"
    shutil.copy2(result.database, restored_database)
    restored_archive_dir = restore_root / "archive_files"
    shutil.copytree(result.archive_files, restored_archive_dir)
    restored_url = f"sqlite:///{restored_database.as_posix()}"
    restored_engine = create_db_engine(restored_url)
    try:
        with Session(restored_engine) as restored_session:
            rows = restored_session.scalars(select(ArchiveFile)).all()
            assert len(rows) == 3
            for row in rows:
                path, file_row = archive_file_path(
                    restored_session, str(restored_archive_dir), row.id
                )
                assert path.is_file()
                assert file_row.sha256 == row.sha256
                assert path.read_bytes()
    finally:
        restored_engine.dispose()


def test_failed_archive_backup_does_not_leave_db_only_backup(
    client: TestClient, test_settings: Settings, tmp_path: Path
) -> None:
    _import_fictional_archive(client, tmp_path)
    storage_root = Path(test_settings.archive_storage_dir)
    first_image = next(path for path in storage_root.rglob("*") if path.is_file())
    first_image.unlink()
    backup_dir = tmp_path / "失败的完整备份"

    try:
        create_backup(test_settings.database_url, backup_dir, storage_root)
    except FileNotFoundError as error:
        assert "档案图片副本缺失" in str(error)
    else:
        raise AssertionError("缺失档案图片时备份不应成功")
    assert not list(backup_dir.glob("*.db"))
    assert not list(backup_dir.glob("*-archive_files*"))
    assert not list(backup_dir.glob(".archive-backup-*"))
