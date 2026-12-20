"""R4.1B-2A fictional-candidate tests for the formal-candidate migration tool."""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alembic import command
from app.core.config import Settings
from app.main import create_app
from app.services.candidate_migration import (
    IDENTITY_SCHEMA,
    CandidateMigrationError,
    apply_candidate_plan,
    build_candidate_plan,
    compute_program_fingerprint,
    preflight_candidate,
    verify_candidate_plan,
)
from app.services.demo_environment_guard import (
    DEMO_APPLICATION_ID,
    DEMO_USER_VERSION,
    denial_for_legacy_command,
    inspect_demo_database,
    reset_denial,
)
from tests.api_helpers import register_account
from tests.conftest import alembic_config
from tests.test_legacy_selective_migration import _build_fictional_source


def _url(path: Path) -> str:
    return "sqlite:///" + path.as_posix()


def _write_minimal_release(root: Path) -> str:
    for relative in (
        "backend/app/main.py",
        "backend/alembic/env.py",
        "backend/alembic.ini",
        "backend/requirements.lock",
        "scripts/placeholder.py",
        "local_ops/alpha_control.py",
        "frontend/dist/index.html",
        "VERSION.json",
    ):
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            "fictional release artifact " + relative + "\n", encoding="utf-8"
        )
    return compute_program_fingerprint(root)


def _new_candidate(tmp_path: Path, *, register: bool = True) -> dict:
    base = tmp_path / "candidate"
    data = base / "data"
    archive = data / "archive_files"
    (base / "run").mkdir(parents=True)
    archive.mkdir(parents=True)
    db = data / "echo-mechanism.db"
    command.upgrade(alembic_config(_url(db)), "head")
    release_root = tmp_path / "candidate-release"
    fingerprint = _write_minimal_release(release_root)
    release_manifest = release_root / "RELEASE-R4.1B-2A.json"
    release_manifest.write_text(
        json.dumps({"schema": "unit-release", "commit": "a" * 40}), encoding="utf-8"
    )
    identity = {
        "schema": IDENTITY_SCHEMA,
        "environment_kind": "formal_candidate",
        "candidate_id": str(uuid.uuid4()),
        "runtime_id": "unit-candidate-" + uuid.uuid4().hex[:8],
        "application_name": "回声机制 · 虚构候选测试",
        "allowed_target_dir": base.as_posix(),
        "database_path": db.as_posix(),
        "archive_dir": archive.as_posix(),
        "state_file": (base / "run" / "alpha_state.json").as_posix(),
        "release_root": release_root.as_posix(),
        "program_fingerprint": fingerprint,
        "release_manifest_path": release_manifest.as_posix(),
        "release": {
            "version": "unit-r4.1b2a",
            "commit": "a" * 40,
            "tree": "b" * 40,
            "manifest_sha256": hashlib.sha256(
                release_manifest.read_bytes()
            ).hexdigest(),
        },
    }
    (base / "candidate-identity.json").write_text(
        json.dumps(identity), encoding="utf-8"
    )
    if register:
        settings = Settings(
            environment="test",
            database_url=_url(db),
            archive_storage_dir=str(archive),
            cors_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
        )
        with TestClient(create_app(settings)) as client:
            registered = register_account(client, "CandidateOwner")
            assert registered.user["role"] == "admin"
    return {
        "base": base,
        "db": db,
        "archive": archive,
        "identity": identity,
        "release_root": release_root,
    }


def _manifest(tmp_path: Path, allowlist: dict, source_db: Path) -> Path:
    path = tmp_path / "source-backup-manifest.json"
    path.write_text(
        json.dumps(
            {
                "backup_database_sha256": allowlist["source_database_sha256"],
                "backup_database_bytes": source_db.stat().st_size,
            }
        ),
        encoding="utf-8",
    )
    return path


def _args(
    tmp_path: Path,
    candidate: dict,
    source: tuple[Path, Path, dict, dict],
    manifest: Path,
):
    source_db, source_archive, allowlist, _ = source
    allowlist_path = tmp_path / "allowlist.private.json"
    allowlist_path.write_text(json.dumps(allowlist), encoding="utf-8")
    return {
        "source_db": source_db,
        "source_archive_dir": source_archive,
        "allowlist_path": allowlist_path,
        "source_manifest_path": manifest,
        "target_dir": candidate["base"],
        "allowed_target_dir": candidate["base"],
        "formal_runtime_dir": tmp_path / "Runtime" / "Alpha",
        "source_label": "unit-fictional-source",
    }


