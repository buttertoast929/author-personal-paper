"""R4.1B-2A formal-candidate migration planning and guarded apply.

This is deliberately separate from the R4.1B-1 rehearsal-only path. A target
must carry a local ``candidate-identity.json`` for a formal candidate, match an
explicit allowed target directory, be stopped, contain one owner-registered
admin and zero archive business rows. A plan binds source/allowlist/manifest,
program fingerprint, target identity/database/admin. Applying requires the
exact plan id; any change invalidates the plan. The current formal Alpha path
is never an acceptable target.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

from app.db.schema import CURRENT_SCHEMA_REVISION
from app.services.legacy_selective_migration import (
    ALLOWLIST_SCHEMA,
    FILE_COLUMNS,
    LEGACY_REVISION_NAMESPACE,
    PAGE_COLUMNS,
    SOURCE_REVISION,
    TEXT_COLUMNS,
    Selection,
    SelectiveMigrationError,
    _connect_ro,
    _count,
    _insert,
    _is_reparse,
    _json_write,
    _revision,
    _safe_summary,
    load_allowlist,
    sha256_file,
    validate_source,
)
from app.services.legacy_time import parse_legacy_time, sqlite_utc_text

IDENTITY_SCHEMA = "r4b1b2a-candidate-environment-v1"
PLAN_SCHEMA = "r4b1b2a-candidate-migration-plan-v1"
STATE_SCHEMA = "r4b1b2a-candidate-migration-state-v1"
CANDIDATE_MAPPING_SCHEMA = "r4b1b2a-candidate-mapping-v1"
PREFLIGHT_SCHEMA = "r4b1b2a-candidate-preflight-v1"
TOOL_VERSION = "r4b1b2a-candidate-v1"
IDENTITY_NAME = "candidate-identity.json"
STATE_NAME = ".r41b2a-candidate-migration-state.json"
MAPPING_NAME = "candidate-migration-mapping.private.json"
ALLOWED_INIT_TABLES = {
    "alembic_version",
    "users",
    "user_sessions",
    "audit_logs",
    "discovery_settings",
}
PROGRAM_GLOBS = (
    "backend/app",
    "backend/alembic",
    "backend/alembic.ini",
    "backend/requirements.lock",
    "scripts",
    "local_ops",
    "frontend/dist",
    "VERSION.json",
)


class CandidateMigrationError(SelectiveMigrationError):
    """Candidate tool refusal with a safe, non-content-bearing message."""


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _same_path(left: Path, right: Path) -> bool:
    return os.path.normcase(str(left.resolve(strict=False))) == os.path.normcase(
        str(right.resolve(strict=False))
    )


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve(strict=False).relative_to(parent.resolve(strict=False))
        return True
    except ValueError:
        return False


def compute_program_fingerprint(release_root: Path) -> str:
    """Hash candidate application code/assets, excluding venv/build caches."""
    root = release_root.resolve(strict=True)
    digest = hashlib.sha256()
    files: list[Path] = []
    for entry in PROGRAM_GLOBS:
        path = root / entry
        if not path.exists():
            raise CandidateMigrationError("候选发布目录缺少程序指纹所需文件：" + entry)
        if path.is_file():
            files.append(path)
        else:
            files.extend(
                item
                for item in path.rglob("*")
                if item.is_file()
                and "__pycache__" not in item.parts
                and item.suffix not in {".pyc", ".pyo"}
            )
    for path in sorted(
        set(files), key=lambda item: item.relative_to(root).as_posix().casefold()
    ):
        relative = path.relative_to(root).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(4, "big") + relative)
        digest.update(bytes.fromhex(sha256_file(path)))
    return digest.hexdigest()


def operations_tool_fingerprint() -> str:
    """Bind a plan to the exact local operations tool code that made it."""
    import app.services.legacy_selective_migration as legacy_module
    import app.services.legacy_time as time_module

    sources = [
        ("candidate_migration.py", Path(sys.modules[__name__].__file__)),
        ("legacy_selective_migration.py", Path(legacy_module.__file__)),
        ("legacy_time.py", Path(time_module.__file__)),
    ]
    digest = hashlib.sha256()
    for name, path in sources:
        digest.update(name.encode() + b"\0" + bytes.fromhex(sha256_file(path)))
    return digest.hexdigest()


def _load_identity(
    target_dir: Path, allowed_target_dir: Path, formal_runtime_dir: Path
) -> tuple[dict[str, Any], Path]:
    if not target_dir.is_dir():
        raise CandidateMigrationError("候选目标目录不存在")
    target = target_dir.resolve(strict=True)
    if not allowed_target_dir.is_dir():
        raise CandidateMigrationError("明确允许的候选目标目录不存在")
    allowed = allowed_target_dir.resolve(strict=True)
    formal = formal_runtime_dir.resolve(strict=False)
    if not _same_path(target, allowed):
        raise CandidateMigrationError("候选目标不等于明确允许的候选目录；拒绝")
    if _same_path(target, formal) or _is_within(target, formal):
        raise CandidateMigrationError("当前正式 Alpha 目录或其后代不能作为候选迁移目标")
    if target.name.casefold() == "alpha" and target.parent.name.casefold() == "runtime":
        raise CandidateMigrationError("Runtime/Alpha 标准正式路径不能作为候选迁移目标")
    for path in (
        target,
        target / "data",
        target / "data" / "echo-mechanism.db",
        target / "data" / "archive_files",
        target / IDENTITY_NAME,
    ):
        if _is_reparse(path):
            raise CandidateMigrationError("候选目标含链接/目录联接重解析点；拒绝")
    identity_path = target / IDENTITY_NAME
    if not identity_path.is_file():
        raise CandidateMigrationError("候选目标缺少 candidate-identity.json 环境标识")
    try:
        identity = json.loads(identity_path.read_text(encoding="utf-8"))
    except Exception as error:
        raise CandidateMigrationError("候选环境标识不可读/损坏") from error
    if (
        identity.get("schema") != IDENTITY_SCHEMA
        or identity.get("environment_kind") != "formal_candidate"
    ):
        raise CandidateMigrationError(
            "目标不是已标识的正式候选环境；当前正式环境/演练环境/未知环境一律拒绝"
        )
    try:
        uuid.UUID(str(identity["candidate_id"]))
        expected_db = (target / "data" / "echo-mechanism.db").resolve()
        expected_archive = (target / "data" / "archive_files").resolve()
        if not _same_path(Path(identity["database_path"]), expected_db):
            raise CandidateMigrationError("候选标识中的数据库路径不一致")
        if not _same_path(Path(identity["archive_dir"]), expected_archive):
            raise CandidateMigrationError("候选标识中的图片目录路径不一致")
        if not _same_path(Path(identity["allowed_target_dir"]), target):
            raise CandidateMigrationError("候选标识中的允许目标目录不一致")
        release_root = Path(identity["release_root"]).resolve(strict=True)
        fingerprint = compute_program_fingerprint(release_root)
        if fingerprint != identity.get("program_fingerprint"):
            raise CandidateMigrationError(
                "候选程序文件指纹与发布标识不符；需重新生成计划/重新部署"
            )
        release = identity["release"]
        for key in ("version", "commit", "tree", "manifest_sha256"):
            if not isinstance(release.get(key), str) or not release[key]:
                raise CandidateMigrationError("候选标识缺少发布版本字段")
        release_manifest = Path(identity["release_manifest_path"]).resolve(strict=True)
        if (
            not _is_within(release_manifest, release_root)
            or sha256_file(release_manifest) != release["manifest_sha256"]
        ):
            raise CandidateMigrationError("候选发布清单与标识中的SHA不一致")
    except CandidateMigrationError:
        raise
    except Exception as error:
        raise CandidateMigrationError("候选环境标识字段不完整") from error
    return identity, identity_path


def _component_snapshot(
    target_dir: Path, allowed_target_dir: Path, formal_runtime_dir: Path
) -> dict[str, Any]:
    identity, identity_path = _load_identity(
        target_dir, allowed_target_dir, formal_runtime_dir
    )
    target = target_dir.resolve(strict=True)
    db = target / "data" / "echo-mechanism.db"
    archive = target / "data" / "archive_files"
    state_file = Path(
        identity.get("state_file", str(target / "run" / "alpha_state.json"))
    )
    blockers: list[str] = []
    if not _is_within(state_file, target):
        raise CandidateMigrationError("候选标识中的运行状态路径不在目标内")
    if state_file.exists():
        blockers.append("candidate_service_must_be_stopped_first")
    if not db.is_file() or not archive.is_dir():
        raise CandidateMigrationError("候选数据库或档案目录不存在")
    if any(archive.rglob("*")):
        blockers.append("candidate_archive_directory_not_empty")
    conn = _connect_ro(db)
    try:
        if _revision(conn) != CURRENT_SCHEMA_REVISION:
            raise CandidateMigrationError("候选数据库 schema 不是当前0012")
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise CandidateMigrationError("候选数据库 integrity_check 失败")
        if conn.execute("PRAGMA foreign_key_check").fetchall():
            blockers.append("candidate_foreign_key_violations_present")
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        ]
        counts = {name: _count(conn, name) for name in sorted(tables)}
        for name, count in counts.items():
            if name not in ALLOWED_INIT_TABLES and count:
                blockers.append("unexpected_business_rows:" + name)
        if counts.get("discovery_settings", 0) > 1:
            blockers.append("unexpected_discovery_settings_rows")
        users = conn.execute("SELECT id, role, is_active FROM users").fetchall()
        admin_id: str | None = None
        if len(users) == 0:
            blockers.append("owner_admin_not_registered")
        elif (
            len(users) != 1 or users[0]["role"] != "admin" or not users[0]["is_active"]
        ):
            blockers.append("expected_exactly_one_owner_registered_active_admin")
        else:
            admin_id = str(users[0]["id"])
            if counts.get("user_sessions", 0):
                session_users = {
                    str(row[0])
                    for row in conn.execute(
                        "SELECT DISTINCT user_id FROM user_sessions"
                    )
                }
                if session_users - {admin_id}:
                    blockers.append("unexpected_user_session_owner")
    finally:
        conn.close()
    return {
        "candidate_id": str(identity["candidate_id"]),
        "runtime_id": str(identity.get("runtime_id", "")),
        "application_name": str(identity.get("application_name", "")),
        "target_dir": str(target),
        "allowed_target_dir": str(allowed_target_dir.resolve(strict=True)),
        "identity_sha256": sha256_file(identity_path),
        "database_sha256": sha256_file(db),
        "schema_revision": CURRENT_SCHEMA_REVISION,
        "admin_user_id": admin_id,
        "counts": counts,
        "archive_physical_files": len([p for p in archive.rglob("*") if p.is_file()]),
        "release": dict(identity["release"]),
        "program_fingerprint": identity["program_fingerprint"],
        "release_root": str(Path(identity["release_root"]).resolve()),
        "blockers": blockers,
    }


def _load_source_manifest(
    path: Path, allowlist: dict[str, Any], source_db: Path
) -> tuple[dict[str, Any], str]:
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except Exception as error:
        raise CandidateMigrationError("来源备份清单不可读") from error
    if manifest.get("backup_database_sha256") != allowlist["source_database_sha256"]:
        raise CandidateMigrationError("来源清单的数据库SHA与白名单不一致")
    if int(manifest.get("backup_database_bytes", -1)) != source_db.stat().st_size:
        raise CandidateMigrationError("来源清单的数据库字节数与只读源副本不一致")
    return manifest, sha256_file(path)


def _excluded_counts(source_db: Path, selection: Selection) -> dict[str, int]:
    migrated = {
        "archive_sources": 1,
        "archive_pages": len(selection.pages),
        "archive_files": len(selection.files),
        "archive_text_versions": len(selection.texts),
    }
    conn = _connect_ro(source_db)
    try:
        names = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name <> 'alembic_version'"
            )
        ]
        result: dict[str, int] = {}
        for name in sorted(names):
            excluded = _count(conn, name) - migrated.get(name, 0)
            if excluded > 0:
                result[name] = excluded
        return result
    finally:
        conn.close()


def preflight_candidate(
    source_db: Path,
    source_archive_dir: Path,
    allowlist_path: Path,
    source_manifest_path: Path,
    target_dir: Path,
    allowed_target_dir: Path,
    formal_runtime_dir: Path,
    *,
    source_label: str,
) -> dict[str, Any]:
    allowlist = load_allowlist(allowlist_path)
    selection = validate_source(source_db, source_archive_dir, allowlist)
    _manifest, manifest_sha = _load_source_manifest(
        source_manifest_path, allowlist, source_db
    )
    snapshot = _component_snapshot(target_dir, allowed_target_dir, formal_runtime_dir)
    summary = _safe_summary(selection)
    return {
        "schema": PREFLIGHT_SCHEMA,
        "status": "ready" if not snapshot["blockers"] else "blocked",
        "blockers": snapshot["blockers"],
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "source": {
            "label": source_label,
            "database_sha256": allowlist["source_database_sha256"],
            "manifest_sha256": manifest_sha,
            "allowlist_sha256": sha256_file(allowlist_path),
            "allowlist_schema": ALLOWLIST_SCHEMA,
            "allowlist_label": allowlist.get("label"),
            "source_revision": SOURCE_REVISION,
            "summary": summary,
            "excluded_counts": _excluded_counts(source_db, selection),
        },
        "candidate": snapshot,
        "program": {
            "tool_version": TOOL_VERSION,
            "operations_tool_sha256": operations_tool_fingerprint(),
            "release": snapshot["release"],
            "program_fingerprint": snapshot["program_fingerprint"],
        },
    }


def _core_from_preflight(
    preflight: dict[str, Any],
    *,
    target_dir: Path,
    allowed_target_dir: Path,
    source_db: Path,
    source_archive_dir: Path,
    allowlist_path: Path,
    source_manifest_path: Path,
    formal_runtime_dir: Path,
) -> dict[str, Any]:
    snap = preflight["candidate"]
    return {
        "environment_kind": "formal_candidate",
        "source": {
            "label": preflight["source"]["label"],
            "database_path": str(source_db.resolve(strict=True)),
            "archive_dir_path": str(source_archive_dir.resolve(strict=True)),
            "allowlist_path": str(allowlist_path.resolve(strict=True)),
            "manifest_path": str(source_manifest_path.resolve(strict=True)),
            "database_sha256": preflight["source"]["database_sha256"],
            "manifest_sha256": preflight["source"]["manifest_sha256"],
            "allowlist_sha256": preflight["source"]["allowlist_sha256"],
            "allowlist_label": preflight["source"]["allowlist_label"],
            "source_revision": preflight["source"]["source_revision"],
            "selection_summary": preflight["source"]["summary"],
            "excluded_counts": preflight["source"]["excluded_counts"],
        },
        "target": {
            "target_dir": snap["target_dir"],
            "allowed_target_dir": str(allowed_target_dir.resolve(strict=True)),
            "formal_runtime_dir": str(formal_runtime_dir.resolve(strict=False)),
            "candidate_id": snap["candidate_id"],
            "runtime_id": snap["runtime_id"],
            "application_name": snap["application_name"],
            "identity_sha256": snap["identity_sha256"],
            "database_sha256": snap["database_sha256"],
            "schema_revision": snap["schema_revision"],
            "admin_user_id": snap["admin_user_id"],
            "admin_count": 1,
            "counts_before": snap["counts"],
            "archive_physical_files_before": snap["archive_physical_files"],
        },
        "program": {
            "tool_version": TOOL_VERSION,
            "operations_tool_sha256": preflight["program"]["operations_tool_sha256"],
            "release": snap["release"],
            "program_fingerprint": snap["program_fingerprint"],
            "release_root": snap["release_root"],
        },
    }


def _plan_id(core: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(core).encode("utf-8")).hexdigest()


def build_candidate_plan(
    source_db: Path,
    source_archive_dir: Path,
    allowlist_path: Path,
    source_manifest_path: Path,
    target_dir: Path,
    allowed_target_dir: Path,
    formal_runtime_dir: Path,
    *,
    source_label: str,
) -> dict[str, Any]:
    preflight = preflight_candidate(
        source_db,
        source_archive_dir,
        allowlist_path,
        source_manifest_path,
        target_dir,
        allowed_target_dir,
        formal_runtime_dir,
        source_label=source_label,
    )
    if preflight["status"] != "ready":
        raise CandidateMigrationError(
            "候选目标尚未就绪，未生成可执行迁移计划：" + ",".join(preflight["blockers"])
        )
    core = _core_from_preflight(
        preflight,
        target_dir=target_dir,
        allowed_target_dir=allowed_target_dir,
        source_db=source_db,
        source_archive_dir=source_archive_dir,
        allowlist_path=allowlist_path,
        source_manifest_path=source_manifest_path,
        formal_runtime_dir=formal_runtime_dir,
    )
    return {
        "schema": PLAN_SCHEMA,
        "plan_id": _plan_id(core),
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "note": "local private execution plan; actual apply requires exact plan_id confirmation and unchanged snapshot",
        "core": core,
    }


def _recompute_plan_core(
    plan: dict[str, Any],
    *,
    target_dir: Path,
    allowed_target_dir: Path,
    formal_runtime_dir: Path,
) -> dict[str, Any]:
    core = plan["core"]
    source = core["source"]
    preflight = preflight_candidate(
        Path(source["database_path"]),
        Path(source["archive_dir_path"]),
        Path(source["allowlist_path"]),
        Path(source["manifest_path"]),
        target_dir,
        allowed_target_dir,
        formal_runtime_dir,
        source_label=source["label"],
    )
    if preflight["status"] != "ready":
        raise CandidateMigrationError(
            "当前候选目标不再就绪，计划失效：" + ",".join(preflight["blockers"])
        )
    fresh = _core_from_preflight(
        preflight,
        target_dir=target_dir,
        allowed_target_dir=allowed_target_dir,
        source_db=Path(source["database_path"]),
        source_archive_dir=Path(source["archive_dir_path"]),
        allowlist_path=Path(source["allowlist_path"]),
        source_manifest_path=Path(source["manifest_path"]),
        formal_runtime_dir=formal_runtime_dir,
    )
    if fresh != core:
        raise CandidateMigrationError(
            "源/白名单/清单/程序版本/目标/管理员/目标数据库与计划不一致；必须重新生成计划并重新确认"
        )
    return fresh


def _candidate_file_path(target_dir: Path, identity: dict[str, Any], role: str) -> Path:
    if role == "state":
        return Path(
            identity.get("state_file", str(target_dir / "run" / "alpha_state.json"))
        )
    if role == "db":
        return Path(identity["database_path"])
    if role == "archive":
        return Path(identity["archive_dir"])
    raise CandidateMigrationError("未知候选路径角色")


def apply_candidate_plan(
    plan_path: Path,
    confirmation: str,
    *,
    target_dir: Path,
    allowed_target_dir: Path,
    formal_runtime_dir: Path,
) -> dict[str, Any]:
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
    except Exception as error:
        raise CandidateMigrationError("迁移计划不可读") from error
    if plan.get("schema") != PLAN_SCHEMA or "core" not in plan:
        raise CandidateMigrationError("不是候选迁移计划")
    if not confirmation or plan.get("plan_id") != confirmation:
        raise CandidateMigrationError("计划确认标识不匹配；拒绝执行")
    if plan.get("plan_id") != _plan_id(plan["core"]):
        raise CandidateMigrationError("计划内容摘要不匹配；计划被修改或损坏")
    core = _recompute_plan_core(
        plan,
        target_dir=target_dir,
        allowed_target_dir=allowed_target_dir,
        formal_runtime_dir=formal_runtime_dir,
    )
    target = target_dir.resolve(strict=True)
    state_path = target / STATE_NAME
    if state_path.exists():
        raise CandidateMigrationError("候选目标已有迁移状态；拒绝重复写入")
    identity, _ = _load_identity(target, allowed_target_dir, formal_runtime_dir)
    db = _candidate_file_path(target, identity, "db")
    archive = _candidate_file_path(target, identity, "archive")
    source = core["source"]
    allowlist = load_allowlist(Path(source["allowlist_path"]))
    selection = validate_source(
        Path(source["database_path"]), Path(source["archive_dir_path"]), allowlist
    )
    admin_id = core["target"]["admin_user_id"]
    if not admin_id:
        raise CandidateMigrationError("计划缺少目标管理员内部标识")
    now = datetime.now(UTC)
    now_text = sqlite_utc_text(now)
    state = {
        "schema": STATE_SCHEMA,
        "status": "in_progress",
        "plan_id": plan["plan_id"],
        "started_at": now.isoformat(),
        "importer_user_id": admin_id,
    }
    _json_write(state_path, state)
    staging = target / "data" / (".r41b2a-staging-" + uuid.uuid4().hex)
    conn: sqlite3.Connection | None = None
    moved = False
    committed = False
    try:
        staging.mkdir()
        source_archive = Path(source["archive_dir_path"])
        for file_row in selection.files:
            rel = PurePosixPath(file_row["storage_key"])
            destination = staging.joinpath(*rel.parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_archive.joinpath(*rel.parts), destination)
            if sha256_file(destination) != file_row[
                "sha256"
            ] or destination.stat().st_size != int(file_row["size_bytes"]):
                raise CandidateMigrationError("复制后的附件校验失败")
        mapping_pages = []
        source_row = selection.source
        source_time = parse_legacy_time(source_row["created_at"])
        conn = sqlite3.connect(db, timeout=30, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")
        _insert(
            conn,
            "archive_sources",
            {
                "id": str(source_row["id"]),
                "operator_user_id": None,
                "manifest_name": source_row["manifest_name"],
                "manifest_sha256": source_row["manifest_sha256"],
                "manifest_version": source_row["manifest_version"],
                "manifest_path": None,
                "input_dir": None,
                "output_dir": None,
                "ocr_data_dir": None,
                "manifest_pages": source_row["manifest_pages"],
                "imported_pages": source_row["imported_pages"],
                "duplicate_pages": source_row["duplicate_pages"],
                "failed_pages": source_row["failed_pages"],
                "created_at": sqlite_utc_text(source_time.utc),
                "record_origin": "legacy_import",
                "legacy_operator_ref": selection.operator_ref,
                "imported_at": now_text,
                "imported_by_user_id": admin_id,
            },
        )
        for page in selection.pages:
            _insert(conn, "archive_pages", {c: page[c] for c in PAGE_COLUMNS})
        for file_row in selection.files:
            _insert(conn, "archive_files", {c: file_row[c] for c in FILE_COLUMNS})
        for text_row in selection.texts:
            tid = str(text_row["id"])
            page_id = str(text_row["archive_page_id"])
            parsed = parse_legacy_time(text_row["created_at"])
            _insert(
                conn, "archive_text_versions", {c: text_row[c] for c in TEXT_COLUMNS}
            )
            revision_id = uuid.uuid5(
                LEGACY_REVISION_NAMESPACE, f"archive_text_versions:{tid}"
            ).hex
            _insert(
                conn,
                "archive_proofread_revisions",
                {
                    "id": revision_id,
                    "archive_page_id": page_id,
                    "version_no": 1,
                    "status": "submitted",
                    "text": text_row["text"],
                    "notes": "从旧系统 archive_text_versions 选择性导入的历史人工校对；旧页校对状态为 done；旧系统未提供独立的正式提交时间，迁移不冒充历史提交。",
                    "uncertain_marks": "[]",
                    "created_by_user_id": None,
                    "created_at": sqlite_utc_text(parsed.utc),
                    "submitted_at": None,
                    "restored_from_revision_id": None,
                    "source_ocr_run_id": None,
                    "record_origin": "legacy_import",
                    "legacy_source_table": "archive_text_versions",
                    "legacy_source_id": tid,
                    "legacy_original_status": "done",
                    "legacy_operator_ref": selection.operator_ref,
                    "legacy_recorded_at_raw": parsed.raw,
                    "imported_at": now_text,
                    "imported_by_user_id": admin_id,
                },
            )
            mapping_pages.append(
                {
                    "source_page_uuid": page_id,
                    "target_page_uuid": page_id,
                    "legacy_text_version_uuid": tid,
                    "new_revision_uuid": revision_id,
                    "source_file_count": sum(
                        1
                        for f in selection.files
                        if str(f["archive_page_id"]) == page_id
                    ),
                }
            )
        archive.rmdir()
        staging.rename(archive)
        moved = True
        conn.execute("COMMIT")
        committed = True
        conn.close()
        conn = None
        _json_write(
            target / MAPPING_NAME,
            {
                "schema": CANDIDATE_MAPPING_SCHEMA,
                "plan_id": plan["plan_id"],
                "note": "private local candidate mapping; IDs only, no text/image content",
                "imported_at": now_text,
                "imported_by_user_id": admin_id,
                "legacy_operator_ref": selection.operator_ref,
                "page_mappings": mapping_pages,
            },
        )
        state.update(
            {"status": "completed", "completed_at": datetime.now(UTC).isoformat()}
        )
        _json_write(state_path, state)
        verification = verify_candidate_plan(
            plan_path,
            target_dir=target_dir,
            allowed_target_dir=allowed_target_dir,
            formal_runtime_dir=formal_runtime_dir,
        )
        state["verification"] = verification
        _json_write(state_path, state)
        return verification
    except Exception as error:
        if conn is not None:
            try:
                conn.rollback()
            except sqlite3.Error:
                pass
            try:
                conn.close()
            except sqlite3.Error:
                pass
        if not committed and moved and archive.exists():
            shutil.rmtree(archive, ignore_errors=True)
            archive.mkdir(exist_ok=True)
        shutil.rmtree(staging, ignore_errors=True)
        if state_path.exists():
            state.update(
                {
                    "status": "failed",
                    "failed_at": datetime.now(UTC).isoformat(),
                    "error_type": type(error).__name__,
                }
            )
            _json_write(state_path, state)
        if isinstance(error, CandidateMigrationError):
            raise
        raise CandidateMigrationError(
            "候选迁移失败并回滚数据库；目标标记失败，保留现场，不得自动重试"
        ) from error


def verify_candidate_plan(
    plan_path: Path,
    *,
    target_dir: Path,
    allowed_target_dir: Path,
    formal_runtime_dir: Path,
) -> dict[str, Any]:
    """Verify a completed candidate target against the confirmed plan."""
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
    except Exception as error:
        raise CandidateMigrationError("迁移计划不可读") from error
    if plan.get("schema") != PLAN_SCHEMA or plan.get("plan_id") != _plan_id(
        plan["core"]
    ):
        raise CandidateMigrationError("候选计划摘要不匹配")
    core = plan["core"]
    target = target_dir.resolve(strict=True)
    state_path = target / STATE_NAME
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except Exception as error:
        raise CandidateMigrationError(
            "候选目标没有completed状态；不得宣称迁移成功"
        ) from error
    if (
        state.get("schema") != STATE_SCHEMA
        or state.get("status") != "completed"
        or state.get("plan_id") != plan["plan_id"]
    ):
        raise CandidateMigrationError("候选迁移状态不是completed或与计划不一致")
    source = core["source"]
    allowlist = load_allowlist(Path(source["allowlist_path"]))
    selection = validate_source(
        Path(source["database_path"]), Path(source["archive_dir_path"]), allowlist
    )
    identity, _ = _load_identity(target, allowed_target_dir, formal_runtime_dir)
    db = Path(identity["database_path"])
    archive = Path(identity["archive_dir"])
    conn = _connect_ro(db)
    try:
        if _revision(conn) != CURRENT_SCHEMA_REVISION:
            raise CandidateMigrationError("候选目标schema发生变化")
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fk = len(conn.execute("PRAGMA foreign_key_check").fetchall())
        if integrity != "ok" or fk:
            raise CandidateMigrationError("候选目标完整性/外键检查失败")
        counts = {
            "pages": _count(conn, "archive_pages"),
            "sources": _count(conn, "archive_sources"),
            "files": _count(conn, "archive_files"),
            "manual_text_versions": _count(conn, "archive_text_versions"),
            "proofread_revisions": _count(conn, "archive_proofread_revisions"),
            "ocr_runs": _count(conn, "archive_ocr_runs"),
            "entries": _count(conn, "archive_entries"),
            "reviews": _count(conn, "archive_reviews"),
            "archive_authorizations": _count(conn, "archive_authorizations"),
            "archive_entry_origin_links": _count(conn, "archive_entry_origin_links"),
            "collections": _count(conn, "archive_collections"),
            "origins": _count(conn, "origins"),
            "echoes": _count(conn, "echoes"),
            "users": _count(conn, "users"),
            "archive_import_failures": _count(conn, "archive_import_failures"),
            "membership_invitations": _count(conn, "membership_invitations"),
        }
        expected = {
            "pages": len(selection.pages),
            "sources": 1,
            "files": len(selection.files),
            "manual_text_versions": len(selection.texts),
            "proofread_revisions": len(selection.texts),
            "ocr_runs": 0,
            "entries": 0,
            "reviews": 0,
            "archive_authorizations": 0,
            "archive_entry_origin_links": 0,
            "collections": 0,
            "origins": 0,
            "echoes": 0,
            "users": 1,
            "archive_import_failures": 0,
            "membership_invitations": 0,
        }
        if counts != expected:
            raise CandidateMigrationError("候选目标计数与白名单计划不一致")
        admin = conn.execute("SELECT id, role, is_active FROM users").fetchone()
        if (
            admin is None
            or admin["role"] != "admin"
            or not admin["is_active"]
            or str(admin["id"]) != core["target"]["admin_user_id"]
        ):
            raise CandidateMigrationError("候选目标管理员内部标识与计划不一致")
        target_source = conn.execute("SELECT * FROM archive_sources").fetchone()
        if (
            str(target_source["id"]) != allowlist["source_record_id"]
            or target_source["operator_user_id"] is not None
            or target_source["record_origin"] != "legacy_import"
            or target_source["legacy_operator_ref"] != selection.operator_ref
            or str(target_source["imported_by_user_id"]) != str(admin["id"])
            or not target_source["imported_at"]
        ):
            raise CandidateMigrationError("候选来源历史导入语义不完整")
        if any(
            target_source[field] is not None
            for field in ("manifest_path", "input_dir", "output_dir", "ocr_data_dir")
        ):
            raise CandidateMigrationError("候选目标不应复制旧外部绝对路径")
        for table, cols, selected in (
            ("archive_pages", PAGE_COLUMNS, selection.pages),
            ("archive_files", FILE_COLUMNS, selection.files),
            ("archive_text_versions", TEXT_COLUMNS, selection.texts),
        ):
            ids = [str(r["id"]) for r in selected]
            placeholders = ",".join("?" for _ in ids)
            got = {
                str(r["id"]): dict(r)
                for r in conn.execute(
                    f'SELECT * FROM "{table}" WHERE id IN ({placeholders})', ids
                )
            }
            if len(got) != len(selected):
                raise CandidateMigrationError(f"{table} 计数/标识不一致")
            for old in selected:
                now_row = got.get(str(old["id"]))
                if now_row is None or any(now_row[c] != old[c] for c in cols):
                    raise CandidateMigrationError(f"{table} 未逐字段原样保留")
        revs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM archive_proofread_revisions ORDER BY archive_page_id"
            )
        ]
        if len(revs) != len(selection.texts):
            raise CandidateMigrationError("历史校对版本数量不一致")
        rev_by_page = {str(r["archive_page_id"]): r for r in revs}
        exact_text = exact_time = raw_time = 0
        for text_row in selection.texts:
            tid = str(text_row["id"])
            page_id = str(text_row["archive_page_id"])
            rev = rev_by_page.get(page_id)
            if rev is None or str(rev["legacy_source_id"]) != tid:
                raise CandidateMigrationError("历史校对来源关联缺失")
            if rev["text"] != text_row["text"]:
                raise CandidateMigrationError("人工文本不逐字符一致")
            exact_text += 1
            parsed = parse_legacy_time(text_row["created_at"])
            if parse_legacy_time(rev["created_at"]).utc != parsed.utc:
                raise CandidateMigrationError("历史created_at未保持")
            exact_time += 1
            if rev["legacy_recorded_at_raw"] != parsed.raw:
                raise CandidateMigrationError("历史原始时间未保持")
            raw_time += 1
            if (
                rev["status"] != "submitted"
                or rev["submitted_at"] is not None
                or rev["record_origin"] != "legacy_import"
                or rev["created_by_user_id"] is not None
                or rev["legacy_source_table"] != "archive_text_versions"
                or rev["legacy_original_status"] != "done"
                or rev["legacy_operator_ref"] != selection.operator_ref
                or str(rev["imported_by_user_id"]) != str(admin["id"])
                or rev["imported_at"] is None
                or rev["restored_from_revision_id"] is not None
                or rev["source_ocr_run_id"] is not None
            ):
                raise CandidateMigrationError("历史校对版本来源/时间/执行人语义不一致")
        expected_paths = {
            PurePosixPath(f["storage_key"]).as_posix() for f in selection.files
        }
        actual_paths = {
            p.relative_to(archive).as_posix() for p in archive.rglob("*") if p.is_file()
        }
        if actual_paths != expected_paths:
            raise CandidateMigrationError("候选附件缺失或存在孤立文件")
        for file_row in selection.files:
            p = archive.joinpath(*PurePosixPath(file_row["storage_key"]).parts)
            if (
                p.stat().st_size != int(file_row["size_bytes"])
                or sha256_file(p) != file_row["sha256"]
            ):
                raise CandidateMigrationError("候选图片大小/SHA不一致")
        bad_private = conn.execute(
            "SELECT count(*) FROM archive_pages WHERE proofread_status<>'done' OR review_status<>'pending' "
            "OR authorization_status<>'missing' OR visibility<>'private'"
        ).fetchone()[0]
        if bad_private:
            raise CandidateMigrationError("候选页未保持done/pending/missing/private")
        target_ids = {
            str(row[0]) for row in conn.execute("SELECT id FROM archive_pages")
        }
        if target_ids != selection.page_ids:
            raise CandidateMigrationError("候选页面集合超出白名单或丢失")
        return {
            "schema": "r4b1b2a-candidate-verify-v1",
            "plan_id": plan["plan_id"],
            "target_revision": CURRENT_SCHEMA_REVISION,
            "source_revision": SOURCE_REVISION,
            "integrity": "ok",
            "foreign_key_violations": 0,
            "counts": counts,
            "files_by_role": {
                role: sum(1 for f in selection.files if f["role"] == role)
                for role in ("original", "page", "region")
            },
            "image_hash_matches": len(selection.files),
            "missing_files": 0,
            "orphan_files": 0,
            "manual_text_exact_matches": exact_text,
            "historical_created_at_preserved": exact_time,
            "legacy_recorded_at_raw_preserved": raw_time,
            "historical_submitted_at_fabricated": 0,
            "legacy_provenance_rows": len(revs),
            "legacy_original_done_preserved": all(
                r["legacy_original_status"] == "done" for r in revs
            ),
            "legacy_operator_ref_present": True,
            "owner_admin_only_user": True,
            "old_accounts_or_sessions_copied": 0,
            "page_private_pending_missing_preserved": True,
            "old_fiction_or_unselected_pages_in_target": 0,
            "target_admin_matches_confirmed_plan": True,
            "target_db_sha256": sha256_file(db),
            "target_page_ids_only_in_private_mapping": True,
        }
    finally:
        conn.close()
