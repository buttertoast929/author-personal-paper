"""Selective, rehearsal-only migration from a verified 0004 backup copy.

The tool never opens the source database for writing and only writes into a
target explicitly below a marked rehearsal root. It does not use the 0006
backfill: the old manual proofread is represented as a legacy-import record
with its original recorded time, old ``done`` status and old operator reference.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import stat
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

from app.db.schema import CURRENT_SCHEMA_REVISION
from app.services.legacy_time import (
    LegacyTimeError,
    ParsedLegacyTime,
    parse_legacy_time,
    sqlite_utc_text,
)

ALLOWLIST_SCHEMA = "r4b1-selective-allowlist-v1"
ROOT_MARKER_SCHEMA = "r4b1-rehearsal-root-v1"
STATE_SCHEMA = "r4b1-selective-migration-state-v1"
MAPPING_SCHEMA = "r4b1-source-target-map-v1"
VERIFY_SCHEMA = "r4b1-selective-verify-v1"
ROOT_MARKER = ".r41b1-rehearsal-root.json"
STATE_NAME = ".r41b1-migration-state.json"
MAPPING_NAME = "migration-mapping.private.json"
SOURCE_REVISION = "0004_archive_import"
LEGACY_REVISION_NAMESPACE = uuid.UUID("0d9d4b12-3d1f-4f35-980d-8ec8b8dd9b41")
PAGE_COLUMNS = (
    "id",
    "source_id",
    "page_id",
    "content_fingerprint",
    "source_file",
    "processed_file",
    "page_type",
    "classification_confidence",
    "classification_features",
    "region_source",
    "preprocess",
    "historical_time_precision",
    "historical_year",
    "historical_month",
    "historical_day",
    "proofread_status",
    "review_status",
    "authorization_status",
    "visibility",
    "upstream_ocr_status",
    "upstream_manual_review_status",
    "upstream_authorization_status",
    "upstream_auth_label",
    "created_at",
    "updated_at",
)
FILE_COLUMNS = (
    "id",
    "archive_page_id",
    "role",
    "ordinal",
    "display_name",
    "storage_key",
    "sha256",
    "size_bytes",
    "media_type",
    "box_x",
    "box_y",
    "box_width",
    "box_height",
    "created_at",
)
TEXT_COLUMNS = (
    "id",
    "archive_page_id",
    "kind",
    "text",
    "blocks",
    "engine",
    "external_status",
    "upstream_updated_at",
    "created_at",
)
EMPTY_TARGET_TABLES = (
    "archive_sources",
    "archive_pages",
    "archive_files",
    "archive_text_versions",
    "archive_proofread_revisions",
    "archive_ocr_runs",
    "archive_entries",
    "archive_entry_sources",
    "archive_collections",
    "archive_collection_pages",
    "archive_reviews",
    "archive_authorizations",
    "archive_authorization_events",
    "archive_entry_origin_links",
    "archive_import_failures",
    "membership_invitations",
    "origins",
    "echoes",
    "attachments",
)


class SelectiveMigrationError(RuntimeError):
    """Safe, non-content-bearing error message suitable for a terminal."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _json_write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    os.replace(temporary, path)


def _norm_uuid(value: object) -> str:
    try:
        return uuid.UUID(str(value)).hex
    except (ValueError, AttributeError, TypeError) as error:
        raise SelectiveMigrationError("allowlist 包含非 UUID 标识") from error


def _as_uuid(value: object) -> uuid.UUID:
    return uuid.UUID(str(value))