def _plan(tmp_path: Path, args: dict) -> tuple[dict, Path]:
    plan = build_candidate_plan(**args)
    plan_path = tmp_path / "candidate-plan.private.json"
    plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    return plan, plan_path


def test_candidate_requires_owner_admin_then_binds_exact_plan(tmp_path: Path) -> None:
    source = _build_fictional_source(tmp_path)
    source_db, _, allowlist, expected = source
    manifest = _manifest(tmp_path, allowlist, source_db)
    candidate = _new_candidate(tmp_path, register=False)
    args = _args(tmp_path, candidate, source, manifest)
    before = preflight_candidate(**args)
    assert before["status"] == "blocked"
    assert "owner_admin_not_registered" in before["blockers"]
    assert before["candidate"]["schema_revision"] == "0012_archive_legacy_provenance"
    assert before["candidate"]["counts"]["users"] == 0
    with pytest.raises(CandidateMigrationError, match="尚未就绪"):
        build_candidate_plan(**args)
    # The owner-registration flow in the fictional candidate creates exactly one admin.
    settings = Settings(
        environment="test",
        database_url=_url(candidate["db"]),
        archive_storage_dir=str(candidate["archive"]),
        cors_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    )
    with TestClient(create_app(settings)) as client:
        registered = register_account(client, "CandidateOwner")
        assert registered.user["role"] == "admin"
    with sqlite3.connect(candidate["db"]) as conn:
        admin_id = str(conn.execute("SELECT id FROM users").fetchone()[0])
    ready = preflight_candidate(**args)
    assert ready["status"] == "ready" and ready["blockers"] == []
    assert ready["candidate"]["admin_user_id"] == admin_id
    plan, plan_path = _plan(tmp_path, args)
    assert len(plan["plan_id"]) == 64
    assert plan["core"]["target"]["admin_user_id"] == admin_id
    assert plan["core"]["target"]["counts_before"]["users"] == 1
    assert plan["core"]["target"]["schema_revision"] == "0012_archive_legacy_provenance"
    assert plan["core"]["source"]["selection_summary"]["pages"] == 1
    assert plan["core"]["source"]["selection_summary"]["files"] == 3
    assert plan["core"]["source"]["selection_summary"]["manual_text_versions"] == 1
    assert plan["core"]["source"]["excluded_counts"]["archive_pages"] == 1
    assert plan["core"]["source"]["excluded_counts"]["archive_text_versions"] == 2
    assert plan["core"]["source"]["excluded_counts"]["users"] == 1
    assert plan["core"]["target"]["archive_physical_files_before"] == 0
    # Wrong confirmation, changed confirmation and a plan core modified after issue are refused.
    with pytest.raises(CandidateMigrationError):
        apply_candidate_plan(
            plan_path,
            "0" * 64,
            target_dir=candidate["base"],
            allowed_target_dir=candidate["base"],
            formal_runtime_dir=args["formal_runtime_dir"],
        )
    tampered = json.loads(plan_path.read_text(encoding="utf-8"))
    tampered["core"]["target"]["admin_user_id"] = str(uuid.uuid4().hex)
    tampered_path = tmp_path / "tampered-plan.json"
    tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
    with pytest.raises(CandidateMigrationError, match="摘要"):
        apply_candidate_plan(
            tampered_path,
            plan["plan_id"],
            target_dir=candidate["base"],
            allowed_target_dir=candidate["base"],
            formal_runtime_dir=args["formal_runtime_dir"],
        )
    # Any DB change after planning (even a header pragma) invalidates the plan.
    original_db_bytes = candidate["db"].read_bytes()
    with sqlite3.connect(candidate["db"]) as conn:
        conn.execute("PRAGMA user_version=7")
    with pytest.raises(CandidateMigrationError, match="不一致|管理员|失效"):
        apply_candidate_plan(
            plan_path,
            plan["plan_id"],
            target_dir=candidate["base"],
            allowed_target_dir=candidate["base"],
            formal_runtime_dir=args["formal_runtime_dir"],
        )
    candidate["db"].write_bytes(original_db_bytes)
    # Apply exact frozen plan to the fictional candidate; verify and reject repeat.
    result = apply_candidate_plan(
        plan_path,
        plan["plan_id"],
        target_dir=candidate["base"],
        allowed_target_dir=candidate["base"],
        formal_runtime_dir=args["formal_runtime_dir"],
    )
    assert result["manual_text_exact_matches"] == 1
    assert result["historical_created_at_preserved"] == 1
    assert result["legacy_recorded_at_raw_preserved"] == 1
    assert result["historical_submitted_at_fabricated"] == 0
    assert result["image_hash_matches"] == 3 and result["files_by_role"] == {
        "original": 1,
        "page": 1,
        "region": 1,
    }
    assert result["target_admin_matches_confirmed_plan"] is True
    assert result["old_accounts_or_sessions_copied"] == 0
    assert result["page_private_pending_missing_preserved"] is True
    assert result["target_page_ids_only_in_private_mapping"] is True
    with sqlite3.connect(candidate["db"]) as conn:
        rev = conn.execute("SELECT * FROM archive_proofread_revisions").fetchone()
        conn.row_factory = sqlite3.Row
        rev = conn.execute("SELECT * FROM archive_proofread_revisions").fetchone()
        assert rev["submitted_at"] is None and rev["created_by_user_id"] is None
        assert rev["record_origin"] == "legacy_import"
        assert str(rev["imported_by_user_id"]) == admin_id
        assert rev["text"] == expected["manual_text"]
    before = _logical_snapshot(candidate["db"])
    with pytest.raises(CandidateMigrationError):
        apply_candidate_plan(
            plan_path,
            plan["plan_id"],
            target_dir=candidate["base"],
            allowed_target_dir=candidate["base"],
            formal_runtime_dir=args["formal_runtime_dir"],
        )
    assert _logical_snapshot(candidate["db"]) == before
    # Anonymous read of the fictional migrated page is denied; DB verification remains private.
    with TestClient(create_app(settings)) as client:
        page_uuid = str(uuid.UUID(hex=expected["page_allowed"]))
        denied = client.get(f"/api/v1/admin/archive/pages/{page_uuid}/proofreading")
        assert denied.status_code in {401, 403}
    verified = verify_candidate_plan(
        plan_path,
        target_dir=candidate["base"],
        allowed_target_dir=candidate["base"],
        formal_runtime_dir=args["formal_runtime_dir"],
    )
    assert verified["target_db_sha256"] == result["target_db_sha256"]


