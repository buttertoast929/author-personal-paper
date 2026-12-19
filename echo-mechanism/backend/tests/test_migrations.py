"""Alembic 迁移与模型一致性测试。"""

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
