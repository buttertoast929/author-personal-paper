"""OCR 识别运行与 Provider 状态的请求/响应 schema。"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from app.schemas.common import ApiModel, AuthorOut, UtcDatetime

OcrSourceType = Literal["page", "original", "region"]
OcrRunStatus = Literal["succeeded", "failed", "timeout"]


class ArchiveOcrRunOut(ApiModel):
    id: uuid.UUID
    archive_page_id: uuid.UUID
    archive_file_id: uuid.UUID
    input_sha256: str
    input_media_type: str
    source_type: OcrSourceType
    page_id: str
    region_id: str | None
    region_ordinal: int | None
    version_no: int
    provider: str
    model: str
    model_version: str | None
    prompt_version: str | None
    raw_text: str
    raw_response: str | None
    blocks: list[dict[str, Any]] | None
    uncertain_marks: list[dict[str, str]]
    confidence: float | None
    structured_result: dict[str, Any] | None = None
    status: OcrRunStatus
    error_type: str | None
    error_message: str | None
    external_confirmed: bool
    external_processing_basis: str | None
    started_at: UtcDatetime
    finished_at: UtcDatetime | None
    created_by: AuthorOut | None
    created_at: UtcDatetime


class OcrProviderStatusOut(ApiModel):
    key: str
    label: str
    available: bool
    configured: bool
    reason: str | None = None
    model: str
    model_version: str | None = None
    is_external: bool
    costs_may_apply: bool
    supports_images: list[str]
    requires_confirmation: bool
    requires_external_basis: bool


class ArchiveOcrRecognitionRequest(ApiModel):
    provider: str | None = Field(default=None, max_length=32)
    source_type: OcrSourceType = "page"
    region_file_id: uuid.UUID | None = None
    external_confirmed: bool = False
    external_processing_basis: str | None = Field(default=None, max_length=1000)

    @field_validator("provider")
    @classmethod
    def clean_provider(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip().lower()
        return value or None

    @field_validator("external_processing_basis")
    @classmethod
    def clean_basis(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @model_validator(mode="after")
    def check_region(self) -> ArchiveOcrRecognitionRequest:
        if self.source_type == "region" and self.region_file_id is None:
            raise ValueError("识别当前分区必须指定 region_file_id。")
        if self.source_type != "region" and self.region_file_id is not None:
            raise ValueError("只有识别分区时才能提供 region_file_id。")
        if self.external_confirmed and not self.external_processing_basis:
            raise ValueError("确认外部处理时必须填写外部处理授权依据。")
        return self
