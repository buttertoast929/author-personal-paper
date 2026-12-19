"""M4 档案条目→原声生成预览、关联已有原声与来源快照。"""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import Field, field_validator

from app.db.enums import ArchiveOriginLinkRelation
from app.schemas.archive_governance import ArchiveAuthorizationOut
from app.schemas.common import ApiModel, AuthorOut, UtcDatetime


class ArchiveOriginGenerateRequest(ApiModel):
    title: str = Field(min_length=1, max_length=200)
    is_anonymous: bool = True

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("原声标题不能为空。")
        return value


class ArchiveOriginLinkRequest(ApiModel):
    origin_id: uuid.UUID


class ArchiveEntryOriginLinkOut(ApiModel):
    id: uuid.UUID
    entry_id: uuid.UUID
    entry_code: str
    origin_id: uuid.UUID
    origin_title: str
    origin_is_anonymous: bool
    origin_visibility: str
    origin_moderation_status: str
    origin_authorization_status: str
    relation_type: ArchiveOriginLinkRelation
    authorization_id: uuid.UUID | None
    authorization_version_no: int | None
    linked_by: AuthorOut | None
    created_at: UtcDatetime
    provenance_snapshot: dict[str, Any]


class ArchiveEntryOriginLinkListOut(ApiModel):
    items: list[ArchiveEntryOriginLinkOut]
    total: int
    limit: int
    offset: int


class ArchiveOriginPreviewOut(ApiModel):
    entry_id: uuid.UUID
    linked: ArchiveEntryOriginLinkOut | None
    eligible: bool
    blockers: list[str]
    warnings: list[str]
    default_title: str
    default_body: str
    default_is_anonymous: bool
    review_status: str
    authorization: ArchiveAuthorizationOut | None


class ArchiveOriginCandidateOut(ApiModel):
    id: uuid.UUID
    title: str
    is_anonymous: bool
    visibility: str
    moderation_status: str
    authorization_status: str
    linked_to_entry: bool
    created_at: UtcDatetime


class ArchiveOriginCandidateListOut(ApiModel):
    items: list[ArchiveOriginCandidateOut]
    total: int
    limit: int
    offset: int
