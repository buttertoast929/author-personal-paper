"""Alembic 迁移与模型一致性测试。"""

import uuid
from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text

from alembic import command
from app.db.base import Base
from app.db.schema import CURRENT_SCHEMA_REVISION
from app.db.session import create_db_engine
from tests.conftest import alembic_config

CORE_TABLES = {
    "users",
    "origins",
    "echoes",
    "attachments",
    "authorizations",
    "content_permissions",
    "membership_invitations",
    "moderation_records",
    "audit_logs",
    "user_sessions",
    "tags",
    "origin_tags",
    "user_topic_preferences",
    "origin_views",
    "discovery_settings",
    "archive_sources",
    "archive_pages",
    "archive_files",
    "archive_text_versions",
    "archive_import_failures",
    "archive_proofread_revisions",
    "archive_collections",
    "archive_collection_pages",
    "archive_entries",
    "archive_entry_sources",
    "archive_reviews",
    "archive_authorizations",
    "archive_authorization_events",
    "archive_entry_origin_links",
}


def test_single_head_matches_runtime_schema_revision() -> None:
    script = ScriptDirectory.from_config(alembic_config("sqlite:///:memory:"))
    assert script.get_heads() == [CURRENT_SCHEMA_REVISION]


def test_upgrade_creates_core_tables_and_is_idempotent(database_url: str) -> None:
    config = alembic_config(database_url)
    command.upgrade(config, "head")
    command.upgrade(config, "head")

    db_engine = create_db_engine(database_url)
    try:
        inspector = inspect(db_engine)
        assert CORE_TABLES <= set(inspector.get_table_names())
        with db_engine.connect() as connection:
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            assert revision == CURRENT_SCHEMA_REVISION
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
    finally:
        db_engine.dispose()


def test_migration_can_downgrade_then_upgrade_again(database_url: str) -> None:
    config = alembic_config(database_url)
    command.upgrade(config, "head")
    command.downgrade(config, "base")

    db_engine = create_db_engine(database_url)
    try:
        assert CORE_TABLES.isdisjoint(inspect(db_engine).get_table_names())
    finally:
        db_engine.dispose()

    command.upgrade(config, "head")
    db_engine = create_db_engine(database_url)
    try:
        assert CORE_TABLES <= set(inspect(db_engine).get_table_names())
    finally:
        db_engine.dispose()


def test_migrated_schema_matches_declarative_models(
    migrated_database_url: str,
) -> None:
    db_engine = create_db_engine(migrated_database_url)
    try:
        with db_engine.connect() as connection:
            context = MigrationContext.configure(
                connection,
                opts={"compare_type": True, "compare_server_default": False},
            )
            differences = compare_metadata(context, Base.metadata)
    finally:
        db_engine.dispose()

    assert differences == []


def test_chinese_and_space_database_path_is_usable(database_url: str) -> None:
    assert "中文 路径" in database_url
    command.upgrade(alembic_config(database_url), "head")
    assert Path(database_url.removeprefix("sqlite:///")).exists()


def test_upgrade_from_0005_backfills_existing_proofread_as_submitted_v1(
    database_url: str,
) -> None:
    """旧库已有校对文本不会丢：升级为第一条 submitted 修订，OCR 原文不变。"""

    config = alembic_config(database_url)
    command.upgrade(config, "0005_member_invitations")
    source_id = uuid.uuid4().hex
    page_id = uuid.uuid4().hex
    raw_id = uuid.uuid4().hex
    manual_id = uuid.uuid4().hex
    raw_text = "旧库 OCR 原文\n第二行。"
    manual_text = "旧库已有人工校对文本\n\n保留段落。"
    db_engine = create_db_engine(database_url)
    try:
        with db_engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO archive_sources "
                    "(id, operator_user_id, manifest_name, manifest_sha256, manifest_version, "
                    "manifest_pages, imported_pages, duplicate_pages, failed_pages) "
                    "VALUES (:id, NULL, 'legacy.json', :sha, '1.0', 1, 1, 0, 0)"
                ),
                {"id": source_id, "sha": "a" * 64},
            )
            connection.execute(
                text(
                    "INSERT INTO archive_pages "
                    "(id, source_id, page_id, content_fingerprint, source_file, processed_file, "
                    "page_type, region_source, proofread_status) "
                    "VALUES (:id, :source_id, '旧页_001', :fp, 'old.png', 'pages/old.png', "
                    "'text', 'automatic', 'done')"
                ),
                {"id": page_id, "source_id": source_id, "fp": "b" * 64},
            )
            connection.execute(
                text(
                    "INSERT INTO archive_text_versions (id, archive_page_id, kind, text) "
                    "VALUES (:id, :page_id, 'ocr_raw', :text)"
                ),
                {"id": raw_id, "page_id": page_id, "text": raw_text},
            )
            connection.execute(
                text(
                    "INSERT INTO archive_text_versions (id, archive_page_id, kind, text) "
                    "VALUES (:id, :page_id, 'manual_proofread', :text)"
                ),
                {"id": manual_id, "page_id": page_id, "text": manual_text},
            )
    finally:
        db_engine.dispose()

    command.upgrade(config, "head")
    db_engine = create_db_engine(database_url)
    try:
        with db_engine.connect() as connection:
            revisions = connection.execute(
                text(
                    "SELECT archive_page_id, version_no, status, text, uncertain_marks, "
                    "created_by_user_id, submitted_at FROM archive_proofread_revisions"
                )
            ).all()
            assert len(revisions) == 1
            revision = revisions[0]
            assert str(revision.archive_page_id) == page_id
            assert revision.version_no == 1
            assert revision.status == "submitted"
            assert revision.text == manual_text
            assert revision.created_by_user_id is None
            assert revision.submitted_at is not None
            raw_after = connection.execute(
                text(
                    "SELECT text FROM archive_text_versions "
                    "WHERE id = :id AND kind = 'ocr_raw'"
                ),
                {"id": raw_id},
            ).scalar_one()
            manual_after = connection.execute(
                text(
                    "SELECT text FROM archive_text_versions "
                    "WHERE id = :id AND kind = 'manual_proofread'"
                ),
                {"id": manual_id},
            ).scalar_one()
            assert raw_after == raw_text
            assert manual_after == manual_text
    finally:
        db_engine.dispose()