def _is_reparse(path: Path) -> bool:
    try:
        metadata = os.lstat(path)
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(metadata.st_mode) or bool(
        getattr(metadata, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    )


def _has_runtime_alpha_component(path: Path) -> bool:
    parts = [part.casefold() for part in path.parts]
    return any(
        parts[i] == "runtime" and parts[i + 1] == "alpha" for i in range(len(parts) - 1)
    )


def _assert_safe_path(root: Path, target: Path) -> None:
    root_abs = root.resolve()
    target_abs = target.resolve(strict=False)
    try:
        target_abs.relative_to(root_abs)
    except ValueError as error:
        raise SelectiveMigrationError(
            "目标路径不在已标记的演练根目录内；拒绝写入"
        ) from error
    common = Path(os.path.commonpath([str(root_abs), str(target_abs)]))
    if os.path.normcase(str(common)) != os.path.normcase(str(root_abs)):
        raise SelectiveMigrationError("常见路径检查失败：目标不在演练根目录内")
    if _has_runtime_alpha_component(target_abs) or _has_runtime_alpha_component(
        root_abs
    ):
        raise SelectiveMigrationError(
            "Runtime/Alpha 路径仅属于正式 Alpha；本工具拒绝把它当演练目标"
        )
    # No symlink/junction anywhere in the target path down from the root.
    cursor = target_abs
    while True:
        if _is_reparse(cursor):
            raise SelectiveMigrationError("演练目标或父级含链接/目录联接；拒绝写入")
        if cursor == root_abs:
            break
        if cursor.parent == cursor:
            raise SelectiveMigrationError("无法确认演练目标父级")
        cursor = cursor.parent
    if _is_reparse(root_abs):
        raise SelectiveMigrationError("演练根目录本身是链接/目录联接；拒绝写入")


def init_rehearsal_root(path: Path) -> dict[str, Any]:
    resolved = path.resolve(strict=False)
    if _has_runtime_alpha_component(resolved):
        raise SelectiveMigrationError("不能把正式 Runtime/Alpha 标记为演练根目录")
    marker = resolved / ROOT_MARKER
    if marker.exists():
        raise SelectiveMigrationError("该演练根目录已有标记；不覆盖")
    resolved.mkdir(parents=True, exist_ok=True)
    _json_write(
        marker,
        {
            "schema": ROOT_MARKER_SCHEMA,
            "purpose": "isolated-rehearsal-only",
            "created_at": datetime.now(UTC).isoformat(),
        },
    )
    return {"rehearsal_root_marked": True, "schema": ROOT_MARKER_SCHEMA}


def _require_rehearsal_marker(root: Path) -> None:
    marker = (root / ROOT_MARKER).resolve()
    if not marker.is_file():
        raise SelectiveMigrationError("目标根目录没有演练标记；拒绝任何写入")
    try:
        marker_value = json.loads(marker.read_text(encoding="utf-8"))
    except Exception as error:
        raise SelectiveMigrationError("演练根目录标记不可读/损坏；拒绝写入") from error
    if marker_value.get("schema") != ROOT_MARKER_SCHEMA:
        raise SelectiveMigrationError("演练根目录标记格式不正确；拒绝写入")


def _connect_ro(path: Path) -> sqlite3.Connection:
    if not path.is_file():
        raise SelectiveMigrationError("指定数据库不存在")
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=20)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn


def _revision(conn: sqlite3.Connection) -> str:
    try:
        return str(
            conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]
        )
    except (sqlite3.Error, TypeError) as error:
        raise SelectiveMigrationError("数据库缺少有效的 alembic_version") from error


def _count(conn: sqlite3.Connection, table: str) -> int:
    try:
        return int(conn.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0])
    except sqlite3.Error as error:
        raise SelectiveMigrationError(f"目标/来源缺少必要表 {table}") from error


def load_allowlist(path: Path) -> dict[str, Any]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception as error:
        raise SelectiveMigrationError("allowlist 不可读或不是 JSON") from error
    if raw.get("schema") != ALLOWLIST_SCHEMA:
        raise SelectiveMigrationError("allowlist schema 不匹配")
    if raw.get("source_revision") != SOURCE_REVISION:
        raise SelectiveMigrationError("allowlist 来源版本不是0004")
    try:
        page_ids = [_norm_uuid(x) for x in raw["page_ids"]]
        file_ids = [_norm_uuid(x) for x in raw["file_ids"]]
        text_ids = [_norm_uuid(x) for x in raw["manual_text_version_ids"]]
        source_id = _norm_uuid(raw["source_record_id"])
    except (KeyError, TypeError) as error:
        raise SelectiveMigrationError("allowlist 缺少必要白名单列表") from error
    if len(set(page_ids)) != len(page_ids) or not page_ids:
        raise SelectiveMigrationError("allowlist page_ids 必须是非空且互异的 UUID 列表")
    if len(set(file_ids)) != len(file_ids) or len(set(text_ids)) != len(text_ids):
        raise SelectiveMigrationError("allowlist 文件/文本版本 ID 不得重复")
    sha = str(raw.get("source_database_sha256", ""))
    if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
        raise SelectiveMigrationError("allowlist source_database_sha256 不是 SHA-256")
    return {
        "schema": ALLOWLIST_SCHEMA,
        "source_revision": SOURCE_REVISION,
        "source_database_sha256": sha,
        "source_record_id": source_id,
        "page_ids": page_ids,
        "file_ids": file_ids,
        "manual_text_version_ids": text_ids,
        "expected_counts": raw.get("expected_counts", {}),
        "label": raw.get("label", "selected-pages"),
    }