def _logical_snapshot(db: Path) -> dict[str, str]:
    conn = sqlite3.connect(f"file:{db.resolve().as_posix()}?mode=ro", uri=True)
    try:
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        return {
            name: hashlib.sha256(
                repr(
                    conn.execute(f'SELECT * FROM "{name}" ORDER BY rowid').fetchall()
                ).encode()
            ).hexdigest()
            for name in tables
        }
    finally:
        conn.close()


def test_candidate_program_change_and_wrong_target_are_rejected(tmp_path: Path) -> None:
    source = _build_fictional_source(tmp_path)
    source_db, _, allowlist, _ = source
    manifest = _manifest(tmp_path, allowlist, source_db)
    candidate = _new_candidate(tmp_path)
    args = _args(tmp_path, candidate, source, manifest)
    assert preflight_candidate(**args)["status"] == "ready"
    # Allowed-target-directory mismatch is refused before any plan/apply.
    wrong = dict(args, allowed_target_dir=tmp_path / "other")
    with pytest.raises(CandidateMigrationError, match="候选目标目录|不存在"):
        preflight_candidate(**wrong)
    # Changing candidate application code invalidates its declared program fingerprint.
    main_py = candidate["release_root"] / "backend" / "app" / "main.py"
    main_py.write_text(
        main_py.read_text(encoding="utf-8") + "# changed\n", encoding="utf-8"
    )
    with pytest.raises(CandidateMigrationError, match="指纹"):
        preflight_candidate(**args)


def test_fictional_candidate_backup_restore_preserves_rows_and_images(
    tmp_path: Path,
) -> None:
    source = _build_fictional_source(tmp_path)
    source_db, _, allowlist, _ = source
    manifest = _manifest(tmp_path, allowlist, source_db)
    candidate = _new_candidate(tmp_path)
    args = _args(tmp_path, candidate, source, manifest)
    plan, plan_path = _plan(tmp_path, args)
    apply_candidate_plan(
        plan_path,
        plan["plan_id"],
        target_dir=candidate["base"],
        allowed_target_dir=candidate["base"],
        formal_runtime_dir=args["formal_runtime_dir"],
    )
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from scripts.backup_database import create_backup

    backup = create_backup(
        _url(candidate["db"]), tmp_path / "candidate-backup", candidate["archive"]
    )
    assert backup.database.is_file() and backup.archive_files is not None
    assert len([p for p in backup.archive_files.rglob("*") if p.is_file()]) == 3
    before = _logical_snapshot(candidate["db"])
    restored = tmp_path / "restored"
    (restored / "data").mkdir(parents=True)
    shutil.copy2(backup.database, restored / "data" / "echo-mechanism.db")
    shutil.copytree(backup.archive_files, restored / "data" / "archive_files")
    assert _logical_snapshot(restored / "data" / "echo-mechanism.db") == before


