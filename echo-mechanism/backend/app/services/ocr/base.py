"""统一 OCR Provider 接口与错误分类。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, ClassVar

from app.core.config import Settings
from app.services.ocr.schemas import OcrProviderOutput, OcrProviderStatusOut


class OcrProviderError(Exception):
    def __init__(
        self, error_type: str, message: str, *, raw_response: str | None = None
    ) -> None:
        super().__init__(message)
        self.error_type = error_type
        self.message = message
        self.raw_response = raw_response


class OcrProviderTimeout(OcrProviderError):
    def __init__(
        self, message: str = "识别超时；未写入结果，已有识别/人工校对保持不变。"
    ) -> None:
        super().__init__("timeout", message)


class OcrProviderUnavailable(OcrProviderError):
    def __init__(self, message: str) -> None:
        super().__init__("provider_unavailable", message)


class OcrProvider(ABC):
    key: str
    label: str
    is_external: bool = False
    costs_may_apply: bool = False
    requires_confirmation: bool = False
    requires_external_basis: bool = False
    supports_images: ClassVar[tuple[str, ...]] = (
        "image/png",
        "image/jpeg",
        "image/webp",
    )

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def model_info(self) -> tuple[str, str | None]:
        """返回 (model, model_version)。"""

        return "unknown", None

    def check_availability(self) -> tuple[bool, str | None]:
        return False, "该 Provider 尚未配置。"

    def _is_configured(self) -> bool:
        return self.check_availability()[0]

    def get_config_status(self) -> OcrProviderStatusOut:
        available, reason = self.check_availability()
        model, version = self.model_info()
        return OcrProviderStatusOut(
            key=self.key,
            label=self.label,
            available=available,
            configured=self._is_configured(),
            reason=reason,
            model=model,
            model_version=version,
            is_external=self.is_external,
            costs_may_apply=self.costs_may_apply,
            supports_images=list(self.supports_images),
            requires_confirmation=self.requires_confirmation,
            requires_external_basis=self.requires_external_basis,
        )

    @abstractmethod
    def recognize(
        self,
        image_path: Path,
        *,
        media_type: str,
        page_id: str,
        region_id: str | None,
        region_ordinal: int | None,
        prompt: str,
        prompt_version: str,
    ) -> OcrProviderOutput:
        """执行一次单页/分区识别。实现不得写 Echo 数据库或改动输入图片。"""

    def debug_summary(self) -> dict[str, Any]:
        """仅返回可由前端/日志看到的非秘密配置摘要。"""

        return self.get_config_status().model_dump()
