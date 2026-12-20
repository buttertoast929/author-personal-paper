"""CLI for the R4.1B-1 rehearsal-only selective migration.

No production-write mode exists. migrate-rehearsal requires a marked local
rehearsal root, refuses Runtime/Alpha, links/junctions, non-empty targets,
existing state and non-matching source checksums. Outputs only redacted stats.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.services.legacy_selective_migration import (
    SelectiveMigrationError,
    init_rehearsal_root,
    inspect_source,
    load_allowlist,
    migrate_rehearsal,
    plan_selection,
    validate_for_migration,
    verify_rehearsal,
)


def _load(args: argparse.Namespace) -> dict:
    return load_allowlist(Path(args.allowlist))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="R4.1B-1 历史档案选择性迁移（仅本地隔离演练）"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init-root", help="新建并标记一个空的演练根目录")
    p.add_argument("--path", required=True)
    p = sub.add_parser("inspect", help="只读查看来源数据库的结构/计数")
    p.add_argument("--source-db", required=True)
    for name in ("plan", "dry-run", "migrate-rehearsal", "verify", "report"):
        p = sub.add_parser(name)
        p.add_argument("--source-db", required=True)
        p.add_argument("--source-archive-dir", required=True)
        p.add_argument("--allowlist", required=True)
        if name != "plan":
            p.add_argument("--rehearsal-root", required=True)
            p.add_argument("--target-dir", required=True)
        if name == "report":
            p.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        if args.command == "init-root":
            result = init_rehearsal_root(Path(args.path))
        elif args.command == "inspect":
            result = inspect_source(Path(args.source_db))
        elif args.command == "plan":
            result = plan_selection(
                Path(args.source_db), Path(args.source_archive_dir), _load(args)
            )
        elif args.command == "dry-run":
            selection, _db, _archive_dir, _importer = validate_for_migration(
                Path(args.rehearsal_root),
                Path(args.target_dir),
                Path(args.source_db),
                Path(args.source_archive_dir),
                _load(args),
            )
            result = {
                "dry_run": True,
                "would_write": False,
                "target_schema": "current-head",
                "selected_pages": len(selection.pages),
                "files": len(selection.files),
                "manual_text_versions": len(selection.texts),
                "target_admin_count": 1,
                "target_existing_archive_rows": 0,
                "time_total": len(selection.times),
                "source_operator_present": bool(selection.operator_ref),
            }
        elif args.command == "migrate-rehearsal":
            result = migrate_rehearsal(
                Path(args.rehearsal_root),
                Path(args.target_dir),
                Path(args.source_db),
                Path(args.source_archive_dir),
                _load(args),
            )
        else:
            result = verify_rehearsal(
                Path(args.rehearsal_root),
                Path(args.target_dir),
                Path(args.source_db),
                Path(args.source_archive_dir),
                _load(args),
            )
            if args.command == "report":
                out = Path(args.out)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(
                    json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                print(
                    json.dumps(
                        {"report_written": True, "summary": result},
                        ensure_ascii=False,
                        indent=2,
                    )
                )
                return 0
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (SelectiveMigrationError, OSError) as error:
        # The service's errors are designed not to include private text/names.
        print(
            json.dumps(
                {"error": str(error), "error_type": type(error).__name__},
                ensure_ascii=False,
            )
        )
        return 1
    except Exception as error:  # noqa: BLE001 - never dump raw traceback with private values
        print(
            json.dumps(
                {
                    "error": "unexpected error: " + type(error).__name__,
                    "error_type": type(error).__name__,
                },
                ensure_ascii=False,
            )
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
