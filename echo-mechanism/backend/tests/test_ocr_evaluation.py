"""CER 计算器/数据汇总的算术单测：纯虚构字符串，绝不代表任何真实模型准确率。"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from app.services.ocr.evaluation import edit_counts, evaluate_dataset, text_metrics


def test_edit_counts_sub_deletion_insertion_cer() -> None:
    sub = edit_counts("abcdef", "abXdef")
    assert (sub["substitutions"], sub["deletions"], sub["insertions"]) == (1, 0, 0)
    assert sub["cer"] == round(1 / 6, 6)
    deleted = edit_counts("abcd", "abd")
    assert (deleted["substitutions"], deleted["deletions"], deleted["insertions"]) == (
        0,
        1,
        0,
    )
    inserted = edit_counts("abc", "abXc")
    assert (
        inserted["substitutions"],
        inserted["deletions"],
        inserted["insertions"],
    ) == (0, 0, 1)
    classic = edit_counts("kitten", "sitting")
    assert (classic["substitutions"], classic["deletions"], classic["insertions"]) == (
        2,
        0,
        1,
    )
    assert classic["cer"] == round(3 / 6, 6)
    assert edit_counts("", "")["cer"] == 0.0
    assert edit_counts("", "多出")["cer"] is None


def test_newline_blank_line_and_marker_metrics_are_explicit() -> None:
    ref = "第一段。\n\n第二段⟦候选⟧。\n▢"
    hyp = "第一段。\n\n第二段⟦候选⟧。\n▢"
    metrics = text_metrics(ref, hyp)
    assert metrics["cer"] == 0
    assert metrics["newlines_reference"] == metrics["newlines_hypothesis"] == 3
    assert metrics["newline_count_preserved"] is True
    assert metrics["paragraph_separators_reference"] == 1
    assert metrics["blank_lines_hypothesis"] == 1
    assert metrics["uncertain_markers_hypothesis"] == 1
    assert metrics["unreadable_placeholders_hypothesis"] == 1
    lost = text_metrics("甲\n\n乙", "甲\n乙")
    assert lost["newline_count_preserved"] is False and lost["deletions"] == 1


def test_evaluate_dataset_keeps_failures_and_measured_telemetry_separate(
    tmp_path: Path,
) -> None:
    references = {
        "page_ok": {
            "segments": [{"idx": 1, "kind": "body", "text": "虚构甲\n\n虚构乙"}]
        },
        "page_failed": {"text": "虚构参考乙"},
        "page_missing": {"text": "虚构参考丙"},
    }
    hypotheses = {
        "page_ok": {
            "status": "succeeded",
            "structured_result": {
                "segments": [{"idx": 1, "kind": "body", "text": "虚构甲\n\n虚构X"}]
            },
            "started_at": "2026-12-20T01:00:00+00:00",
            "finished_at": "2026-12-20T01:00:02+00:00",
        },
        "page_failed": {
            "status": "failed",
            "error_type": "model_page_id_mismatch",
            "raw_text": "",
            "structured_result": None,
        },
    }
    telemetry = {"page_ok": {"peak_vram_mb": 4321.5, "manual_correction_seconds": 95.0}}
    report = evaluate_dataset(references, hypotheses, telemetry)
    assert report["pages_total"] == 3 and report["pages_evaluated"] == 1
    assert report["failures"] == 2
    assert report["totals"] == {
        "reference_chars": 8,
        "substitutions": 1,
        "deletions": 0,
        "insertions": 0,
    }
    assert report["aggregate_cer"] == round(1 / 8, 6)
    assert report["newline_preserved_pages"] == 1
    assert report["duration_seconds_total_measured"] == 2.0
    assert report["duration_seconds_mean_measured"] == 2.0
    assert report["peak_vram_mb_max_measured"] == 4321.5
    assert report["manual_correction_seconds_total"] == 95.0
    ok = next(item for item in report["per_page"] if item["page_id"] == "page_ok")
    assert ok["cer"] == round(1 / 8, 6) and ok["newlines_hypothesis"] == 2
    failed = next(
        item for item in report["per_page"] if item["page_id"] == "page_failed"
    )
    assert failed["status"] == "failed" and failed["cer"] is None
    missing = next(
        item for item in report["per_page"] if item["page_id"] == "page_missing"
    )
    assert missing["status"] == "missing_hypothesis" and missing["cer"] is None
    # CLI output is JSON and does not implicitly invoke any model.
    ref_dir, hyp_dir = tmp_path / "参考 目录", tmp_path / "识别 目录"
    ref_dir.mkdir()
    hyp_dir.mkdir()
    (ref_dir / "p1.json").write_text(
        json.dumps({"text": "虚构"}, ensure_ascii=False), encoding="utf-8"
    )
    (hyp_dir / "p1.json").write_text(
        json.dumps({"raw_text": "虚构", "status": "succeeded"}, ensure_ascii=False),
        encoding="utf-8",
    )
    out = tmp_path / "评估.json"
    root = Path(__file__).resolve().parents[2]
    completed = subprocess.run(
        [
            sys.executable,
            str(root / "scripts" / "eval_ocr.py"),
            "--references",
            str(ref_dir),
            "--hypotheses",
            str(hyp_dir),
            "--json-out",
            str(out),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert json.loads(out.read_text(encoding="utf-8"))["pages_evaluated"] == 1
