"""R4.1B-1 fictional-only tests for strict legacy times and selective import."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import Settings
from app.db.models import ArchivePage, ArchiveProofreadRevision, User
from app.db.session import create_db_engine
from app.main import create_app
from app.schemas.archive_proofreading import ArchiveProofreadContentRequest
from app.services.archive_proofreading import (
    get_proofreading_workspace,
    save_proofread_draft,
)
from app.services.legacy_selective_migration import (
    ALLOWLIST_SCHEMA,
    SelectiveMigrationError,
    init_rehearsal_root,
    migrate_rehearsal,
    plan_selection,
    verify_rehearsal,
)
from app.services.legacy_time import (
    LegacyTimeInvalidError,
    LegacyTimeMissingError,
    parse_legacy_time,
    sqlite_utc_text,
)
from tests.api_helpers import register_account
from tests.conftest import alembic_config


def _url(path: Path) -> str:
    return "sqlite:///" + path.as_posix()


def test_parse_legacy_string_preserves_microseconds_and_naive_sqlite_utc() -> None:
    raw = "2025-03-04 05:06:07.123456"
    parsed = parse_legacy_time(raw)
    assert parsed.utc == datetime(2025, 3, 4, 5, 6, 7, 123456, tzinfo=UTC)
    assert parsed.raw == raw
    assert parsed.had_microseconds
    assert parsed.assumed_naive_sqlite_utc
    assert not parsed.had_explicit_offset
    assert sqlite_utc_text(parsed.utc) == raw


def test_parse_legacy_offset_datetime_and_string() -> None:
    source = datetime(2025, 3, 4, 13, 6, 7, 654321, tzinfo=timezone(timedelta(hours=8)))
    from_object = parse_legacy_time(source)
    assert from_object.utc == datetime(2025, 3, 4, 5, 6, 7, 654321, tzinfo=UTC)
    assert from_object.had_explicit_offset
    assert from_object.source_kind == "datetime"
    from_string = parse_legacy_time("2025-03-04T13:06:07.654321+08:00")
    assert from_string.utc == from_object.utc
    assert from_string.had_explicit_offset
    assert not from_string.assumed_naive_sqlite_utc
    assert from_string.raw == "2025-03-04T13:06:07.654321+08:00"


def test_parse_naive_datetime_uses_documented_utc_convention() -> None:
    parsed = parse_legacy_time(datetime(2025, 1, 2, 3, 4, 5, 6))
    assert parsed.utc.tzinfo is UTC
    assert parsed.assumed_naive_sqlite_utc
    assert parsed.utc.microsecond == 6


@pytest.mark.parametrize("value", [None, "", "   "])
def test_parse_missing_time_never_uses_now(value: object) -> None:
    with pytest.raises(LegacyTimeMissingError):
        parse_legacy_time(value)


@pytest.mark.parametrize(
    "value",
    [
        "2025-03-04",
        "not-a-date",
        "2025-02-30 01:02:03",
        1712345678,
        True,
        "2025-01-01 25:00:00",
    ],
)
def test_parse_invalid_time_raises_no_fallback(value: object) -> None:
    with pytest.raises(LegacyTimeInvalidError):
        parse_legacy_time(value)


def _insert(conn: sqlite3.Connection, table: str, **values: object) -> None:
    cols = list(values)
    conn.execute(
        f'INSERT INTO "{table}" ('
        + ",".join(cols)
        + ") VALUES ("
        + ",".join("?" for _ in cols)
        + ")",
        [values[c] for c in cols],
    )


def _build_fictional_source(
    root: Path, *, bad_time: str | None = None
) -> tuple[Path, Path, dict, dict]:
    """Two-page old-schema fixture: one allowed page and one excluded old-fiction page."""
    directory = root / "fictional-source"
    archive = directory / "archive_files"
    archive.mkdir(parents=True)
    db = directory / "echo-mechanism.db"
    command.upgrade(alembic_config(_url(db)), "0004_archive_import")
    old_user = uuid.uuid4().hex
    source_allowed = uuid.uuid4().hex
    source_excluded = uuid.uuid4().hex
    page_allowed = uuid.uuid4().hex
    page_excluded = uuid.uuid4().hex
    created_source = "2025-01-02 03:04:05.000006"
    created_page = "2025-01-02 03:04:06.000007"
    legacy_time = bad_time if bad_time is not None else "2025-03-04 05:06:07.123456"
    manual_id = uuid.uuid4().hex
    excluded_manual_id = uuid.uuid4().hex
    excluded_raw_id = uuid.uuid4().hex
    manual_text = "  第一段保留前导空格。\n\n第二段： 保留  双空格、换行与标点！\n[批注] 虚构批注。\n"
    files_payload = [
        ("original", 1, "虚构扫描.png", b"fictional-original-scan-bytes"),
        ("page", 1, "pages/虚构扫描.png", b"fictional-processed-page-bytes"),
        ("region", 1, "regions/虚构扫描/region_01.png", b"fictional-region-bytes"),
    ]
    file_ids: list[str] = []
    with sqlite3.connect(db) as conn:
        _insert(
            conn,
            "users",
            id=old_user,
            email="legacy-owner@example.test",
            username="legacy_owner",
            display_name="虚构旧管理员",
            password_hash="fictional-unusable-hash",
            role="admin",
            timezone="Asia/Shanghai",
            is_active=1,
            created_at=created_source,
            updated_at=created_source,
        )
        for sid, sha, mname, pages, imported in (
            (source_allowed, "a" * 64, "fictional-allowed", 1, 1),
            (source_excluded, "b" * 64, "fictional-excluded", 1, 1),
        ):
            _insert(
                conn,
                "archive_sources",
                id=sid,
                operator_user_id=old_user,
                manifest_name=mname,
                manifest_sha256=sha,
                manifest_version="1.0",
                manifest_path="X:/fictional/private/source/manifest.json",
                input_dir="X:/fictional/private/source/original",
                output_dir="X:/fictional/private/output",
                ocr_data_dir="X:/fictional/private/source/ocr",
                manifest_pages=pages,
                imported_pages=imported,
                duplicate_pages=0,
                failed_pages=0,
                created_at=created_source,
            )
        for pid, sid, pageid, fingerprint, name in (
            (
                page_allowed,
                source_allowed,
                "FICTIONAL-ALLOWED",
                "c" * 64,
                "虚构扫描.png",
            ),
            (
                page_excluded,
                source_excluded,
                "FICTIONAL-EXCLUDED",
                "d" * 64,
                "虚构旧演示.png",
            ),
        ):
            _insert(
                conn,
                "archive_pages",
                id=pid,
                source_id=sid,
                page_id=pageid,
                content_fingerprint=fingerprint,
                source_file=name,
                processed_file=f"pages/{name}",
                page_type="text",
                region_source="automatic",
                proofread_status="done",
                review_status="pending",
                authorization_status="missing",
                visibility="private",
                upstream_ocr_status="pending",
                upstream_manual_review_status="pending",
                upstream_authorization_status="pending",
                upstream_auth_label="just-a-legacy-label",
                created_at=created_page,
                updated_at=created_page,
            )
        for role, ordinal, display_name, content in files_payload:
            sha = hashlib.sha256(content).hexdigest()
            key = f"{sha[:2]}/{sha}"
            path = archive / key[:2] / sha
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            fid = uuid.uuid4().hex
            file_ids.append(fid)
            _insert(
                conn,
                "archive_files",
                id=fid,
                archive_page_id=page_allowed,
                role=role,
                ordinal=ordinal,
                display_name=display_name,
                storage_key=key,
                sha256=sha,
                size_bytes=len(content),
                media_type="image/png",
                box_x=0,
                box_y=0,
                box_width=10,
                box_height=10,
                created_at=created_page,
            )
        _insert(
            conn,
            "archive_text_versions",
            id=manual_id,
            archive_page_id=page_allowed,
            kind="manual_proofread",
            text=manual_text,
            blocks=json.dumps([{"text": manual_text}], ensure_ascii=False),
            engine="legacy-test",
            created_at=legacy_time,
        )
        _insert(
            conn,
            "archive_text_versions",
            id=excluded_manual_id,
            archive_page_id=page_excluded,
            kind="manual_proofread",
            text="不应迁入的旧虚构校对。",
            created_at=legacy_time,
        )
        _insert(
            conn,
            "archive_text_versions",
            id=excluded_raw_id,
            archive_page_id=page_excluded,
            kind="ocr_raw",
            text="不应迁入的旧虚构OCR。",
            created_at=legacy_time,
        )
        conn.commit()
    allowlist = {
        "schema": ALLOWLIST_SCHEMA,
        "label": "unit-fictional-one-page",
        "source_revision": "0004_archive_import",
        "source_database_sha256": hashlib.sha256(db.read_bytes()).hexdigest(),
        "source_record_id": source_allowed,
        "page_ids": [page_allowed],
        "file_ids": file_ids,
        "manual_text_version_ids": [manual_id],
        "expected_counts": {
            "pages": 1,
            "files": 3,
            "original_files": 1,
            "page_files": 1,
            "region_files": 1,
            "manual_text_versions": 1,
            "excluded_page_count": 1,
        },
    }
    expected = {
        "manual_text": manual_text,
        "manual_id": manual_id,
        "legacy_time": legacy_time,
        "old_user": old_user,
        "source_allowed": source_allowed,
        "page_allowed": page_allowed,
        "excluded_page": page_excluded,
        "file_ids": file_ids,
    }
    return db, archive, allowlist, expected


def _new_rehearsal_target(root: Path, name: str = "target-001") -> tuple[Path, Path]:
    init_rehearsal_root(root)
    target = root / name
    data = target / "data"
    archive = data / "archive_files"
    archive.mkdir(parents=True)
    db = data / "echo-mechanism.db"
    command.upgrade(alembic_config(_url(db)), "head")
    settings = Settings(
        environment="test",
        database_url=_url(db),
        archive_storage_dir=str(archive),
        cors_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    )
    with TestClient(create_app(settings)) as client:
        registered = register_account(client, "LegacyNew")
        assert registered.user["role"] == "admin"
    return target, db


def _target_counts(db: Path) -> dict[str, int]:
    with sqlite3.connect(db) as conn:
        return {
            t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            for t in (
                "users",
                "archive_sources",
                "archive_pages",
                "archive_files",
                "archive_text_versions",
                "archive_proofread_revisions",
                "archive_ocr_runs",
                "origins",
                "echoes",
                "archive_import_failures",
            )
        }


def test_selective_migration_preserves_text_time_and_provenance(tmp_path: Path) -> None:
    root = tmp_path / "rehearsal root"
    source_db, source_archive, allowlist, expected = _build_fictional_source(tmp_path)
    target, target_db = _new_rehearsal_target(root)
    plan = plan_selection(source_db, source_archive, allowlist)
    assert (
        plan["pages"] == 1 and plan["files"] == 3 and plan["manual_text_versions"] == 1
    )
    result = migrate_rehearsal(root, target, source_db, source_archive, allowlist)
    assert result["manual_text_exact_matches"] == 1
    assert result["historical_created_at_preserved"] == 1
    assert result["legacy_provenance_rows"] == 1
    assert result["historical_submitted_at_fabricated"] == 0
    assert result["image_hash_matches"] == 3
    assert result["new_admin_is_only_user"] is True
    assert _target_counts(target_db) == {
        "users": 1,
        "archive_sources": 1,
        "archive_pages": 1,
        "archive_files": 3,
        "archive_text_versions": 1,
        "archive_proofread_revisions": 1,
        "archive_ocr_runs": 0,
        "origins": 0,
        "echoes": 0,
        "archive_import_failures": 0,
    }
    with sqlite3.connect(target_db) as conn:
        conn.row_factory = sqlite3.Row
        source = conn.execute("SELECT * FROM archive_sources").fetchone()
        assert source["id"] == expected["source_allowed"]
        assert source["operator_user_id"] is None
        assert source["record_origin"] == "legacy_import"
        assert source["legacy_operator_ref"] == expected["old_user"]
        assert source["manifest_path"] is None and source["input_dir"] is None
        assert source["imported_by_user_id"] is not None
        rev = conn.execute("SELECT * FROM archive_proofread_revisions").fetchone()
        assert rev["archive_page_id"] == expected["page_allowed"]
        assert rev["version_no"] == 1 and rev["status"] == "submitted"
        assert rev["text"] == expected["manual_text"]
        assert rev["created_at"] == expected["legacy_time"]
        assert rev["submitted_at"] is None
        assert rev["created_by_user_id"] is None
        assert rev["record_origin"] == "legacy_import"
        assert rev["legacy_source_table"] == "archive_text_versions"
        assert rev["legacy_source_id"] == expected["manual_id"]
        assert rev["legacy_original_status"] == "done"
        assert rev["legacy_operator_ref"] == expected["old_user"]
        assert rev["legacy_recorded_at_raw"] == expected["legacy_time"]
        assert rev["imported_by_user_id"] == source["imported_by_user_id"]
        assert rev["imported_at"] is not None
        assert rev["source_ocr_run_id"] is None
        assert (
            conn.execute(
                "SELECT count(*) FROM archive_pages WHERE id=?",
                (expected["excluded_page"],),
            ).fetchone()[0]
            == 0
        )
        assert (
            conn.execute(
                "SELECT count(*) FROM archive_text_versions WHERE id=?",
                (expected["manual_id"],),
            ).fetchone()[0]
            == 1
        )
        assert (
            conn.execute(
                "SELECT text FROM archive_text_versions WHERE id=?",
                (expected["manual_id"],),
            ).fetchone()[0]
            == expected["manual_text"]
        )
    # Re-running against a completed target must refuse and not add any row.
    before = _target_counts(target_db)
    with pytest.raises(SelectiveMigrationError):
        migrate_rehearsal(root, target, source_db, source_archive, allowlist)
    assert _target_counts(target_db) == before
    assert (
        verify_rehearsal(root, target, source_db, source_archive, allowlist)[
            "manual_text_exact_matches"
        ]
        == 1
    )


def test_existing_newer_revision_is_not_overwritten(tmp_path: Path) -> None:
    root = tmp_path / "rehearsal root"
    source_db, source_archive, allowlist, expected = _build_fictional_source(tmp_path)
    target, target_db = _new_rehearsal_target(root)
    migrate_rehearsal(root, target, source_db, source_archive, allowlist)
    engine = create_db_engine(_url(target_db))
    try:
        with Session(engine) as session:
            admin = session.scalars(select(User).where(User.role == "admin")).one()
            page = session.scalars(select(ArchivePage)).one()
            workspace = get_proofreading_workspace(session, page)
            assert workspace.official is not None
            assert workspace.official.record_origin == "legacy_import"
            assert workspace.official.submitted_at is None
            legacy_id = workspace.official.id
            assert workspace.official.created_at == datetime(
                2025, 3, 4, 5, 6, 7, 123456, tzinfo=UTC
            )
            legacy_orm = session.get(ArchiveProofreadRevision, legacy_id)
            assert legacy_orm is not None
            legacy_created_at_rawsqlite = legacy_orm.created_at
            saved = save_proofread_draft(
                session,
                page,
                ArchiveProofreadContentRequest(
                    text=expected["manual_text"] + "\n新草稿不覆写旧版。"
                ),
                expected_version_no=1,
                actor=admin,
            )
            assert saved.head_version_no == 2
            assert saved.official is not None and saved.official.id == legacy_id
            assert saved.official.record_origin == "legacy_import"
            assert saved.draft is not None and saved.draft.record_origin == "native"
            assert saved.draft.submitted_at is None
            legacy_after = session.get(ArchiveProofreadRevision, legacy_id)
            assert (
                legacy_after is not None
                and legacy_after.created_at == legacy_created_at_rawsqlite
            )
            assert legacy_after.text == expected["manual_text"]
    finally:
        engine.dispose()
    with sqlite3.connect(target_db) as conn:
        assert (
            conn.execute("SELECT count(*) FROM archive_proofread_revisions").fetchone()[
                0
            ]
            == 2
        )
        origins = dict(
            conn.execute(
                "SELECT record_origin,count(*) FROM archive_proofread_revisions GROUP BY record_origin"
            ).fetchall()
        )
        assert origins == {"legacy_import": 1, "native": 1}
    # A completed target is never migrated a second time or allowed to duplicate v1.
    with pytest.raises(SelectiveMigrationError):
        migrate_rehearsal(root, target, source_db, source_archive, allowlist)


def test_nonempty_target_without_state_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "rehearsal root"
    source_db, source_archive, allowlist, _ = _build_fictional_source(tmp_path)
    target, target_db = _new_rehearsal_target(root)
    migrate_rehearsal(root, target, source_db, source_archive, allowlist)
    copy_target = root / "target-with-existing-revisions"
    import shutil

    shutil.copytree(target, copy_target)
    (copy_target / ".r41b1-migration-state.json").unlink()
    before = _target_counts(target_db)
    with pytest.raises(SelectiveMigrationError):
        migrate_rehearsal(root, copy_target, source_db, source_archive, allowlist)
    assert _target_counts(copy_target / "data" / "echo-mechanism.db") == before


def test_invalid_or_missing_historical_time_aborts_before_writes(
    tmp_path: Path,
) -> None:
    for index, bad in enumerate(("not-a-time", "2025-03-04")):
        case_root = tmp_path / f"case-{index}"
        root = case_root / "rehearsal root"
        source_db, source_archive, allowlist, _ = _build_fictional_source(
            case_root, bad_time=bad
        )
        target, target_db = _new_rehearsal_target(root)
        before = _target_counts(target_db)
        with pytest.raises(SelectiveMigrationError, match="时间"):
            migrate_rehearsal(root, target, source_db, source_archive, allowlist)
        assert _target_counts(target_db) == before
        assert list((target / "data" / "archive_files").rglob("*")) == []
        assert not (target / ".r41b1-migration-state.json").exists()


def test_allowlist_is_required_for_selection_and_target_must_be_inside_marked_root(
    tmp_path: Path,
) -> None:
    source_db, source_archive, allowlist, _ = _build_fictional_source(tmp_path)
    target, _ = _new_rehearsal_target(tmp_path / "rehearsal root")
    broken = dict(allowlist)
    broken["page_ids"] = [allowlist["page_ids"][0], allowlist["page_ids"][0]]
    from app.services.legacy_selective_migration import load_allowlist

    path = tmp_path / "bad-allowlist.json"
    path.write_text(json.dumps(broken), encoding="utf-8")
    with pytest.raises(SelectiveMigrationError):
        load_allowlist(path)
    # A target outside the marked root is refused even if otherwise pristine.
    outside = tmp_path / "outside-target"
    import shutil

    shutil.copytree(target, outside)
    root_no_marker = tmp_path / "unmarked"
    root_no_marker.mkdir()
    moved = root_no_marker / "target"
    shutil.move(str(outside), moved)
    with pytest.raises(SelectiveMigrationError):
        migrate_rehearsal(root_no_marker, moved, source_db, source_archive, allowlist)
