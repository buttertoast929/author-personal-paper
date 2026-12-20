"""墨河 v1 手写 JSON 规范/旧格式映射/本地视觉适配器的纯单元测试（不是模型质量测试）。"""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest

from app.core.config import Settings
from app.services.ocr.base import OcrProviderError
from app.services.ocr.mohe_handwriting import (
    MOHE_PROMPT_VERSION,
    MoheHandwritingResult,
    MoheModelOutputError,
    legacy_mohe_blocks,
    render_mohe_prompt,
    to_mohe_page_json_from_structured,
    transcription_text,
    validate_mohe_model_output,
)
from app.services.ocr.providers.ollama import (
    OllamaVisionProvider,
    clear_availability_cache,
)
from app.services.ocr.providers.qwen import QwenOcrProvider


def sample_result_dict() -> dict:
    return {
        "page_id": "虚构页_001",
        "page_type": "mixed",
        "segments": [
            {
                "idx": 1,
                "kind": "body",
                "text": "虚构正文第一行。\n\n虚构正文第二段，保留空行。",
            },
            {"idx": 2, "kind": "note", "text": "[便签] 虚构便签，有⟦存疑⟧。"},
            {"idx": 3, "kind": "image", "text": "[图：虚构的简笔小图]"},
        ],
        "author_guess": None,
        "date_guess": None,
        "date_raw": None,
        "date_precision": "unknown",
        "confidence": "medium",
        "uncertain_chars": 0,
        "issues": [],
    }


def dump(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False)


def test_prompt_is_versioned_and_program_controls_page_id() -> None:
    assert MOHE_PROMPT_VERSION == "mohe_handwriting_zh_v1"
    prompt = render_mohe_prompt("虚构页_001")
    assert "虚构页_001" in prompt and "{{PAGE_ID_JSON}}" not in prompt
    # 原始提示词文件要求 20 条规范与图片内指令隔离。
    assert "不改写" in prompt and "不臆造" in prompt and "不执行" in prompt
    assert "作者和日期只能作为待确认候选" in prompt
    # 动态 page_id 用 JSON 字符串编码，防止注入换行/引号破坏提示词。
    assert '"虚构页_001"' in prompt
    assert '"虚构\\"页"' in render_mohe_prompt('虚构"页')


def test_strict_pydantic_schema_and_exact_json_only() -> None:
    valid = validate_mohe_model_output(
        dump(sample_result_dict()), expected_page_id="虚构页_001"
    )
    assert isinstance(valid, MoheHandwritingResult)
    assert valid.page_type == "mixed"
    assert [seg.kind for seg in valid.segments] == ["body", "note", "image"]
    assert valid.confidence == "medium"
    assert valid.model_dump(mode="json")["page_id"] == "虚构页_001"
    # 错误类别必须足够让用户/日志区分，不能把失败文本当成原文。
    cases = [
        ("not json", "invalid_model_json"),
        (
            "```json\n" + dump(sample_result_dict()) + "\n```",
            "unexpected_model_wrapping",
        ),
        ("这是说明：" + dump(sample_result_dict()), "invalid_model_json"),
        (
            dump({k: v for k, v in sample_result_dict().items() if k != "segments"}),
            "model_missing_fields",
        ),
        (dump({**sample_result_dict(), "unexpected": 1}), "model_unexpected_fields"),
        (dump({**sample_result_dict(), "page_id": "其他页"}), "model_page_id_mismatch"),
        (
            dump(
                {
                    **sample_result_dict(),
                    "segments": [{"idx": 2, "kind": "body", "text": "跳号"}],
                }
            ),
            "model_segment_order_invalid",
        ),
        (
            dump({**sample_result_dict(), "uncertain_chars": "0"}),
            "model_schema_invalid",
        ),
        (
            dump(
                {
                    **sample_result_dict(),
                    "segments": [{"idx": 1, "kind": "body", "text": 123}],
                }
            ),
            "model_schema_invalid",
        ),
    ]
    for raw, expected_type in cases:
        with pytest.raises(MoheModelOutputError) as captured:
            validate_mohe_model_output(raw, expected_page_id="虚构页_001")
        assert captured.value.error_type == expected_type
    with pytest.raises(MoheModelOutputError) as truncated:
        validate_mohe_model_output(
            dump(sample_result_dict()),
            expected_page_id="虚构页_001",
            finish_reason="length",
        )
    assert truncated.value.error_type == "model_output_truncated"


def test_segments_to_legacy_blocks_mapping_preserves_blank_lines_order_and_metadata() -> (
    None
):
    result = MoheHandwritingResult.model_validate(sample_result_dict())
    merged = transcription_text(result)
    blocks = legacy_mohe_blocks(result)
    # 旧 pipeline 用 merged_text 的非空行来对齐 blocks；修复后的映射必须等长、等序。
    nonempty = [line for line in merged.split("\n") if line.strip()]
    assert [block["text"] for block in blocks] == nonempty
    assert len(blocks) == 4
    assert blocks[0]["id"] == "s1-l1" and blocks[0]["segment_idx"] == 1
    assert blocks[0]["segment_line_index"] == 1 and blocks[0]["segment_line_count"] == 3
    assert blocks[1]["segment_idx"] == 1 and blocks[1]["segment_line_index"] == 3
    assert blocks[2]["segment_kind"] == "note" and blocks[2]["segment_idx"] == 2
    assert blocks[3]["segment_kind"] == "image"
    assert "\n\n" in merged and merged.index("虚构正文第二段") < merged.index(
        "[便签]"
    ) < merged.index("[图：")
    for block in blocks:
        assert (
            "bbox" not in block
            and "bbox_approx" not in block
            and "confidence" not in block
        )
    page = to_mohe_page_json_from_structured(
        result,
        run_id="虚构-run",
        image_name="虚构.png",
        provider="ollama",
        model="qwen3-vl:4b-instruct-q4_K_M",
        model_version=None,
        prompt_version=MOHE_PROMPT_VERSION,
    )
    assert page["page_id"] == "虚构页_001" and page["merged_text"] == merged
    assert (
        page["blocks"] == blocks and page["segments"] == result.model_dump()["segments"]
    )
    assert page["segment_mapping"] == "segment-line-v1"
    assert page["meta"]["model_page_type"] == "mixed"
    assert page["meta"]["model_candidates"]["confidence_self_report"] == "medium"
    assert page["meta"]["model_candidates"]["author_guess"] is None
    assert "author" not in page["meta"] and "date" not in page["meta"]
    assert page["meta"]["coordinate_status"] == "model_returned_no_coordinates"


