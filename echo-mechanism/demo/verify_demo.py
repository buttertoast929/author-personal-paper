"""只读核对《未寄出的四季》两个独立演示环境的规模与隔离情况。"""

from __future__ import annotations

import argparse
import json
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

from .fictional_book import BOOK_TITLE
from .manage_demo import ROOT, RUNTIME


def _connect_readonly(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def _count(conn: sqlite3.Connection, sql: str) -> int:
    return int(conn.execute(sql).fetchone()[0])


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _tree_info(conn: sqlite3.Connection) -> tuple[int, int, list[dict]]:
    rows = conn.execute("SELECT id, parent_echo_id FROM echoes").fetchall()
    children: dict[str | None, list[str]] = defaultdict(list)
    for echo_id, parent in rows:
        children[parent].append(echo_id)

    def height(node: str) -> int:
        return 1 + max((height(child) for child in children.get(node, [])), default=0)

    groups = []
    for root in children.get(None, []):
        h = height(root)
        if h >= 2:

            def subtree(node: str) -> int:
                return 1 + sum(subtree(child) for child in children.get(node, []))

            groups.append({"root_id": root, "nodes": subtree(root), "levels": h})
    multi = [g for g in groups if g["levels"] >= 3]
    return len(multi), max((g["levels"] for g in groups), default=0), multi


def collect() -> dict:
    result: dict = {
        "title": BOOK_TITLE,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode_a": {},
        "mode_b": {},
        "isolation": {},
    }
    formal_db = ROOT / "data" / "echo-mechanism.db"
    db_a = RUNTIME / "a" / "data" / "echo-mechanism.db"
    db_b = RUNTIME / "b" / "data" / "echo-mechanism.db"
    result["isolation"] = {
        "runtime_root": str(RUNTIME),
        "formal_db": str(formal_db),
        "mode_a_db": str(db_a),
        "mode_b_db": str(db_b),
        "distinct_dbs": len(
            {str(formal_db.resolve()), str(db_a.resolve()), str(db_b.resolve())}
        )
        == 3,
        "mode_a_storage": str(RUNTIME / "a" / "data" / "archive_files"),
        "mode_b_storage": str(RUNTIME / "b" / "data" / "archive_files"),
        "distinct_storage": (RUNTIME / "a" / "data" / "archive_files").resolve()
        != (RUNTIME / "b" / "data" / "archive_files").resolve(),
        "demo_data_inside_gitignored_runtime": str(RUNTIME.resolve())
        .lower()
        .endswith("echo-mechanism\\demo\\runtime"),
    }
    with _connect_readonly(db_a) as conn:
        result["mode_a"] = {
            "schema": conn.execute(
                "SELECT version_num FROM alembic_version"
            ).fetchone()[0],
            "users": _count(conn, "SELECT COUNT(*) FROM users"),
            "archive_pages": _count(conn, "SELECT COUNT(*) FROM archive_pages"),
            "entries": _count(conn, "SELECT COUNT(*) FROM archive_entries"),
            "origins": _count(conn, "SELECT COUNT(*) FROM origins"),
            "echoes": _count(conn, "SELECT COUNT(*) FROM echoes"),
            "collections": _count(conn, "SELECT COUNT(*) FROM archive_collections"),
        }
    with _connect_readonly(db_b) as conn:
        now = datetime.now(timezone.utc)
        counts = {}
        for table in [
            "users",
            "archive_pages",
            "archive_files",
            "archive_proofread_revisions",
            "archive_collections",
            "archive_entries",
            "archive_entry_sources",
            "archive_reviews",
            "archive_authorizations",
            "archive_entry_origin_links",
            "origins",
            "authorizations",
            "echoes",
        ]:
            counts[table] = _count(conn, f"SELECT COUNT(*) FROM {table}")
        origins = [
            dict(row)
            for row in conn.execute(
                "SELECT id, title, lifecycle_status, visibility, moderation_status, authorization_status, publish_at FROM origins"
            ).fetchall()
        ]
        public_due = sum(
            1
            for o in origins
            if o["lifecycle_status"] == "active"
            and o["visibility"] == "public"
            and o["moderation_status"] == "approved"
            and o["authorization_status"] == "granted"
            and o["publish_at"]
            and _parse(o["publish_at"]) <= now
        )
        private_pending = sum(
            1
            for o in origins
            if o["visibility"] == "private"
            and o["moderation_status"] == "pending"
            and o["authorization_status"] == "missing"
        )
        future_public = sum(
            1
            for o in origins
            if o["visibility"] == "public"
            and o["publish_at"]
            and _parse(o["publish_at"]) > now
        )
        revoked_links = _count(
            conn, "SELECT COUNT(*) FROM archive_authorizations WHERE status='revoked'"
        )
        echo_rows = [
            dict(row)
            for row in conn.execute(
                "SELECT id, visibility, moderation_status, publish_at, parent_echo_id FROM echoes"
            ).fetchall()
        ]
        capsules = sum(
            1
            for e in echo_rows
            if e["visibility"] == "public"
            and e["publish_at"]
            and _parse(e["publish_at"]) > now
        )
        future_public_origin = sum(
            1 for e in echo_rows if e["publish_at"] and _parse(e["publish_at"]) > now
        )
        cross_page = _count(
            conn,
            "SELECT COUNT(*) FROM (SELECT entry_id FROM archive_entry_sources GROUP BY entry_id HAVING COUNT(DISTINCT archive_page_id) > 1)",
        )
        multi_author = _count(
            conn,
            "SELECT COUNT(*) FROM (SELECT s.archive_page_id FROM archive_entry_sources s JOIN archive_entries e ON e.id = s.entry_id GROUP BY s.archive_page_id HAVING COUNT(DISTINCT e.author_display_name) >= 2)",
        )
        multilevel, max_levels, groups = _tree_info(conn)
        all_emails = [row[0] for row in conn.execute("SELECT email FROM users")]
        all_display = [row[0] for row in conn.execute("SELECT display_name FROM users")]
        result["mode_b"] = {
            "schema": conn.execute(
                "SELECT version_num FROM alembic_version"
            ).fetchone()[0],
            "counts": counts,
            "public_origins_own_fields_due": public_due,
            "private_pending_origins": private_pending,
            "future_public_origins": future_public,
            "archive_auth_revoked_records": revoked_links,
            "echoes_future_public": future_public_origin,
            "echo_due_public_approved": sum(
                1
                for e in echo_rows
                if e["visibility"] == "public"
                and e["moderation_status"] == "approved"
                and (not e["publish_at"] or _parse(e["publish_at"]) <= now)
            ),
            "echo_private_approved": sum(
                1
                for e in echo_rows
                if e["visibility"] == "private" and e["moderation_status"] == "approved"
            ),
            "echo_pending": sum(
                1 for e in echo_rows if e["moderation_status"] == "pending"
            ),
            "time_capsules": capsules,
            "cross_page_entries": cross_page,
            "multi_author_pages": multi_author,
            "multilevel_groups": multilevel,
            "max_echo_levels": max_levels,
            "multilevel_group_details": groups,
            "all_demo_email_domain_example_test": all(
                email.endswith("@wujide.example.test") for email in all_emails
            ),
            "all_user_display_marked_fictional": all(
                name.startswith("虚构") for name in all_display
            ),
            "collection_title": conn.execute(
                "SELECT title FROM archive_collections"
            ).fetchone()[0],
        }
    checks = [
        (
            "mode_a_zero_business",
            result["mode_a"]["archive_pages"] == 0
            and result["mode_a"]["entries"] == 0
            and result["mode_a"]["origins"] == 0
            and result["mode_a"]["echoes"] == 0,
        ),
        ("mode_b_24_pages", result["mode_b"]["counts"]["archive_pages"] == 24),
        ("mode_b_27_entries", result["mode_b"]["counts"]["archive_entries"] == 27),
        ("mode_b_25_origins", result["mode_b"]["counts"]["origins"] == 25),
        ("mode_b_40_echoes", result["mode_b"]["counts"]["echoes"] == 40),
        ("mode_b_5_capsules", result["mode_b"]["time_capsules"] == 5),
        ("mode_b_3_cross_page", result["mode_b"]["cross_page_entries"] == 3),
        ("mode_b_5_multi_author", result["mode_b"]["multi_author_pages"] == 5),
        ("mode_b_4_multilevel", result["mode_b"]["multilevel_groups"] >= 3),
        (
            "isolation",
            result["isolation"]["distinct_dbs"]
            and result["isolation"]["distinct_storage"],
        ),
        ("all_demo_domains", result["mode_b"]["all_demo_email_domain_example_test"]),
    ]
    result["checks"] = {name: bool(ok) for name, ok in checks}
    return result


def live_check(result: dict) -> None:
    for mode in ("a", "b"):
        port = 8102 if mode == "b" else 8101
        try:
            with urlopen(
                f"http://127.0.0.1:{port}/api/v1/health", timeout=5
            ) as response:
                health = json.load(response)
            with urlopen(
                f"http://127.0.0.1:{port}/api/v1/origins?limit=50&offset=0", timeout=5
            ) as response:
                public = json.load(response)
            result["isolation"][f"{mode}_live"] = {
                "status": health["status"],
                "service": health["service"],
                "service_name_is_demo": "未寄出的四季" in health["service"],
                "public_origin_total": public["total"],
            }
        except Exception as error:  # noqa: BLE001
            result["isolation"][f"{mode}_live"] = {"error": str(error)}
    result["checks"]["live_A_zero_public"] = (
        result["isolation"]["a_live"].get("public_origin_total") == 0
        and result["isolation"]["a_live"].get("service_name_is_demo") is True
    )
    result["checks"]["live_B_20_public"] = (
        result["isolation"]["b_live"].get("public_origin_total") == 20
        and result["isolation"]["b_live"].get("service_name_is_demo") is True
    )
    result["checks"]["live_names_distinguish_modes"] = "模式 A" in str(
        result["isolation"]["a_live"]
    ) and "模式 B" in str(result["isolation"]["b_live"])


def main() -> int:
    parser = argparse.ArgumentParser(description="只读核对独立演示环境")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--output", default=str(RUNTIME / "verification-summary.json"))
    args = parser.parse_args()
    result = collect()
    if args.live:
        live_check(result)
    Path(args.output).write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if all(result["checks"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
