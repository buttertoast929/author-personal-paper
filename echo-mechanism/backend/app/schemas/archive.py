"""北秋漂流本档案导入的请求、预览与只读查询模型。"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import Field, field_validator

from app.schemas.archive_ocr import ArchiveOcrRunOut
from app.schemas.common import ApiModel, UtcDatetime
from app.schemas.origin import ContentTimeOut


class ArchiveImportRequest(ApiModel):
    """管理员指定本地 manifest、预处理输出目录与可选 OCR 校对数据目录。"""

    manifest_path: str = Field(min_length=1, max_length=2000)
    output_dir: str = Field(min_length=1, max_length=2000)
    input_dir: str | None = Field(default=None, max_length=2000)
    ocr_data_dir: str | None = Field(default=None, max_length=2000)

    @field_validator("manifest_path", "output_dir")
    @classmethod
    def required_path(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("请填写本地目录或 manifest 路径")
        return value

    @field_validator("input_dir", "ocr_data_dir")
    @classmethod
    def optional_path(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class ArchiveImportCommitRequest(ArchiveImportRequest):
    """确认导入必须携带对应预览的摘要，防止确认时已换成另一个清单。"""

    expected_manifest_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_preview_token: str = Field(pattern=r"^[0-9a-f]{64}$")


class ArchiveBoxOut(ApiModel):
    x: int
    y: int
    width: int
    height: int


class ArchiveFailureOut(ApiModel):
    page_index: int
    page_id: str | None
    source_file: str | None
    stage: str
    error_code: str
    message: str


class ArchivePreviewPageOut(ApiModel):
    page_index: int
    page_id: str
    source_file: str | None
    page_type: str | None
    classification_confidence: float | None
    region_count: int
    proofread_status: str
    historical_date: ContentTimeOut
    upstream_auth_label: str | None
    status: Literal["new", "duplicate"]
    existing_page_record_id: uuid.UUID | None = None


class ArchivePreviewOut(ApiModel):
    manifest_name: str
    manifest_sha256: str
    manifest_version: str
    preview_token: str
    total_pages: int
    new_pages: int
    duplicate_pages: int
    failed_pages: int
    pages: list[ArchivePreviewPageOut]
    failures: list[ArchiveFailureOut]


class ArchiveSourceOut(ApiModel):
    id: uuid.UUID
    operator_user_id: uuid.UUID | None
    manifest_name: str
    manifest_sha256: str
    manifest_version: str
    manifest_pages: int
    imported_pages: int
    duplicate_pages: int
    failed_pages: int
    created_at: UtcDatetime


class ArchiveImportDetailOut(ArchiveSourceOut):
    failures: list[ArchiveFailureOut]


class ArchiveSourceListOut(ApiModel):
    items: list[ArchiveSourceOut]
    total: int
    limit: int
    offset: int


class ArchiveFileOut(ApiModel):
    id: uuid.UUID
    role: str
    ordinal: int
    display_name: str
    media_type: str
    size_bytes: int
    sha256: str
    box: ArchiveBoxOut | None


class ArchiveTextOut(ApiModel):
    kind: str
    text: str
    blocks: list[Any] | None
    engine: str | None
    external_status: str | None
    upstream_updated_at: str | None
    created_at: UtcDatetime


class ArchivePageOut(ApiModel):
    id: uuid.UUID
    source_id: uuid.UUID
    page_id: str
    source_file: str
    processed_file: str
    page_type: str
    classification_confidence: float | None
    region_source: str
    region_count: int
    historical_date: ContentTimeOut
    proofread_status: str
    review_status: str
    authorization_status: str
    visibility: str
    upstream_ocr_status: str | None
    upstream_manual_review_status: str | None
    upstream_authorization_status: str | None
    upstream_auth_label: str | None
    created_at: UtcDatetime


class ArchivePageDetailOut(ArchivePageOut):
    manifest_name: str
    manifest_sha256: str
    classification_features: dict[str, Any] | None
    preprocess: dict[str, Any] | None
    files: list[ArchiveFileOut]
    ocr_raw: ArchiveTextOut | None
    ocr_current: ArchiveOcrRunOut | None = None
    proofread: ArchiveTextOut | None


class ArchivePageListOut(ApiModel):
    items: list[ArchivePageOut]
    total: int
    limit: int
    offset: int