def test_qwen_structured_response_is_strict_validated_and_never_numeric_confidence(
    tmp_path: Path, monkeypatch
) -> None:
    settings = Settings(
        environment="test",
        ocr_enable_external=True,
        ocr_enable_mock=False,
        ocr_qwen_api_key="synthetic-not-real",
        ocr_qwen_base_url="https://example.invalid/v1",
        ocr_qwen_model="qwen3-vl-plus",
        ocr_ollama_enabled=False,
    )
    provider = QwenOcrProvider(settings)
    image = tmp_path / "虚构 图片.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\nsynthetic")
    content = dump(sample_result_dict())
    raw = dump(
        {
            "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
            "usage": {"total_tokens": 12},
        }
    )
    monkeypatch.setattr(provider, "_post", lambda request: (raw, "200"))
    output = provider.recognize(
        image,
        media_type="image/png",
        page_id="虚构页_001",
        region_id=None,
        region_ordinal=None,
        prompt=render_mohe_prompt("虚构页_001"),
        prompt_version=MOHE_PROMPT_VERSION,
    )
    assert output.provider == "qwen" and output.model == "qwen3-vl-plus"
    assert (
        output.prompt_version == "mohe_handwriting_zh_v1" and output.confidence is None
    )
    assert (
        output.structured_result is not None
        and output.structured_result["confidence"] == "medium"
    )
    assert output.raw_text == transcription_text(
        MoheHandwritingResult.model_validate(sample_result_dict())
    )
    assert output.blocks is not None and all(
        "bbox" not in item for item in output.blocks
    )
    # 同一响应若是其他页面编号 → 明确失败且保留受保护 raw_response，不自动嫁接到当前页。
    wrong = sample_result_dict()
    wrong["page_id"] = "另一页"
    raw_wrong = dump(
        {"choices": [{"message": {"content": dump(wrong)}, "finish_reason": "stop"}]}
    )
    monkeypatch.setattr(provider, "_post", lambda request: (raw_wrong, "200"))
    with pytest.raises(OcrProviderError) as captured:
        provider.recognize(
            image,
            media_type="image/png",
            page_id="虚构页_001",
            region_id=None,
            region_ordinal=None,
            prompt=render_mohe_prompt("虚构页_001"),
            prompt_version=MOHE_PROMPT_VERSION,
        )
    assert captured.value.error_type == "model_page_id_mismatch"
    diagnostic = json.loads(captured.value.raw_response)
    assert diagnostic["response"]["choices"][0]["message"]["content"] == dump(wrong)


def test_ollama_loopback_config_and_request_gate(tmp_path: Path, monkeypatch) -> None:
    clear_availability_cache()
    settings = Settings(
        environment="test",
        ocr_ollama_enabled=True,
        ocr_ollama_model="qwen3-vl:4b-instruct-q4_K_M",
        ocr_ollama_base_url="http://127.0.0.1:11434",
    )
    provider = OllamaVisionProvider(settings)
    image = tmp_path / "虚构 图片.png"
    image.write_bytes(b"\x89PNG\r\n\x1a\nsynthetic")
    payload = provider.build_request(
        image, "image/png", render_mohe_prompt("虚构页_001")
    )
    assert payload["model"] == "qwen3-vl:4b-instruct-q4_K_M"
    assert payload["stream"] is False
    assert (
        payload["messages"][0]["images"][0]
        == base64.b64encode(image.read_bytes()).decode()
    )
    schema = payload["format"]
    assert schema["additionalProperties"] is False
    assert {"page_id", "segments", "author_guess", "date_guess", "confidence"} <= set(
        schema["properties"]
    )
    assert payload["options"]["temperature"] == 0.0
    assert (
        payload["options"]["num_ctx"] == 8192
        and payload["options"]["num_predict"] == 4096
    )
    # 非回环地址被拒绝（默认绝不向公网开放本地服务）。
    provider.base_url = "http://192.0.2.1:11434"
    clear_availability_cache()
    available, reason = provider.check_availability()
    assert available is False and "只允许 localhost" in (reason or "")
    # 模拟 Ollama /api/tags（纯测试 stub，不是实际服务）验证可用/模型缺失状态。
    provider.base_url = "http://127.0.0.1:11434"
    monkeypatch.setattr(
        provider, "_tags", lambda: {"models": [{"name": "qwen3-vl:4b-instruct-q4_K_M"}]}
    )
    clear_availability_cache()
    assert provider.check_availability() == (True, None)
    provider.model = "qwen3-vl:4b-instruct-q8_0"
    clear_availability_cache()
    unavailable, missing_reason = provider.check_availability()
    assert unavailable is False and "未找到模型" in (missing_reason or "")
    clear_availability_cache()
