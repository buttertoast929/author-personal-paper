"""Fail-closed provenance guard for old demo reset/create operations.

The old demo databases have no encrypted or signed identity. This guard is
therefore intentionally conservative: a database is reset-eligible only when
it has the dedicated SQLite environment marker AND its data matches an
explicit pure-fiction allowlist. Directory names, .env labels, UI wording or
a confirmation keystroke are never sufficient evidence.

This module is self-contained (stdlib only) so the same file can be copied
into an already existing old demo worktree for reversible local protection.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

WHITELIST_SCHEMA = "r4b1b2a-pure-fiction-demo-whitelist-v1"
ENV_SCHEMA = "r4b1b2a-demo-environment-v1"
DEMO_PURPOSE = "wjds-pure-fiction-demo"
DEMO_APPLICATION_ID = 0x574A4453  # ASCII WJDS; not present in old A/B databases
DEMO_USER_VERSION = 2


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inspect_demo_database(
    database: Path, whitelist: dict[str, Any] | None
) -> dict[str, Any]:
    """Return a deterministic verdict; never changes the database."""
    reasons: list[str] = []
    if whitelist is None:
        return {
            "verified": False,
            "reasons": ["missing_or_invalid_pure_fiction_whitelist"],
        }
    if whitelist.get("schema") != WHITELIST_SCHEMA:
        return {"verified": False, "reasons": ["wrong_whitelist_schema"]}
    if not database.is_file():
        return {"verified": False, "reasons": ["database_missing"]}
    try:
        connection = sqlite3.connect(
            f"{database.resolve().as_uri()}?mode=ro", uri=True, timeout=5
        )
        connection.row_factory = sqlite3.Row
        try:
            if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                reasons.append("integrity_check_failed")
            if (
                connection.execute("PRAGMA application_id").fetchone()[0]
                != DEMO_APPLICATION_ID
            ):
                reasons.append("demo_environment_application_id_missing_or_wrong")
            if (
                connection.execute("PRAGMA user_version").fetchone()[0]
                != DEMO_USER_VERSION
            ):
                reasons.append("demo_environment_user_version_missing_or_wrong")
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            if "demo_environment_metadata" not in tables:
                reasons.append("demo_environment_metadata_missing")
                return {"verified": False, "reasons": reasons}
            meta = connection.execute(
                "SELECT * FROM demo_environment_metadata"
            ).fetchall()
            expected_meta = {
                "schema_version": ENV_SCHEMA,
                "purpose": DEMO_PURPOSE,
                "fixture_id": str(whitelist.get("fixture_id", "")),
            }
            if len(meta) != 1:
                reasons.append("demo_environment_metadata_must_be_one_row")
            else:
                got_meta = {key: meta[0][key] for key in expected_meta}
                if got_meta != expected_meta:
                    reasons.append("demo_environment_metadata_mismatch")
            try:
                page_ids = [
                    str(row[0])
                    for row in connection.execute(
                        "SELECT page_id FROM archive_pages ORDER BY page_id"
                    )
                ]
                usernames = [
                    str(row[0])
                    for row in connection.execute(
                        "SELECT username FROM users ORDER BY username"
                    )
                ]
            except sqlite3.Error:
                reasons.append("required_fixture_tables_unreadable")
                return {"verified": False, "reasons": reasons}
            expected_pages = sorted(
                str(value) for value in whitelist.get("page_ids", [])
            )
            expected_users = sorted(
                str(value) for value in whitelist.get("usernames", [])
            )
            if not expected_pages or page_ids != expected_pages:
                reasons.append("fixture_page_allowlist_mismatch")
            if not expected_users or usernames != expected_users:
                reasons.append("fixture_account_allowlist_mismatch")
            if "archive_sources" in tables:
                expected_source_hashes = sorted(
                    str(value) for value in whitelist.get("source_manifest_sha256", [])
                )
                got_sources = sorted(
                    str(row[0])
                    for row in connection.execute(
                        "SELECT manifest_sha256 FROM archive_sources"
                    )
                )
                if not expected_source_hashes or got_sources != expected_source_hashes:
                    reasons.append("fixture_source_manifest_allowlist_mismatch")
        finally:
            connection.close()
    except (sqlite3.Error, OSError, KeyError, TypeError, ValueError):
        return {"verified": False, "reasons": reasons + ["database_unreadable"]}
    return {"verified": not reasons, "reasons": reasons}


def load_whitelist(path: Path | None) -> dict[str, Any] | None:
    if path is None:
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def reset_denial(
    runtime_dir: Path, modes: list[str], whitelist_path: Path | None
) -> str | None:
    """Return a Chinese denial for reset, or None only for verified fixtures."""
    whitelist = load_whitelist(whitelist_path)
    if whitelist is None:
        return (
            "[已拒绝] 旧演示重置已被本地环境保护锁定：缺少经过审阅的纯虚构数据白名单。"
            "默认拒绝未知来源；未删除或停止任何演示数据。"
        )
    failures: list[str] = []
    for mode in modes:
        if mode not in {"a", "b"}:
            failures.append("invalid_mode")
            continue
        database = runtime_dir / mode / "data" / "echo-mechanism.db"
        verdict = inspect_demo_database(database, whitelist)
        if not verdict["verified"]:
            failures.append(mode + ":" + ",".join(verdict["reasons"]))
    if failures:
        return (
            "[已拒绝] 旧演示重置已被本地环境保护锁定：数据库未通过环境标识/纯虚构白名单校验"
            "（"
            + "; ".join(failures)
            + "）。真实或未知来源默认不得走普通演示重置；未修改任何数据。"
        )
    return None


def denial_for_legacy_command(
    command: str,
    mode: str | None,
    runtime_dir: Path,
    whitelist_path: Path | None = None,
) -> str | None:
    """Entry guard used by the local reversible patch to old manage_demo.py."""
    if command == "create":
        return (
            "[已禁用] 旧演示环境创建/重建入口已被 R4.1B-2A 本地保护锁定。"
            "不要再创建或覆盖模式A；模式A含真实私人资料，不得当纯虚构演示资料。"
            "原始文件和数据库未被此保护删除。"
        )
    if command == "start-a":
        return (
            "[已禁用] 旧演示模式A启动入口已被 R4.1B-2A 本地保护锁定。"
            "模式A含真实私人资料副本，不允许普通演示启动。"
            "模式B不受影响；如需使用请使用新正式候选环境。"
        )
    if command == "reset":
        modes = ["a", "b"] if mode == "both" else [str(mode)]
        return reset_denial(runtime_dir, modes, whitelist_path)
    return None