@dataclass
class Selection:
    source: dict[str, Any]
    pages: list[dict[str, Any]]
    files: list[dict[str, Any]]
    texts: list[dict[str, Any]]
    times: dict[str, ParsedLegacyTime]
    operator_ref: str
    importer_email: str | None = None
    importer_id: str | None = None

    @property
    def page_ids(self) -> set[str]:
        return {str(row["id"]) for row in self.pages}


def _row_dict(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


def _placeholders(values: list[str]) -> str:
    return ",".join("?" for _ in values)


def inspect_source(source_db: Path) -> dict[str, Any]:
    before = sha256_file(source_db)
    conn = _connect_ro(source_db)
    try:
        checks = {
            "source_db_sha256": before,
            "source_revision": _revision(conn),
            "integrity": str(conn.execute("PRAGMA integrity_check").fetchone()[0]),
            "foreign_key_violations": len(
                conn.execute("PRAGMA foreign_key_check").fetchall()
            ),
            "table_counts": {
                t: _count(conn, t)
                for t in (
                    "archive_sources",
                    "archive_pages",
                    "archive_files",
                    "archive_text_versions",
                    "archive_import_failures",
                    "users",
                )
            },
        }
    finally:
        conn.close()
    if sha256_file(source_db) != before:
        raise SelectiveMigrationError("来源数据库在只读检查期间发生变化；停止")
    return checks


def validate_source(
    source_db: Path, source_archive_dir: Path, allowlist: dict[str, Any]
) -> Selection:
    before = sha256_file(source_db)
    if before != allowlist["source_database_sha256"]:
        raise SelectiveMigrationError("来源数据库 SHA-256 与 allowlist 不一致；停止")
    if not source_archive_dir.is_dir():
        raise SelectiveMigrationError("来源图片目录不存在")
    conn = _connect_ro(source_db)
    try:
        if _revision(conn) != SOURCE_REVISION:
            raise SelectiveMigrationError("来源数据库 schema 不是0004；停止")
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise SelectiveMigrationError("来源数据库 integrity_check 失败")
        if conn.execute("PRAGMA foreign_key_check").fetchall():
            raise SelectiveMigrationError("来源数据库已有外键违规；需先人工确认")
        src = conn.execute(
            "SELECT * FROM archive_sources WHERE id=?", (allowlist["source_record_id"],)
        ).fetchone()
        if src is None:
            raise SelectiveMigrationError("明确指定的来源记录不存在")
        source = _row_dict(src)
        if source["operator_user_id"] is None:
            raise SelectiveMigrationError(
                "来源记录没有旧operator引用；需所有者人工确认，不能猜"
            )
        operator_ref = str(source["operator_user_id"])
        all_pages = conn.execute(
            "SELECT * FROM archive_pages WHERE source_id=?",
            (allowlist["source_record_id"],),
        ).fetchall()
        if len(all_pages) != len(allowlist["page_ids"]) or {
            str(r["id"]) for r in all_pages
        } != set(allowlist["page_ids"]):
            raise SelectiveMigrationError(
                "来源记录的全部页面必须与 allowlist 的页面白名单完全一致；不得按数量/文件名猜"
            )
        pages = [_row_dict(r) for r in all_pages]
        for page in pages:
            if (
                page["proofread_status"] != "done"
                or page["review_status"] != "pending"
                or page["authorization_status"] != "missing"
                or page["visibility"] != "private"
            ):
                raise SelectiveMigrationError(
                    "白名单页面状态不是 done/pending/missing/private；需人工确认"
                )
        files = [
            _row_dict(r)
            for r in conn.execute(
                f"SELECT * FROM archive_files WHERE archive_page_id IN ({_placeholders(allowlist['page_ids'])}) ORDER BY archive_page_id, role, ordinal",
                allowlist["page_ids"],
            )
        ]
        if {str(r["id"]) for r in files} != set(allowlist["file_ids"]):
            raise SelectiveMigrationError(
                "白名单页面的附件记录与 allowlist file_ids 不完全一致；需人工确认"
            )
        role_counts: dict[str, int] = {}
        for row in files:
            role_counts[row["role"]] = role_counts.get(row["role"], 0) + 1
            if row["role"] not in {"original", "page", "region"}:
                raise SelectiveMigrationError("白名单包含未知附件角色")
            key = PurePosixPath(row["storage_key"])
            if (
                key.is_absolute()
                or not key.parts
                or any(p in {"", ".", ".."} or ":" in p or "\\" in p for p in key.parts)
            ):
                raise SelectiveMigrationError("来源附件 storage_key 不安全")
            path = source_archive_dir.joinpath(*key.parts)
            if not path.is_file():
                raise SelectiveMigrationError("来源白名单图片缺失；停止")
            if (
                path.stat().st_size != int(row["size_bytes"])
                or sha256_file(path) != row["sha256"]
            ):
                raise SelectiveMigrationError(
                    "来源白名单图片 size/SHA 与数据库不一致；停止"
                )
        texts = [
            _row_dict(r)
            for r in conn.execute(
                f"SELECT * FROM archive_text_versions WHERE archive_page_id IN ({_placeholders(allowlist['page_ids'])}) ORDER BY archive_page_id, kind",
                allowlist["page_ids"],
            )
        ]
        if {str(r["id"]) for r in texts} != set(allowlist["manual_text_version_ids"]):
            raise SelectiveMigrationError(
                "白名单页面的文本版本与 allowlist manual_text_version_ids 不完全一致；需人工确认"
            )
        by_page_text: dict[str, list[dict[str, Any]]] = {}
        for row in texts:
            by_page_text.setdefault(str(row["archive_page_id"]), []).append(row)
            if row["kind"] != "manual_proofread":
                raise SelectiveMigrationError(
                    "白名单文本包含非 manual_proofread 的旧OCR/其他记录；需人工确认，不能擅自迁入"
                )
        if any(len(by_page_text.get(str(p["id"]), [])) != 1 for p in pages):
            raise SelectiveMigrationError(
                "每个白名单页面必须有且仅有一条旧 manual_proofread"
            )
        if (
            conn.execute(
                "SELECT count(*) FROM archive_import_failures WHERE source_id=?",
                (allowlist["source_record_id"],),
            ).fetchone()[0]
            != 0
        ):
            raise SelectiveMigrationError("所选来源记录含导入失败记录；需人工确认")
        times: dict[str, ParsedLegacyTime] = {}
        for row in texts:
            try:
                times[str(row["id"])] = parse_legacy_time(row["created_at"])
            except LegacyTimeError as error:
                raise SelectiveMigrationError(
                    "旧人工校对时间缺失/非法；停止并要求人工确认，不回退当前时间"
                ) from error
        try:
            source_time = parse_legacy_time(source["created_at"])
        except LegacyTimeError as error:
            raise SelectiveMigrationError(
                "旧来源记录创建时间缺失/非法；需人工确认"
            ) from error
        counts = {
            "pages": len(pages),
            "sources": 1,
            "files": len(files),
            "original_files": role_counts.get("original", 0),
            "page_files": role_counts.get("page", 0),
            "region_files": role_counts.get("region", 0),
            "manual_text_versions": len(texts),
            "time_strings": sum(t.source_kind == "string" for t in times.values()),
            "time_datetimes": sum(t.source_kind == "datetime" for t in times.values()),
            "time_naive_sqlite_utc": sum(
                t.assumed_naive_sqlite_utc for t in times.values()
            ),
            "time_with_offset": sum(t.had_explicit_offset for t in times.values()),
            "time_with_microseconds": sum(t.had_microseconds for t in times.values()),
            "source_created_at_normalized": sqlite_utc_text(source_time.utc),
        }
        expected = allowlist.get("expected_counts", {})
        for key in (
            "pages",
            "files",
            "original_files",
            "page_files",
            "region_files",
            "manual_text_versions",
        ):
            if key in expected and int(expected[key]) != counts[key]:
                raise SelectiveMigrationError(
                    "来源实际计数与 allowlist expected_counts 不符：" + key
                )
        if "excluded_page_count" in expected:
            excluded_pages = int(
                conn.execute(
                    "SELECT count(*) FROM archive_pages WHERE source_id<>?",
                    (allowlist["source_record_id"],),
                ).fetchone()[0]
            )
            if int(expected["excluded_page_count"]) != excluded_pages:
                raise SelectiveMigrationError(
                    "来源旧虚构/未选页面数量与 allowlist expected_counts 不符"
                )
    finally:
        conn.close()
    if sha256_file(source_db) != before:
        raise SelectiveMigrationError("来源数据库在只读分析期间被改动；停止")
    return Selection(
        source=source,
        pages=pages,
        files=files,
        texts=texts,
        times=times,
        operator_ref=operator_ref,
        importer_email=None,
        importer_id=None,
    )


def _validate_target(
    root: Path, target_dir: Path, selection: Selection | None
) -> tuple[Path, Path, sqlite3.Row]:
    _require_rehearsal_marker(root)
    _assert_safe_path(root, target_dir)
    db = target_dir / "data" / "echo-mechanism.db"
    archive_dir = target_dir / "data" / "archive_files"
    if not db.is_file() or not archive_dir.is_dir():
        raise SelectiveMigrationError(
            "演练目标缺少 data/echo-mechanism.db 或 data/archive_files"
        )
    if _is_reparse(db) or _is_reparse(archive_dir):
        raise SelectiveMigrationError("目标数据库/图片目录是链接；拒绝写入")
    if (target_dir / STATE_NAME).exists():
        raise SelectiveMigrationError(
            "目标已有迁移状态（完成/进行/失败）；拒绝覆盖，请使用全新空目标目录"
        )
    conn = _connect_ro(db)
    try:
        if _revision(conn) != CURRENT_SCHEMA_REVISION:
            raise SelectiveMigrationError(
                "目标 schema 不是当前最新0012；本工具不做自动升级"
            )
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise SelectiveMigrationError("目标数据库 integrity_check 失败")
        if conn.execute("PRAGMA foreign_key_check").fetchall():
            raise SelectiveMigrationError("目标数据库已有外键违例")
        for table in EMPTY_TARGET_TABLES:
            if _count(conn, table) != 0:
                raise SelectiveMigrationError(
                    "目标不是空档案库（表已有记录）；拒绝重复迁移"
                )
        users = conn.execute("SELECT id, role, is_active FROM users").fetchall()
        if len(users) != 1 or users[0]["role"] != "admin" or not users[0]["is_active"]:
            raise SelectiveMigrationError(
                "演练目标必须只含一个通过正式应用注册的新管理员"
            )
        if list(archive_dir.rglob("*")):
            raise SelectiveMigrationError(
                "目标图片目录必须为空（新演练目录）；拒绝覆盖"
            )
        return db, archive_dir, users[0]
    finally:
        conn.close()


def validate_for_migration(
    root: Path,
    target_dir: Path,
    source_db: Path,
    source_archive_dir: Path,
    allowlist: dict[str, Any],
) -> tuple[Selection, Path, Path, str]:
    selection = validate_source(source_db, source_archive_dir, allowlist)
    db, archive_dir, admin = _validate_target(root, target_dir, selection)
    if source_db.resolve() == db.resolve() or source_db.resolve().is_relative_to(
        target_dir.resolve()
    ):
        raise SelectiveMigrationError("来源与目标位置相同/包含；拒绝")
    if admin["id"] is None:
        raise SelectiveMigrationError("目标管理员缺少ID")
    return selection, db, archive_dir, str(admin["id"])


def _insert(conn: sqlite3.Connection, table: str, row: dict[str, Any]) -> None:
    cols = list(row)
    sql = (
        f'INSERT INTO "{table}" ('
        + ",".join(f'"{c}"' for c in cols)
        + ") VALUES ("
        + ",".join("?" for _ in cols)
        + ")"
    )
    conn.execute(sql, [row[c] for c in cols])


def _safe_summary(
    selection: Selection, verify: dict[str, Any] | None = None
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "selection_schema": ALLOWLIST_SCHEMA,
        "source_revision": SOURCE_REVISION,
        "source_page_uuids_code": "only-in-local-allowlist",
        "pages": len(selection.pages),
        "source_records": 1,
        "files": len(selection.files),
        "files_by_role": {
            role: sum(1 for f in selection.files if f["role"] == role)
            for role in ("original", "page", "region")
        },
        "manual_text_versions": len(selection.texts),
        "manual_text_sha256": hashlib.sha256(
            b"".join(
                str(t["text"]).encode("utf-8")
                for t in sorted(selection.texts, key=lambda r: str(r["id"]))
            )
        ).hexdigest(),
        "time": {
            "total": len(selection.times),
            "string": sum(t.source_kind == "string" for t in selection.times.values()),
            "naive_sqlite_utc": sum(
                t.assumed_naive_sqlite_utc for t in selection.times.values()
            ),
            "explicit_offset": sum(
                t.had_explicit_offset for t in selection.times.values()
            ),
            "with_microseconds": sum(
                t.had_microseconds for t in selection.times.values()
            ),
        },
        "source_operator_present": bool(selection.operator_ref),
    }
    if verify is not None:
        result["verification"] = verify
    return result


def plan_selection(
    source_db: Path, source_archive_dir: Path, allowlist: dict[str, Any]
) -> dict[str, Any]:
    selection = validate_source(source_db, source_archive_dir, allowlist)
    return _safe_summary(selection)


def migrate_rehearsal(
    root: Path,
    target_dir: Path,
    source_db: Path,
    source_archive_dir: Path,
    allowlist: dict[str, Any],
) -> dict[str, Any]:
    selection, db, archive_dir, importer_id = validate_for_migration(
        root, target_dir, source_db, source_archive_dir, allowlist
    )
    selection.importer_id = importer_id
    now = datetime.now(UTC)
    state_path = target_dir / STATE_NAME
    state = {
        "schema": STATE_SCHEMA,
        "status": "in_progress",
        "source_sha256": allowlist["source_database_sha256"],
        "importer_user_id": importer_id,
        "started_at": now.isoformat(),
    }
    _json_write(state_path, state)
    staging = target_dir / "data" / (".r41b1-staging-" + uuid.uuid4().hex)
    conn: sqlite3.Connection | None = None
    moved = False
    committed = False
    try:
        staging.mkdir()
        for file_row in selection.files:
            rel = PurePosixPath(file_row["storage_key"])
            destination = staging.joinpath(*rel.parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_archive_dir.joinpath(*rel.parts), destination)
            if (
                destination.stat().st_size != int(file_row["size_bytes"])
                or sha256_file(destination) != file_row["sha256"]
            ):
                raise SelectiveMigrationError("复制后的附件校验失败")
        mapping_pages = []
        source_row = selection.source
        source_time = parse_legacy_time(source_row["created_at"])
        now_text = sqlite_utc_text(now)
        conn = sqlite3.connect(db, timeout=30, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")
        # Do not copy old external absolute paths or old live accounts/password/session data.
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
                "imported_by_user_id": importer_id,
            },
        )
        for page in selection.pages:
            _insert(conn, "archive_pages", {c: page[c] for c in PAGE_COLUMNS})
        for file_row in selection.files:
            _insert(conn, "archive_files", {c: file_row[c] for c in FILE_COLUMNS})
        for text_row in selection.texts:
            tid = str(text_row["id"])
            page_id = str(text_row["archive_page_id"])
            parsed = selection.times[tid]
            if parsed.raw != parse_legacy_time(text_row["created_at"]).raw:
                raise SelectiveMigrationError("历史时间原值读取不一致")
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
                    "imported_by_user_id": importer_id,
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
        archive_dir.rmdir()
        staging.rename(archive_dir)
        moved = True
        conn.execute("COMMIT")
        committed = True
        conn.close()
        conn = None
        _json_write(
            target_dir / MAPPING_NAME,
            {
                "schema": MAPPING_SCHEMA,
                "note": "private local mapping; IDs only, no text/image content",
                "imported_at": now_text,
                "imported_by_user_id": importer_id,
                "legacy_operator_ref": selection.operator_ref,
                "page_mappings": mapping_pages,
            },
        )
        state.update(
            {"status": "completed", "completed_at": datetime.now(UTC).isoformat()}
        )
        _json_write(state_path, state)
        verification = verify_rehearsal(
            root, target_dir, source_db, source_archive_dir, allowlist
        )
        state.update({"verification": verification})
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
        if not committed and moved and archive_dir.exists():
            shutil.rmtree(archive_dir, ignore_errors=True)
            archive_dir.mkdir(exist_ok=True)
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
        if isinstance(error, SelectiveMigrationError):
            raise
        raise SelectiveMigrationError(
            "迁移失败并已回滚数据库；目标标记为失败，保留现场，请使用全新空目标目录"
        ) from error