def _demo_db(
    path: Path, *, marker: bool = True, page_ids: list[str] | None = None
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.execute(
            "CREATE TABLE demo_environment_metadata (schema_version TEXT NOT NULL, purpose TEXT NOT NULL, fixture_id TEXT NOT NULL)"
        )
        conn.execute("CREATE TABLE archive_pages (page_id TEXT NOT NULL)")
        conn.execute("CREATE TABLE users (username TEXT NOT NULL)")
        conn.execute("CREATE TABLE archive_sources (manifest_sha256 TEXT NOT NULL)")
        conn.execute(
            "INSERT INTO demo_environment_metadata VALUES (?,?,?)",
            (
                "r4b1b2a-demo-environment-v1",
                "wjds-pure-fiction-demo",
                "unit-fiction-demo",
            ),
        )
        for page_id in page_ids or ["WJDS-P01", "WJDS-P02"]:
            conn.execute("INSERT INTO archive_pages VALUES (?)", (page_id,))
        conn.execute("INSERT INTO users VALUES ('wjds_admin')")
        conn.execute("INSERT INTO users VALUES ('wjds_guest')")
        conn.execute("INSERT INTO archive_sources VALUES (?)", ("9" * 64,))
        conn.commit()
        if marker:
            conn.execute(f"PRAGMA application_id={DEMO_APPLICATION_ID}")
            conn.execute(f"PRAGMA user_version={DEMO_USER_VERSION}")
    finally:
        conn.close()


def _demo_whitelist() -> dict:
    return {
        "schema": "r4b1b2a-pure-fiction-demo-whitelist-v1",
        "fixture_id": "unit-fiction-demo",
        "page_ids": ["WJDS-P01", "WJDS-P02"],
        "usernames": ["wjds_admin", "wjds_guest"],
        "source_manifest_sha256": ["9" * 64],
    }


def test_demo_guard_requires_db_marker_whitelist_and_defaults_to_deny(
    tmp_path: Path,
) -> None:
    runtime = tmp_path / "runtime"
    for mode in ("a", "b"):
        _demo_db(runtime / mode / "data" / "echo-mechanism.db")
    whitelist = tmp_path / "whitelist.json"
    whitelist.write_text(json.dumps(_demo_whitelist()), encoding="utf-8")
    assert inspect_demo_database(
        runtime / "a" / "data" / "echo-mechanism.db", _demo_whitelist()
    )["verified"]
    assert reset_denial(runtime, ["a", "b"], whitelist) is None
    # Unknown/unmarked database is denied even if its directory is named "a".
    unmarked = tmp_path / "unmarked"
    _demo_db(unmarked, marker=False)
    verdict = inspect_demo_database(unmarked, _demo_whitelist())
    assert not verdict["verified"]
    assert "demo_environment_application_id_missing_or_wrong" in verdict["reasons"]
    assert inspect_demo_database(unmarked, None)["reasons"] == [
        "missing_or_invalid_pure_fiction_whitelist"
    ]
    # Missing whitelist denies reset before any confirmation/deletion.
    assert "缺少" in reset_denial(runtime, ["a"], None) or "缺少" in (
        reset_denial(runtime, ["a"], None) or ""
    )
    # One mismatched PageID makes the complete reset denied.
    _demo_db(
        tmp_path / "bad" / "data" / "echo-mechanism.db",
        page_ids=["WJDS-P01", "REAL-UNKNOWN"],
    )
    bad_runtime = tmp_path / "bad"
    denial = reset_denial(bad_runtime, ["a"], whitelist)
    assert denial and "白名单" in denial
    assert "已禁用" in (
        denial_for_legacy_command("start-a", None, runtime, whitelist) or ""
    )
    assert "已禁用" in (
        denial_for_legacy_command("create", None, runtime, whitelist) or ""
    )
    assert denial_for_legacy_command("start-b", "b", runtime, whitelist) is None
