"""档案 OCR 人工校对工作台与不可变版本历史的请求/返回模型。"""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.archive import ArchivePageDetailOut
from app.schemas.archive_ocr import ArchiveOcrRunOut, OcrProviderStatusOut
from app.schemas.common import ApiModel, AuthorOut, UtcDatetime

ProofreadMarkKind = Literal["uncertain", "unreadable"]


class ArchiveProofreadMark(ApiModel):
    """对当前校对文本中一段字词的可追溯提示，不修改或猜补正文。"""

    text: str = Field(min_length=1, max_length=200)
    kind: ProofreadMarkKind

    @field_validator("text")
    @classmethod
    def non_blank_mark(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("标注文字不能为空")
        return value


class ArchiveProofreadContentRequest(ApiModel):
    text: str = Field(max_length=200000)
    notes: str | None = Field(default=None, max_length=2000)
    uncertain_marks: list[ArchiveProofreadMark] = Field(
        default_factory=list, max_length=50
    )
    # 可选关联：本次工作副本最初载入的 OCR run；不传/None 时保持旧客户端兼容。
    source_ocr_run_id: uuid.UUID | None = None

    @field_validator("notes")
    @classmethod
    def blank_notes_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("uncertain_marks")
    @classmethod
    def no_duplicate_marks(
        cls, value: list[ArchiveProofreadMark]
    ) -> list[ArchiveProofreadMark]:
        seen: set[tuple[str, str]] = set()
        for mark in value:
            key = (mark.text, mark.kind)
            if key in seen:
                raise ValueError("不确定/未识别标注不能重复")
            seen.add(key)
        return value


class ArchiveProofreadDraftRequest(ArchiveProofreadContentRequest):
    expected_version_no: int = Field(ge=0)


class ArchiveProofreadSubmitRequest(ArchiveProofreadContentRequest):
    expected_version_no: int = Field(ge=0)


class ArchiveProofreadRestoreRequest(ApiModel):
    expected_version_no: int = Field(ge=0)


class ArchiveProofreadRevisionOut(ApiModel):
    id: uuid.UUID
    version_no: int
    status: Literal["draft", "submitted"]
    text: str
    notes: str | None
    uncertain_marks: list[ArchiveProofreadMark]
    created_by: AuthorOut | None
    created_at: UtcDatetime
    submitted_at: UtcDatetime | None
    restored_from_revision_id: uuid.UUID | None
    restored_from_version_no: int | None
    source_ocr_run_id: uuid.UUID | None = None
    record_origin: Literal["native", "legacy_import"] = "native"
    legacy_source_table: str | None = None
    legacy_source_id: uuid.UUID | None = None
    legacy_original_status: str | None = None
    legacy_operator_ref: str | None = None
    legacy_recorded_at_raw: str | None = None
    imported_at: UtcDatetime | None = None
    imported_by: AuthorOut | None = None


class ArchiveProofreadingWorkspaceOut(ApiModel):
    page: ArchivePageDetailOut
    head_version_no: int
    draft: ArchiveProofreadRevisionOut | None
    official: ArchiveProofreadRevisionOut | None
    revisions: list[ArchiveProofreadRevisionOut]
    previous_record_id: uuid.UUID | None
    next_record_id: uuid.UUID | None
    page_position: int
    source_page_count: int
    ocr_runs: list[ArchiveOcrRunOut] = Field(default_factory=list)
    ocr_providers: list[OcrProviderStatusOut] = Field(default_factory=list)
