"""Echo OCR 结果规范化：模型文本、段落标记、墨河兼容格式。"""

from __future__ import annotations

import json
import re
from typing import Any

PROMPT_VERSION = "handwriting_zh_v1"

_UNCERTAIN = re.compile(r"⟦([^⟦⟧]+)⟧")
_UNREADABLE = re.compile(r"▢+")


def normalize_text(value: str) -> str:
    """只做传输层清理；保留原文标点、换行、错别字、繁体与所有校对标记。"""

    value = value.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in value.split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def extract_uncertain_marks(text: str) -> list[dict[str, str]]:
    """从墨河约定标记提取提示；不删改 raw_text。`~~` 是原文划线，不算不确定。"""

    marks: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for match in _UNCERTAIN.finditer(text):
        value = match.group(1).strip()
        if value and ("uncertain", value) not in seen:
            seen.add(("uncertain", value))
            marks.append({"text": value, "kind": "uncertain"})
    for match in _UNREADABLE.finditer(text):
        value = match.group(0)
        if ("unreadable", value) not in seen:
            seen.add(("unreadable", value))
            marks.append({"text": value, "kind": "unreadable"})
    return marks


def _strip_code_fence(value: str) -> str:
    value = value.strip()
    if value.startswith("```"):
        value = re.sub(r"^```(?:json)?\s*", "", value, count=1, flags=re.IGNORECASE)
        value = re.sub(r"\s*```$", "", value, count=1)
    return value.strip()


def parse_structured_model_text(
    content: str,
) -> tuple[str, list[dict[str, Any]] | None, str]:
    """区分模型原始响应与结构化解析结果。

    返回 (规范化 raw_text, blocks, parse_mode)。
    支持墨河推荐的 page_type/segments[{idx,kind,text}] JSON、带 raw_text 的 JSON，
    或普通文本降级。降级不伪造 bbox/conf；仅保留模型明确提供的坐标。
    """

    cleaned = _strip_code_fence(content)
    parsed: Any = None
    try:
        parsed = json.loads(cleaned)
    except (json.JSONDecodeError, ValueError):
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start >= 0 and end > start:
            try:
                parsed = json.loads(cleaned[start : end + 1])
            except (json.JSONDecodeError, ValueError):
                parsed = None
    if isinstance(parsed, dict) and isinstance(parsed.get("segments"), list):
        blocks: list[dict[str, Any]] = []
        texts: list[str] = []
        for index, segment in enumerate(parsed["segments"], start=1):
            if not isinstance(segment, dict) or not isinstance(
                segment.get("text"), str
            ):
                continue
            text = normalize_text(segment["text"])
            if not text:
                continue
            block: dict[str, Any] = {"id": f"seg-{index}", "text": text}
            if isinstance(segment.get("kind"), str) and segment["kind"].strip():
                block["kind"] = segment["kind"].strip()[:32]
            # LLM 如明确给出坐标则保留；通常旧提示词 segments 无 bbox，不补。
            if isinstance(segment.get("bbox"), list) and segment["bbox"]:
                block["bbox"] = segment["bbox"]
                block["coordinate_source"] = "model"
            blocks.append(block)
            texts.append(text)
        raw_text = normalize_text("\n\n".join(texts))
        return raw_text, blocks, "json_segments"
    if isinstance(parsed, dict) and isinstance(parsed.get("raw_text"), str):
        raw_text = normalize_text(parsed["raw_text"])
        return raw_text, None, "json_raw_text"
    raw_text = normalize_text(content)
    return raw_text, None, "plain_text_fallback"


def merge_line(a: str, b: str) -> str:
    """逐字符合并两份识别结果；与墨河 import_pages.merge_line 的分歧标记约定一致。

    相同处直接保留；一方不同的字符用 `⟦左/右⟧`，删除为 `⟦左/⟧`，插入为 `⟦/右⟧`。
    """

    if a == b:
        return a
    from difflib import SequenceMatcher

    out: list[str] = []
    matcher = SequenceMatcher(a=a, b=b, autojunk=False)
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == "equal":
            out.append(a[i1:i2])
        elif op == "replace":
            out.append(f"⟦{a[i1:i2]}/{b[j1:j2]}⟧")
        elif op == "delete":
            out.append(f"⟦{a[i1:i2]}/⟧")
        elif op == "insert":
            out.append(f"⟦/{b[j1:j2]}⟧")
    return "".join(out)


def merge_two_texts(
    left_text: str,
    right_text: str,
    *,
    left_label: str = "qwen",
    right_label: str = "glm",
) -> tuple[str, str, str]:
    """按行对齐两份结果并逐字符合并；复用墨河 import_pages.merge_line/merge_two 逻辑。

    预留双模型交叉识别；本轮不自动调用两个付费模型。`left_label`/`right_label`
    仅为调用兼容保留，旧墨河标记本身不写来源名。空行按旧逻辑不参与行对齐。
    """

    from difflib import SequenceMatcher

    _ = (left_label, right_label)
    left = [line for line in left_text.splitlines() if line.strip()]
    right = [line for line in right_text.splitlines() if line.strip()]
    merged: list[str] = []
    matcher = SequenceMatcher(a=left, b=right, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        a, b = left[i1:i2], right[j1:j2]
        if tag == "equal":
            merged.extend(a)
        elif tag == "delete":
            merged.extend(f"⟦{value}⟧" for value in a)
        elif tag == "insert":
            merged.extend(f"⟦{value}⟧" for value in b)
        else:
            for first, second in zip(a, b, strict=False):
                merged.append(
                    merge_line(first, second)
                    if first and second
                    else f"⟦{first or second}⟧"
                )
            # 行数不同时保留较长一侧的剩余行，风格与旧 merge_two 的 replace 分支一致。
            if len(a) > len(b):
                merged.extend(f"⟦{value}⟧" for value in a[len(b) :])
            elif len(b) > len(a):
                merged.extend(f"⟦{value}⟧" for value in b[len(a) :])
    return "\n".join(left), "\n".join(right), "\n".join(merged)


def to_mohe_page_json(
    *,
    page_id: str,
    image_name: str,
    provider: str,
    model: str,
    model_version: str | None,
    prompt_version: str | None,
    raw_text: str,
    blocks: list[dict[str, Any]] | None,
    run_id: str,
) -> dict[str, Any]:
    """导出为墨河 import_pages 可接受的 page JSON 形状（不写文件）。"""

    exported_blocks: list[dict[str, Any]] = []
    for index, source in enumerate(blocks or [], start=1):
        if not isinstance(source, dict) or not isinstance(source.get("text"), str):
            continue
        block: dict[str, Any] = {
            "id": str(source.get("id") or f"echo-{index}"),
            "text": source["text"],
        }
        if "bbox" in source:
            block["bbox"] = source["bbox"]
        if "points" in source:
            block["points"] = source["points"]
        if "confidence" in source and isinstance(source["confidence"], (int, float)):
            block["conf"] = source["confidence"]
        if source.get("coordinate_source"):
            block["coordinate_source"] = source["coordinate_source"]
        if "kind" in source:
            block["kind"] = source["kind"]
        exported_blocks.append(block)
    return {
        "page_id": page_id,
        "image": image_name,
        "source": f"echo-ocr:{provider}:{model}",
        "blocks": exported_blocks,
        "merged_text": raw_text,
        "meta": {
            "echo_ocr_run_id": run_id,
            "provider": provider,
            "model": model,
            "model_version": model_version,
            "prompt_version": prompt_version,
        },
    }
