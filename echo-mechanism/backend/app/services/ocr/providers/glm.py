"""智谱 GLM 视觉 Provider（Chat Completions 图片输入，外部调用默认关闭）。"""

from __future__ import annotations

from app.services.ocr.providers.openai_compat import OpenAICompatibleVisionProvider


class GlmOcrProvider(OpenAICompatibleVisionProvider):
    key = "glm"
    label = "GLM 视觉模型复核（智谱开放平台）"
    env_prefix = "ocr_glm"
    default_model = "glm-4.6v"
