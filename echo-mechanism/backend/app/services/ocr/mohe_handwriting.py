"""墨河计划中文手写 JSON 结果：Pydantic 严格校验、提示词渲染与旧格式无损适配。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.services.ocr.normalization import extract_uncertain_marks, normalize_text

MOHE_PROMPT_VERSION = "mohe_handwriting_zh_v1"
MOHE_PROMPT_PATH = (
    Path(__file__).resolve().parent / "prompts" / "mohe_handwriting_zh_v1.txt"
)
_PAGE_ID_TOKEN = "{{PAGE_ID_JSON}}"

SegmentKind = Literal["body", "title", "note", "comment", "message", "image"]
PageType = Literal["text", "mixed", "image", "blank"]
DatePrecision = Literal["day", "month", "year", "unknown"]
SelfConfidence = Literal["high", "medium", "low", "unknown"]


class MoheSegment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    idx: int = Field(ge=1)
    kind: SegmentKind
    text: str


class MoheHandwritingResult(BaseModel):
    """墨河 mohe_handwriting_zh_v1 的正式结构化契约（所有字段必填，可空字段显式 null）。"""

    model_config = ConfigDict(extra="forbid", strict=True)

    page_id: str
    page_type: PageType
    segments: list[MoheSegment]
    author_guess: str | None
    date_guess: str | None
    date_raw: str | None
    date_precision: DatePrecision
    confidence: SelfConfidence
    uncertain_chars: int = Field(ge=0)
    issues: list[str]


class MoheModelOutputError(Exception):
    """校验失败；错误类型分类给历史，诊断正文只进受保护的 raw_response。"""

    def __init__(self, error_type: str, message: str) -> None:
        super().__init__(message)
        self.error_type = error_type
        self.message = message


def load_mohe_prompt_template() -> str:
    return MOHE_PROMPT_PATH.read_text(encoding="utf-8").strip()


def render_mohe_prompt(page_id: str) -> str:
    """把程序控制的 page_id 注入版本化提示词；不让模型自己决定保存目标。"""

    template = load_mohe_prompt_template()
    if template.count(_PAGE_ID_TOKEN) != 1:
        raise RuntimeError("mohe_handwriting_zh_v1 提示词缺少唯一 PAGE_ID 占位符。")
    return template.replace(_PAGE_ID_TOKEN, json.dumps(page_id, ensure_ascii=False))


def _strict_json_parse(content: str) -> dict[str, Any]:
    stripped = (content or "").strip()
    if not stripped:
        raise MoheModelOutputError("empty_model_output", "模型没有返回任何 JSON 文本。")
    if stripped.startswith("```"):
        raise MoheModelOutputError(
            "unexpected_model_wrapping",
            "模型返回了 Markdown 代码围栏/说明，不是约定的纯 JSON；不得当成已确认 OCR 原文。",
        )
    try:
        parsed = json.loads(stripped)
    except (json.JSONDecodeError, ValueError) as error:
        raise MoheModelOutputError(
            "invalid_model_json",
            "模型输出不是有效 JSON（可能含说明文字或 JSON 损坏）；不得当成已确认 OCR 原文。",
        ) from error
    if not isinstance(parsed, dict):
        raise MoheModelOutputError("invalid_model_json", "模型 JSON 顶层必须是对象。")
    return parsed


def validate_mohe_model_output(
    content: str, *, expected_page_id: str, finish_reason: str | None = None
) -> MoheHandwritingResult:
    """严格校验模型 JSON：有效/缺失/额外字段/页面编号/段序/截断/结构类型。"""

    if finish_reason and finish_reason.lower() in {
        "length",
        "max_tokens",
        "max_output_tokens",
    }:
        raise MoheModelOutputError(
            "model_output_truncated",
            "模型输出触发长度上限（finish_reason=length），可能被截断；不得当成已确认 OCR 原文。",
        )
    raw = _strict_json_parse(content)
    expected_keys = set(MoheHandwritingResult.model_fields)
    missing = [key for key in MoheHandwritingResult.model_fields if key not in raw]
    if missing:
        raise MoheModelOutputError(
            "model_missing_fields", f"模型 JSON 缺少必填字段：{', '.join(missing)}。"
        )
    unexpected = sorted(set(raw) - expected_keys)
    if unexpected:
        raise MoheModelOutputError(
            "model_unexpected_fields",
            f"模型 JSON 含未预期字段/说明：{', '.join(unexpected[:10])}。",
        )
    actual_page = raw.get("page_id")
    if not isinstance(actual_page, str) or actual_page != expected_page_id:
        raise MoheModelOutputError(
            "model_page_id_mismatch",
            "模型输出的 page_id 与当前请求页面编号不一致；拒绝关联/保存该结果到任何页面。",
        )
    segments = raw.get("segments")
    if isinstance(segments, list):
        for expected_idx, item in enumerate(segments, start=1):
            if not isinstance(item, dict):
                raise MoheModelOutputError(
                    "model_schema_invalid", "segments 的每一项必须是 JSON 对象。"
                )
            idx = item.get("idx")
            if type(idx) is not int or idx != expected_idx:
                raise MoheModelOutputError(
                    "model_segment_order_invalid",
                    "segments 的 idx 必须从 1 开始严格连续递增，且不能重排、重复或跳号。",
                )
    try:
        return MoheHandwritingResult.model_validate(raw)
    except ValidationError as error:
        raise MoheModelOutputError(
            "model_schema_invalid",
            f"模型 JSON 不符合 mohe_handwriting_zh_v1 结构约束（{len(error.errors())} 项校验失败）。",
        ) from error


def transcription_text(result: MoheHandwritingResult) -> str:
    """供显示/检索的规范拼接：保留每段全部原文与内部换行，以空行分隔 segments。"""

    return normalize_text("\n\n".join(segment.text for segment in result.segments))


def legacy_mohe_blocks(result: MoheHandwritingResult) -> list[dict[str, Any]]:
    """把多行 segments 映射为旧墨河可用的**行级 blocks**，并保留段号/kind/行位。

    旧墨河 `pipeline.load_record` 用 `nonempty_lines(merged_text)[i]` 对齐 blocks[i]。
    这里只在非空行上建立 block，且 `merged_text = "\\n\\n".join(segment.text)` 保留空行；
    因此 `nonempty_lines(merged_text)` 与 blocks 一一按序对齐。原始多行段落和空行仍在
    top-level `segments` 与原始 structured_result 中，不删减、不重排。
    模型没有真实坐标，故 block 不含 bbox、bbox_approx、真实点坐标或 numeric confidence。
    """

    blocks: list[dict[str, Any]] = []
    for segment in result.segments:
        lines = segment.text.split("\n")
        for line_index, line in enumerate(lines, start=1):
            if not line.strip():
                continue
            blocks.append(
                {
                    "id": f"s{segment.idx}-l{line_index}",
                    "text": line,
                    "segment_idx": segment.idx,
                    "segment_kind": segment.kind,
                    "segment_line_index": line_index,
                    "segment_line_count": len(lines),
                }
            )
    return blocks


def to_mohe_page_json_from_structured(
    result: MoheHandwritingResult,
    *,
    run_id: str,
    image_name: str,
    provider: str,
    model: str,
    model_version: str | None,
    prompt_version: str | None,
) -> dict[str, Any]:
    """无损+旧兼容的墨河 page JSON：行级 blocks + 完整 segments/candidates。"""

    merged_text = transcription_text(result)
    blocks = legacy_mohe_blocks(result)
    return {
        "page_id": result.page_id,
        "image": image_name,
        "source": f"echo-ocr:{provider}:{model}",
        "blocks": blocks,
        "merged_text": merged_text,
        # 旧 import_pages.normalize_json 优先取 blocks；额外保留完整原始段落映射。
        "segments": [segment.model_dump() for segment in result.segments],
        "segment_mapping": "segment-line-v1",
        "meta": {
            "echo_ocr_run_id": run_id,
            "provider": provider,
            "model": model,
            "model_version": model_version,
            "prompt_version": prompt_version,
            "model_page_type": result.page_type,
            "coordinate_status": "model_returned_no_coordinates",
            "model_candidates": {
                "author_guess": result.author_guess,
                "date_guess": result.date_guess,
                "date_raw": result.date_raw,
                "date_precision": result.date_precision,
                "confidence_self_report": result.confidence,
                "uncertain_chars": result.uncertain_chars,
                "issues": list(result.issues),
            },
        },
    }


def marks_from_result(result: MoheHandwritingResult) -> list[dict[str, str]]:
    return extract_uncertain_marks(transcription_text(result))
