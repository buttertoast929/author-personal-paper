"""OCR 规范化、双源合并、Provider 配置接口的纯单元测试（绝不调用外部网络）。"""

from __future__ import annotations

from pathlib import Path

from app.core.config import Settings
from app.services.ocr.normalization import (
    extract_uncertain_marks,
    merge_two_texts,
    normalize_text,
    parse_structured_model_text,
    to_mohe_page_json,
)
from app.services.ocr.providers.glm import GlmOcrProvider
from app.services.ocr.providers.qwen import QwenOcrProvider
from app.services.ocr.registry import list_provider_statuses


def test_mark_normalization_and_structured_parse_never_fabricate_confidence_or_bbox() -> (
    None
):
    text = normalize_text("页面标题\r\n正文有⟦疑问⟧和▢▢。\r\n~~划去~~保留。\r\n")
    assert text == "页面标题\n正文有⟦疑问⟧和▢▢。\n~~划去~~保留。"
    marks = extract_uncertain_marks(text)
    assert {"text": "疑问", "kind": "uncertain"} in marks
    assert {"text": "▢▢", "kind": "unreadable"} in marks
    assert all(item["text"] != "划去" for item in marks)
    raw, blocks, mode = parse_structured_model_text(
        '```json\n{"page_type":"mixed","segments":[{"idx":1,"kind":"title","text":"虚构标题"},{"idx":2,"kind":"body","text":"虚构正文⟦字⟧"}]}\n```'
    )
    assert mode == "json_segments"
    assert raw == "虚构标题\n\n虚构正文⟦字⟧"
    assert blocks is not None and len(blocks) == 2
    assert blocks[1]["kind"] == "body" and "bbox" not in blocks[1]
    assert "confidence" not in str(blocks)
    plain_raw, plain_blocks, plain_mode = parse_structured_model_text(
        "不是 JSON 的虚构文本"
    )
    assert (
        plain_raw == "不是 JSON 的虚构文本"
        and plain_blocks is None
        and plain_mode == "plain_text_fallback"
    )


def test_dual_model_merge_marks_differences_without_overwriting_candidates() -> None:
    left, right, merged = merge_two_texts(
        "虚构第一行\n虚构候选甲\n虚构最后一行", "虚构第一行\n虚构候选乙\n虚构最后一行"
    )
    assert left == "虚构第一行\n虚构候选甲\n虚构最后一行"
    assert right == "虚构第一行\n虚构候选乙\n虚构最后一行"
    assert merged == "虚构第一行\n虚构候选⟦甲/乙⟧\n虚构最后一行"
    _, _, missing = merge_two_texts("虚构甲\n共同", "共同")
    assert "⟦虚构甲⟧" in missing


def test_mohe_export_only_copies_present_real_coordinates_and_confidence() -> None:
    local = to_mohe_page_json(
        page_id="虚构页_001",
        image_name="虚构 页.png",
        provider="local",
        model="m1",
        model_version="v1",
        prompt_version=None,
        raw_text="虚构本地文字",
        blocks=[
            {
                "id": "line-1",
                "text": "虚构本地文字",
                "bbox": [1.5, 2.5, 3.5, 4.5],
                "points": [[1.5, 2.5], [3.5, 2.5], [3.5, 4.5], [1.5, 4.5]],
                "coordinate_source": "rapidocr",
                "confidence": 0.9876,
            }
        ],
        run_id="run-local",
    )
    assert local["merged_text"] == "虚构本地文字"
    assert local["blocks"][0]["bbox"] == [1.5, 2.5, 3.5, 4.5]
    assert local["blocks"][0]["conf"] == 0.9876
    remote = to_mohe_page_json(
        page_id="虚构页_001",
        image_name="虚构 页.png",
        provider="qwen",
        model="qwen3.5-ocr",
        model_version=None,
        prompt_version="handwriting_zh_v1",
        raw_text="虚构远程文字",
        blocks=[{"id": "seg-1", "text": "虚构远程文字", "kind": "body"}],
        run_id="run-remote",
    )
    assert "bbox" not in remote["blocks"][0] and "conf" not in remote["blocks"][0]
    assert "bbox_approx" not in remote["blocks"][0]


def test_external_models_default_to_config_interface_off_and_official_model_names(
    monkeypatch,
) -> None:
    # 默认设置：外部开关关闭、无 Key、不可用；不猜测调用 Qwen/GLM。
    settings = Settings(
        environment="test",
        ocr_enable_external=False,
        ocr_qwen_api_key=None,
        ocr_glm_api_key=None,
    )
    statuses = {item.key: item for item in list_provider_statuses(settings)}
    assert statuses["qwen"].available is False and statuses["qwen"].is_external is True
    assert statuses["glm"].available is False
    assert statuses["mock"].available is False
    assert statuses["qwen"].model == "qwen3-vl-plus"
    assert statuses["glm"].model == "glm-4.6v"

    settings.ocr_enable_external = True
    settings.ocr_qwen_api_key = "synthetic-test-key"  # 仅内存虚构值，不是真凭据
    settings.ocr_glm_api_key = "synthetic-glm-key"
    qwen = QwenOcrProvider(settings)
    glm = GlmOcrProvider(settings)
    assert qwen.check_availability() == (True, None)
    assert glm.check_availability() == (True, None)

    tiny = Path(__file__).parent / "_fictional_ocr_gate.png"
    tiny.write_bytes(b"\x89PNG\r\n\x1a\nsynthetic")
    try:
        endpoint, payload, headers = qwen.build_request(tiny, "image/png", "虚构提示词")
        assert (
            endpoint
            == "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
        )
        assert payload["model"] == "qwen3-vl-plus"
        content = payload["messages"][0]["content"]
        assert content[1] == {"type": "text", "text": "虚构提示词"}
        assert content[0]["image_url"]["url"].startswith("data:image/png;base64,")
        assert content[0]["min_pixels"] == 3072
        assert payload["response_format"]["type"] == "json_schema"
        assert payload["response_format"]["json_schema"]["strict"] is True
        schema = payload["response_format"]["json_schema"]["schema"]
        assert (
            "page_id" in schema["properties"]
            and schema["additionalProperties"] is False
        )
        assert headers["Authorization"] == "Bearer synthetic-test-key"
        assert qwen.get_config_status().model_dump().get("api_key") is None
        endpoint_g, payload_g, _ = glm.build_request(tiny, "image/png", "虚构提示词")
        assert endpoint_g == "https://open.bigmodel.cn/api/paas/v4/chat/completions"
        assert payload_g["model"] == "glm-4.6v"
        assert payload_g["messages"][0]["content"][0]["type"] == "image_url"
    finally:
        tiny.unlink(missing_ok=True)
