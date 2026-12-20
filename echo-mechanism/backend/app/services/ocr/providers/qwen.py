"""通义千问视觉/OCR Provider（官方 OCR 模型，外部调用默认关闭）。"""

from __future__ import annotations

from app.services.ocr.providers.openai_compat import OpenAICompatibleVisionProvider


class QwenOcrProvider(OpenAICompatibleVisionProvider):
    key = "qwen"
    label = "千问视觉 OCR（阿里云百炼）"
    env_prefix = "ocr_qwen"
    default_model = "qwen3-vl-plus"
    supports_json_schema = True
