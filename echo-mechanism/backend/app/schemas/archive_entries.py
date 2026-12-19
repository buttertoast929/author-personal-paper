"""M2 档案漂流本、内容条目和多页/多分区来源的请求/返回模型。"""

from __future__ import annotations

import uuid
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from app.db.enums import ArchiveEntryType, TimePrecision
from app.schemas.archive import ArchiveFileOut, ArchivePageOut
from app.schemas.common import (
    ApiModel,
    AuthorOut,
    UtcDatetime,
    validate_content_time_fields,
)
from app.schemas.origin import ContentTimeOut


class ArchiveContentTimeIn(ApiModel):
    precision: TimePrecision = TimePrecision.UNKNOWN
    year: int | None = None
    month: int | None = None
    day: int | None = None

    @model_validator(mode="after")
    def check_calendar(self) -> Self:
        validate_content_time_fields(
            self.precision.value, self.year, self.month, self.day
        )
        return self


class ArchiveCollectionCreateRequest(ApiModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("title")
    @classmethod
    def non_blank_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("漂流本标题不能为空")
        return value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class ArchiveCollectionUpdateRequest(ApiModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("title")
    @classmethod
    def non_blank_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("漂流本标题不能为空")
        return value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class ArchiveCollectionOut(ApiModel):
    id: uuid.UUID
    title: str
    description: str | None
    created_by: AuthorOut | None
    created_at: UtcDatetime
    updated_at: UtcDatetime
    page_count: int
    entry_count: int


class ArchiveCollectionListOut(ApiModel):
    items: list[ArchiveCollectionOut]
    total: int
    limit: int
    offset: int


class ArchiveEntrySourceIn(ApiModel):
    archive_page_id: uuid.UUID
    region_file_id: uuid.UUID | None = None
    proofread_revision_id: uuid.UUID | None = None


class ArchiveEntrySourceOut(ApiModel):
    id: uuid.UUID
    ordinal: int
    archive_page_id: uuid.UUID
    archive_page_code: str
    region_file_id: uuid.UUID | None
    region_ordinal: int | None
    proofread_revision_id: uuid.UUID | None
    proofread_version_no: int | None


class ArchiveEntryCreateRequest(ApiModel):
    collection_id: uuid.UUID
    entry_code: str | None = Field(default=None, max_length=64)
    entry_type: ArchiveEntryType
    author_display_name: str = Field(min_length=1, max_length=200)
    author_user_id: uuid.UUID | None = None
    historical_date: ArchiveContentTimeIn = Field(default_factory=ArchiveContentTimeIn)
    raw_text: str | None = Field(default=None, max_length=200000)
    proofread_text: str | None = Field(default=None, max_length=200000)
    notes: str | None = Field(default=None, max_length=2000)
    usage_scope: str | None = Field(default=None, max_length=200)
    sources: list[ArchiveEntrySourceIn] = Field(min_length=1, max_length=100)

    @field_validator("entry_code")
    @classmethod
    def normalize_entry_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("author_display_name")
    @classmethod
    def non_blank_author(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("作者显示名称不能为空；不确定时可写“佚名”或“作者不详”")
        return value

    @field_validator("notes", "usage_scope")
    @classmethod
    def blank_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class ArchiveEntryUpdateRequest(ApiModel):
    entry_type: ArchiveEntryType
    author_display_name: str = Field(min_length=1, max_length=200)
    author_user_id: uuid.UUID | None = None
    historical_date: ArchiveContentTimeIn = Field(default_factory=ArchiveContentTimeIn)
    raw_text: str = Field(default="", max_length=200000)
    proofread_text: str = Field(default="", max_length=200000)
    notes: str | None = Field(default=None, max_length=2000)
    usage_scope: str | None = Field(default=None, max_length=200)
    sources: list[ArchiveEntrySourceIn] = Field(min_length=1, max_length=100)

    @field_validator("author_display_name")
    @classmethod
    def non_blank_author(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("作者显示名称不能为空；不确定时可写“佚名”或“作者不详”")
        return value

    @field_validator("notes", "usage_scope")
    @classmethod
    def blank_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class ArchiveEntryOut(ApiModel):
    id: uuid.UUID
    entry_code: str
    collection_id: uuid.UUID
    collection_title: str
    entry_type: ArchiveEntryType
    author_display_name: str
    author_user_id: uuid.UUID | None
    historical_date: ContentTimeOut
    raw_text: str
    proofread_text: str
    notes: str | None
    usage_scope: str | None
    review_status: str
    authorization_status: str
    sources: list[ArchiveEntrySourceOut]
    created_by: AuthorOut | None
    created_at: UtcDatetime
    updated_at: UtcDatetime


class ArchiveEntryListOut(ApiModel):
    items: list[ArchiveEntryOut]
    total: int
    limit: int
    offset: int


class ArchiveCollectionPageOut(ArchivePageOut):
    files: list[ArchiveFileOut]


class ArchiveCollectionDetailOut(ArchiveCollectionOut):
    pages: list[ArchiveCollectionPageOut]
    entries: list[ArchiveEntryOut]


class ArchiveAssignmentResultOut(ApiModel):
    collection: ArchiveCollectionDetailOut
    message: str


EntryTypeLiteral = Literal[
    "handwritten_note",
    "long_text",
    "letter",
    "drawing",
    "photo_caption",
    "mixed",
    "other",
]
