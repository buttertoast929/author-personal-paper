"""R4.1B-2A CLI: preflight/plan/apply/verify a marked formal-candidate target.

No real data migration is permitted by the R4.1B-2A task. ``apply`` exists for
fictional-candidate regression checks and future explicitly confirmed plans.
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

from app.services.candidate_migration import (
    CandidateMigrationError,
    apply_candidate_plan,
    build_candidate_plan,
    preflight_candidate,
    verify_candidate_plan,
)


def _print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def _add_source(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--source-db", required=True)
    parser.add_argument("--source-archive-dir", required=True)
    parser.add_argument("--allowlist", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--source-label", required=True)
    parser.add_argument("--target-dir", required=True)
    parser.add_argument("--allowed-target-dir", required=True)
    parser.add_argument("--formal-runtime-dir", required=True)


def _safe_preflight(report: dict) -> dict:
    summary = report["source"]["summary"]
    candidate = report["candidate"]
    return {
        "status": report["status"],
        "blockers": report["blockers"],
        "source_database_sha256": report["source"]["database_sha256"],
        "source_manifest_sha256": report["source"]["manifest_sha256"],
        "allowlist_sha256": report["source"]["allowlist_sha256"],
        "selected_pages": summary["pages"],
        "files": summary["files"],
        "files_by_role": summary["files_by_role"],
        "manual_text_versions": summary["manual_text_versions"],
        "manual_text_sha256": summary["manual_text_sha256"],
        "excluded_counts": report["source"]["excluded_counts"],
        "target_schema": candidate["schema_revision"],
        "target_admin_count": candidate["counts"].get("users", 0),
        "target_business_counts": {
            key: value
            for key, value in candidate["counts"].items()
            if key
            not in {
                "users",
                "user_sessions",
                "audit_logs",
                "discovery_settings",
                "alembic_version",
            }
        },
        "program_release": candidate["release"],
        "program_fingerprint": candidate["program_fingerprint"],
        "operations_tool_sha256": report["program"]["operations_tool_sha256"],
        "full_report_written_privately": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="R4.1B-2A 正式候选环境迁移计划（仅计划/虚构测试）"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("preflight", "plan"):
        sub = commands.add_parser(name)
        _add_source(sub)
        if name == "preflight":
            sub.add_argument("--out")
        else:
            sub.add_argument("--out", required=True)
    for name in ("apply", "verify"):
        sub = commands.add_parser(name)
        sub.add_argument("--plan", required=True)
        sub.add_argument("--target-dir", required=True)
        sub.add_argument("--allowed-target-dir", required=True)
        sub.add_argument("--formal-runtime-dir", required=True)
        if name == "apply":
            sub.add_argument("--confirmation", required=True)
    args = parser.parse_args()
    try:
        if args.command == "preflight":
            report = preflight_candidate(
                Path(args.source_db),
                Path(args.source_archive_dir),
                Path(args.allowlist),
                Path(args.source_manifest),
                Path(args.target_dir),
                Path(args.allowed_target_dir),
                Path(args.formal_runtime_dir),
                source_label=args.source_label,
            )
            view = _safe_preflight(report)
            if args.out:
                out = Path(args.out)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(
                    json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                view["full_report_written_privately"] = True
            _print_json(view)
            return 0 if report["status"] == "ready" else 3
        if args.command == "plan":
            plan = build_candidate_plan(
                Path(args.source_db),
                Path(args.source_archive_dir),
                Path(args.allowlist),
                Path(args.source_manifest),
                Path(args.target_dir),
                Path(args.allowed_target_dir),
                Path(args.formal_runtime_dir),
                source_label=args.source_label,
            )
            out = Path(args.out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(
                json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            _print_json(
                {
                    "plan_schema": plan["schema"],
                    "plan_id": plan["plan_id"],
                    "generated_at_utc": plan["generated_at_utc"],
                    "target_schema": plan["core"]["target"]["schema_revision"],
                    "target_admin_bound": bool(plan["core"]["target"]["admin_user_id"]),
                    "selected_pages": plan["core"]["source"]["selection_summary"][
                        "pages"
                    ],
                    "files": plan["core"]["source"]["selection_summary"]["files"],
                    "manual_text_versions": plan["core"]["source"]["selection_summary"][
                        "manual_text_versions"
                    ],
                    "note": "local-private plan; apply requires exact plan_id confirmation",
                }
            )
            return 0
        if args.command == "apply":
            result = apply_candidate_plan(
                Path(args.plan),
                args.confirmation,
                target_dir=Path(args.target_dir),
                allowed_target_dir=Path(args.allowed_target_dir),
                formal_runtime_dir=Path(args.formal_runtime_dir),
            )
            _print_json(result)
            return 0
        result = verify_candidate_plan(
            Path(args.plan),
            target_dir=Path(args.target_dir),
            allowed_target_dir=Path(args.allowed_target_dir),
            formal_runtime_dir=Path(args.formal_runtime_dir),
        )
        _print_json(result)
        return 0
    except (CandidateMigrationError, OSError) as error:
        _print_json({"error": str(error), "error_type": type(error).__name__})
        return 1
    except Exception as error:  # noqa: BLE001 - do not dump private traceback content
        _print_json(
            {
                "error": "unexpected error: " + type(error).__name__,
                "error_type": type(error).__name__,
            }
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
