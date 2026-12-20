"""OCR Provider 输出契约；HTTP 请求/响应 schema 见 app.schemas.archive_ocr。"""

from __future__ import annotations

from typing import Any

from pydantic import Field

from app.schemas.archive_ocr import (
    ArchiveOcrRecognitionRequest,
    ArchiveOcrRunOut,
    OcrProviderStatusOut,
)
from app.schemas.common import ApiModel

__all__ = [
    "ArchiveOcrRecognitionRequest",
    "ArchiveOcrRunOut",
    "OcrProviderOutput",
    "OcrProviderStatusOut",
]


class OcrProviderOutput(ApiModel):
    """Provider 返回的统一结果；Provider 不直接访问 DB。"""

    provider: str
    model: str
    model_version: str | None = None
    prompt_version: str | None = None
    raw_text: str
    raw_response: str | None = None
    blocks: list[dict[str, Any]] | None = None
    uncertain_marks: list[dict[str, str]] = Field(default_factory=list)
    confidence: float | None = None
    structured_result: dict[str, Any] | None = None
