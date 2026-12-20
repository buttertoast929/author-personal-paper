"""固定白名单 Provider 注册表：网页只能选择 key，不能传命令/模块路径。"""

from __future__ import annotations

from app.core.config import Settings
from app.services.ocr.base import OcrProvider, OcrProviderUnavailable
from app.services.ocr.providers.glm import GlmOcrProvider
from app.services.ocr.providers.local import LocalOcrProvider
from app.services.ocr.providers.mock import MockOcrProvider
from app.services.ocr.providers.ollama import OllamaVisionProvider
from app.services.ocr.providers.qwen import QwenOcrProvider
from app.services.ocr.schemas import OcrProviderStatusOut


def provider_classes() -> list[type[OcrProvider]]:
    return [
        LocalOcrProvider,
        OllamaVisionProvider,
        QwenOcrProvider,
        GlmOcrProvider,
        MockOcrProvider,
    ]


def build_providers(settings: Settings) -> list[OcrProvider]:
    return [provider_class(settings) for provider_class in provider_classes()]


def list_provider_statuses(settings: Settings) -> list[OcrProviderStatusOut]:
    return [provider.get_config_status() for provider in build_providers(settings)]


def get_provider(settings: Settings, key: str) -> OcrProvider:
    for provider in build_providers(settings):
        if provider.key == key:
            available, reason = provider.check_availability()
            if not available:
                raise OcrProviderUnavailable(reason or f"OCR Provider {key} 未配置。")
            return provider
    raise OcrProviderUnavailable(f"未知 OCR Provider：{key}")


def preferred_provider_key(settings: Settings) -> str | None:
    """默认优先本地真实引擎；外部模型必须由管理员显式选择，不自动兜底外发。"""

    for provider in build_providers(settings):
        if provider.key == "local":
            available, _ = provider.check_availability()
            if available:
                return provider.key
    # 本地视觉模型仍是本机处理；外部 qwen/glm 永不自动兜底。
    for provider in build_providers(settings):
        if provider.key == "ollama":
            available, _ = provider.check_availability()
            if available:
                return provider.key
    return None