def verify_rehearsal(
    root: Path,
    target_dir: Path,
    source_db: Path,
    source_archive_dir: Path,
    allowlist: dict[str, Any],
) -> dict[str, Any]:
    _require_rehearsal_marker(root)
    _assert_safe_path(root, target_dir)
    state = json.loads((target_dir / STATE_NAME).read_text(encoding="utf-8"))
    if state.get("status") != "completed":
        raise SelectiveMigrationError("目标迁移状态不是completed；不能宣称全部成功")
    selection = validate_source(source_db, source_archive_dir, allowlist)
    db = target_dir / "data" / "echo-mechanism.db"
    archive_dir = target_dir / "data" / "archive_files"
    conn = _connect_ro(db)
    try:
        if _revision(conn) != CURRENT_SCHEMA_REVISION:
            raise SelectiveMigrationError("目标 schema 不是最新0012")
        integrity = str(conn.execute("PRAGMA integrity_check").fetchone()[0])
        fk = len(conn.execute("PRAGMA foreign_key_check").fetchall())
        if integrity != "ok" or fk:
            raise SelectiveMigrationError("目标完整性或外键检查失败")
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
            raise SelectiveMigrationError("目标计数与预期白名单不一致")
        # Only the new admin from the target-local registration exists.
        admin = conn.execute("SELECT id, role, email, is_active FROM users").fetchone()
        if (
            admin is None
            or not admin["id"]
            or admin["role"] != "admin"
            or not admin["is_active"]
            or str(admin["id"]) != str(state.get("importer_user_id"))
        ):
            raise SelectiveMigrationError("目标用户不是单一新管理员")
        target_source = conn.execute("SELECT * FROM archive_sources").fetchone()
        if (
            str(target_source["id"]) != allowlist["source_record_id"]
            or target_source["operator_user_id"] is not None
            or target_source["record_origin"] != "legacy_import"
            or not target_source["legacy_operator_ref"]
            or not target_source["imported_at"]
            or str(target_source["imported_by_user_id"]) != str(admin["id"])
        ):
            raise SelectiveMigrationError("目标来源记录的历史导入语义不完整")
        if (
            target_source["manifest_path"] is not None
            or target_source["input_dir"] is not None
            or target_source["output_dir"] is not None
            or target_source["ocr_data_dir"] is not None
        ):
            raise SelectiveMigrationError("目标不应复制旧外部绝对路径")
        if (
            str(target_source["manifest_sha256"])
            != str(selection.source["manifest_sha256"])
            or int(target_source["manifest_pages"])
            != int(selection.source["manifest_pages"])
            or int(target_source["imported_pages"])
            != int(selection.source["imported_pages"])
            or int(target_source["failed_pages"])
            != int(selection.source["failed_pages"])
        ):
            raise SelectiveMigrationError("目标来源 manifest 元数据不一致")
        # Exact row/field comparison for selected pages, files, legacy text versions.
        for table, cols, selected in (
            ("archive_pages", PAGE_COLUMNS, selection.pages),
            ("archive_files", FILE_COLUMNS, selection.files),
            ("archive_text_versions", TEXT_COLUMNS, selection.texts),
        ):
            got = [
                dict(r)
                for r in conn.execute(
                    f'SELECT * FROM "{table}" WHERE id IN ({_placeholders([str(r["id"]) for r in selected])})',
                    [str(r["id"]) for r in selected],
                )
            ]
            got_by_id = {str(r["id"]): r for r in got}
            if len(got) != len(selected):
                raise SelectiveMigrationError(f"{table} 目标记录数量不一致")
            for old in selected:
                now_row = got_by_id.get(str(old["id"]))
                if now_row is None or any(now_row[c] != old[c] for c in cols):
                    raise SelectiveMigrationError(
                        f"{table} 字段不一致；迁移不是原样保留"
                    )
        revs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM archive_proofread_revisions ORDER BY archive_page_id"
            )
        ]
        rev_by_page = {str(r["archive_page_id"]): r for r in revs}
        exact_text = 0
        exact_time = 0
        raw_time = 0
        for text_row in selection.texts:
            tid = str(text_row["id"])
            pid = str(text_row["archive_page_id"])
            rev = rev_by_page.get(pid)
            if rev is None or str(rev["legacy_source_id"]) != tid:
                raise SelectiveMigrationError("历史校对版本来源关联缺失")
            if rev["text"] != text_row["text"]:
                raise SelectiveMigrationError("人工校对文本不是逐字符一致")
            exact_text += 1
            parsed = parse_legacy_time(text_row["created_at"])
            target_created = parse_legacy_time(rev["created_at"])
            if target_created.utc != parsed.utc:
                raise SelectiveMigrationError("历史created_at未保持")
            exact_time += 1
            if rev["legacy_recorded_at_raw"] != parsed.raw:
                raise SelectiveMigrationError("时间原值未保持")
            raw_time += 1
            if (
                rev["status"] != "submitted"
                or rev["submitted_at"] is not None
                or rev["record_origin"] != "legacy_import"
                or rev["created_by_user_id"] is not None
                or rev["legacy_source_table"] != "archive_text_versions"
                or rev["legacy_original_status"] != "done"
                or rev["legacy_operator_ref"] != selection.operator_ref
                or rev["imported_by_user_id"] != admin["id"]
                or rev["imported_at"] is None
                or rev["restored_from_revision_id"] is not None
                or rev["source_ocr_run_id"] is not None
            ):
                raise SelectiveMigrationError("历史校对版本来源/时间/执行人语义不一致")
        # attachments physically complete and no extra/orphan files
        expected_paths = {
            PurePosixPath(f["storage_key"]).as_posix() for f in selection.files
        }
        actual_paths = {
            p.relative_to(archive_dir).as_posix()
            for p in archive_dir.rglob("*")
            if p.is_file()
        }
        if actual_paths != expected_paths:
            raise SelectiveMigrationError("目标附件物理文件缺失或存在孤立文件")
        ok_files = 0
        for f in selection.files:
            p = archive_dir.joinpath(*PurePosixPath(f["storage_key"]).parts)
            if (
                p.stat().st_size != int(f["size_bytes"])
                or sha256_file(p) != f["sha256"]
            ):
                raise SelectiveMigrationError("目标附件大小/SHA不一致")
            ok_files += 1
        bad_private = conn.execute(
            "SELECT count(*) FROM archive_pages WHERE proofread_status<>'done' OR review_status<>'pending' OR authorization_status<>'missing' OR visibility<>'private'"
        ).fetchone()[0]
        if bad_private:
            raise SelectiveMigrationError("目标页面未保持done/pending/missing/private")
        # Verify no old page or other rows entered.
        target_ids = {str(r[0]) for r in conn.execute("SELECT id FROM archive_pages")}
        if target_ids != selection.page_ids:
            raise SelectiveMigrationError("目标页面集合超出白名单或丢失")
        result = {
            "schema": VERIFY_SCHEMA,
            "target_revision": CURRENT_SCHEMA_REVISION,
            "source_revision": SOURCE_REVISION,
            "integrity": "ok",
            "foreign_key_violations": 0,
            "counts": counts,
            "files_by_role": {
                role: sum(1 for f in selection.files if f["role"] == role)
                for role in ("original", "page", "region")
            },
            "image_hash_matches": ok_files,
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
            "legacy_operator_ref_present": all(
                r["legacy_operator_ref"] == selection.operator_ref for r in revs
            ),
            "new_admin_is_only_user": True,
            "old_accounts_or_sessions_copied": 0,
            "new_archive_account_binding_rows": _count(
                conn, "archive_entry_origin_links"
            ),
            "page_private_pending_missing_preserved": True,
            "old_fiction_or_unselected_pages_in_target": 0,
            "source_db_unchanged": sha256_file(source_db)
            == allowlist["source_database_sha256"],
            "target_db_sha256": sha256_file(db),
            "target_page_ids_only_in_private_mapping": True,
        }
        return result
    finally:
        conn.close()


def verify_with_selection(
    root: Path,
    target_dir: Path,
    source_db: Path,
    source_archive_dir: Path,
    allowlist: dict[str, Any],
) -> dict[str, Any]:
    return verify_rehearsal(root, target_dir, source_db, source_archive_dir, allowlist)
