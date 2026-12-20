"""独立 OCR 评估（标准字级编辑距离 CER + 换行/标记/时延/显存电测值汇总）。

本模块只做测量，不调用任何模型；不能把模型自报 confidence 当作准确率。
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

_UNCERTAIN = re.compile(r"⟦[^⟦⟧]+⟧")
_STRUCK = re.compile(r"~~[^~]+~~")


def _norm_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def edit_counts(reference: str, hypothesis: str) -> dict[str, int | float | None]:
    """返回标准 Levenshtein 替换/遗漏/多出字符数及 CER=errors/reference_chars。"""

    ref = _norm_newlines(reference)
    hyp = _norm_newlines(hypothesis)
    n, m = len(ref), len(hyp)
    if n == 0:
        return {
            "reference_chars": 0,
            "hypothesis_chars": m,
            "substitutions": 0 if m == 0 else None,
            "deletions": 0 if m == 0 else None,
            "insertions": 0 if m == 0 else m,
            "edit_distance": 0 if m == 0 else None,
            "cer": 0.0 if m == 0 else None,
        }
    # 每行记录 (cost, substitutions, deletions, insertions)；回溯用单字节 op。
    previous = [(j, 0, 0, j) for j in range(m + 1)]
    operations: list[bytearray] = [
        bytearray([2] * (m + 1))
    ]  # 1=diag/S, 2=up/D, 3=left/I
    operations[0][0] = 0
    for i in range(1, n + 1):
        current: list[tuple[int, int, int, int]] = [(i, 0, i, 0)]
        row = bytearray(m + 1)
        row[0] = 2
        for j in range(1, m + 1):
            if ref[i - 1] == hyp[j - 1]:
                cand = previous[j - 1]
                current.append(cand)
                row[j] = 0
                continue
            diag = previous[j - 1]
            up = previous[j]
            left = current[j - 1]
            sub_cost = diag[0] + 1
            del_cost = up[0] + 1
            ins_cost = left[0] + 1
            best = min(sub_cost, del_cost, ins_cost)
            if best == sub_cost:
                current.append((best, diag[1] + 1, diag[2], diag[3]))
                row[j] = 1
            elif best == del_cost:
                current.append((best, up[1], up[2] + 1, up[3]))
                row[j] = 2
            else:
                current.append((best, left[1], left[2], left[3] + 1))
                row[j] = 3
        previous = current
        operations.append(row)
    cost, substitutions, deletions, insertions = previous[m]
    return {
        "reference_chars": n,
        "hypothesis_chars": m,
        "substitutions": substitutions,
        "deletions": deletions,
        "insertions": insertions,
        "edit_distance": cost,
        "cer": round(cost / n, 6),
    }


def text_metrics(reference: str, hypothesis: str) -> dict[str, Any]:
    ref = _norm_newlines(reference)
    hyp = _norm_newlines(hypothesis)
    metrics = edit_counts(ref, hyp)
    ref_lines, hyp_lines = ref.split("\n"), hyp.split("\n")
    metrics.update(
        {
            "newlines_reference": ref.count("\n"),
            "newlines_hypothesis": hyp.count("\n"),
            "newline_delta": hyp.count("\n") - ref.count("\n"),
            "blank_lines_reference": sum(1 for line in ref_lines if not line.strip()),
            "blank_lines_hypothesis": sum(1 for line in hyp_lines if not line.strip()),
            "paragraph_separators_reference": len(re.findall(r"\n[ \t]*\n", ref)),
            "paragraph_separators_hypothesis": len(re.findall(r"\n[ \t]*\n", hyp)),
            "newline_count_preserved": ref.count("\n") == hyp.count("\n"),
            "unreadable_placeholders_hypothesis": hyp.count("▢"),
            "uncertain_markers_hypothesis": len(_UNCERTAIN.findall(hyp)),
            "struck_markers_hypothesis": len(_STRUCK.findall(hyp)),
            "unreadable_placeholders_reference": ref.count("▢"),
            "uncertain_markers_reference": len(_UNCERTAIN.findall(ref)),
        }
    )
    return metrics


def _segments_text(value: dict[str, Any]) -> str | None:
    """读取标准结果/MoheHandwritingResult/raw `{text}` 三种参考形态。"""

    segments = value.get("segments")
    if isinstance(segments, list):
        texts: list[str] = []
        for item in segments:
            if not isinstance(item, dict) or not isinstance(item.get("text"), str):
                return None
            texts.append(item["text"])
        return "\n\n".join(texts)
    if isinstance(value.get("text"), str):
        return value["text"]
    return None


def extract_hypothesis(
    payload: dict[str, Any],
) -> tuple[str | None, bool, float | None]:
    """从 Echo run JSON / 标准结果 JSON 提取正文；返回 (text, failed, duration_seconds)。"""

    if payload.get("status") in {"failed", "timeout"}:
        return None, True, _duration(payload)
    structured = payload.get("structured_result")
    if isinstance(structured, dict) and _segments_text(structured) is not None:
        return _segments_text(structured), False, _duration(payload)
    if _segments_text(payload) is not None:
        return _segments_text(payload), False, _duration(payload)
    if isinstance(payload.get("raw_text"), str):
        return payload["raw_text"], False, _duration(payload)
    return None, True, _duration(payload)


def _duration(payload: dict[str, Any]) -> float | None:
    start, end = payload.get("started_at"), payload.get("finished_at")
    if not isinstance(start, str) or not isinstance(end, str):
        return None
    try:
        return max(
            0.0,
            (
                datetime.fromisoformat(end) - datetime.fromisoformat(start)
            ).total_seconds(),
        )
    except ValueError:
        return None


def evaluate_dataset(
    references: dict[str, dict[str, Any]],
    hypotheses: dict[str, dict[str, Any]],
    telemetry: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """逐页 + 汇总评估。缺少假设/失败页计入 failure，不假装 CER=0。"""

    telemetry = telemetry or {}
    per_page: list[dict[str, Any]] = []
    totals = {
        key: 0
        for key in ("reference_chars", "substitutions", "deletions", "insertions")
    }
    failures = 0
    preserved = 0
    total_manual = 0.0
    peak_values: list[float] = []
    durations: list[float] = []
    for page_id, ref_payload in references.items():
        ref_text = _segments_text(ref_payload)
        row: dict[str, Any] = {"page_id": page_id}
        if ref_text is None:
            row.update(
                {
                    "status": "invalid_reference",
                    "error": "参考文件缺少 segments/text 字符串",
                }
            )
            failures += 1
            per_page.append(row)
            continue
        hyp_payload = hypotheses.get(page_id)
        if hyp_payload is None:
            row.update({"status": "missing_hypothesis", "cer": None})
            failures += 1
            per_page.append(row)
            continue
        hyp_text, failed, duration = extract_hypothesis(hyp_payload)
        if failed or hyp_text is None:
            row.update({"status": "failed", "cer": None})
            failures += 1
            per_page.append(row)
            continue
        metrics = text_metrics(ref_text, hyp_text)
        row.update(metrics)
        row["status"] = "evaluated"
        for key in totals:
            totals[key] += int(metrics.get(key) or 0)
        preserved += int(bool(metrics["newline_count_preserved"]))
        if duration is not None:
            durations.append(duration)
        t = telemetry.get(page_id, {})
        if isinstance(t.get("peak_vram_mb"), (int, float)):
            row["peak_vram_mb"] = float(t["peak_vram_mb"])
            peak_values.append(row["peak_vram_mb"])
        if isinstance(t.get("manual_correction_seconds"), (int, float)):
            row["manual_correction_seconds"] = float(t["manual_correction_seconds"])
            total_manual += row["manual_correction_seconds"]
        per_page.append(row)
    total_ref = totals["reference_chars"]
    total_errors = totals["substitutions"] + totals["deletions"] + totals["insertions"]
    return {
        "definition": "CER = (substitutions+deletions+insertions)/reference_chars，按原字符计含标点/换行；没有先删空白。",
        "pages_total": len(references),
        "pages_evaluated": len(references) - failures,
        "failures": failures,
        "totals": totals,
        "aggregate_cer": round(total_errors / total_ref, 6) if total_ref else None,
        "newline_preserved_pages": preserved,
        "peak_vram_mb_max_measured": max(peak_values) if peak_values else None,
        "duration_seconds_total_measured": round(sum(durations), 3)
        if durations
        else None,
        "duration_seconds_mean_measured": round(sum(durations) / len(durations), 3)
        if durations
        else None,
        "manual_correction_seconds_total": round(total_manual, 2)
        if total_manual
        else None,
        "per_page": per_page,
    }


def load_json_dir(directory: Path) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for path in sorted(directory.glob("*.json")):
        value = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(value, dict):
            result[path.stem] = value
    return result
