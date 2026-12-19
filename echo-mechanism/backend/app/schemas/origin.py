"""原声、授权、审核管理相关请求与响应模型。"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.db.enums import TimePrecision, Visibility
from app.schemas.common import (
    ApiModel,
    AuthorOut,
    UtcDatetime,
    require_aware,
    validate_content_time_fields,
)


class ContentTimeOut(ApiModel):
    precision: TimePrecision
    year: int | None
    month: int | None
    day: int | None


class OriginManagementOut(ApiModel):
    lifecycle_status: str
    moderation_status: str
    authorization_status: str
    visibility: str
    is_anonymous: bool
    content_time_precision: str
    members: list[AuthorOut]


class OriginSummaryOut(ApiModel):
    id: uuid.UUID
    title: str
    excerpt: str
    source_type: str
    is_anonymous: bool
    author: AuthorOut | None
    content_time: ContentTimeOut
    publish_at: UtcDatetime | None
    published_at: UtcDatetime | None
    created_at: UtcDatetime
    echo_count: int
    tags: list[str] = Field(default_factory=list)


class OriginDetailOut(OriginSummaryOut):
    body: str
    digitized_at: UtcDatetime | None
    is_owner: bool
    can_manage: bool
    management: OriginManagementOut | None = None


class OriginListOut(ApiModel):
    items: list[OriginSummaryOut]
    total: int
    limit: int
    offset: int


class MyOriginListOut(ApiModel):
    items: list[OriginDetailOut]
    total: int
    limit: int
    offset: int


class OriginCreateRequest(ApiModel):
    title: str
    body: str
    source_type: Literal["user_text", "historical_message"] = "user_text"
    visibility: Visibility = Visibility.PRIVATE
    is_anonymous: bool = False
    content_time_precision: TimePrecision = TimePrecision.UNKNOWN
    content_created_year: int | None = None
    content_created_month: int | None = None
    content_created_day: int | None = None
    digitized_at: datetime | None = None
    publish_at: datetime | None = None
    member_identifiers: list[str] = Field(default_factory=list, max_length=50)
    tag_names: list[str] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def title_valid(cls, value: str) -> str:
        value = value.strip()
        if not 1 <= len(value) <= 200:
            raise ValueError("标题需为 1–200 个字符")
        return value

    @field_validator("body")
    @classmethod
    def body_valid(cls, value: str) -> str:
        value = value.strip()
        if not 1 <= len(value) <= 20000:
            raise ValueError("正文需为 1–20000 个字符")
        return value

    @field_validator("digitized_at", "publish_at")
    @classmethod
    def datetime_aware(cls, value: datetime | None) -> datetime | None:
        return require_aware(value)

    @field_validator("member_identifiers")
    @classmethod
    def clean_identifiers(cls, value: list[str]) -> list[str]:
        return [item.strip() for item in value if item.strip()]

    @model_validator(mode="after")
    def content_time_valid(self) -> OriginCreateRequest:
        validate_content_time_fields(
            self.content_time_precision.value,
            self.content_created_year,
            self.content_created_month,
            self.content_created_day,
        )
        return self


class OriginUpdateRequest(ApiModel):
    title: str | None = None
    body: str | None = None
    source_type: Literal["user_text", "historical_message", "archive_import"] | None = (
        None
    )
    visibility: Visibility | None = None
    is_anonymous: bool | None = None
    content_time_precision: TimePrecision | None = None
    content_created_year: int | None = None
    content_created_month: int | None = None
    content_created_day: int | None = None
    digitized_at: datetime | None = None
    publish_at: datetime | None = None
    member_identifiers: list[str] | None = Field(default=None, max_length=50)
    tag_names: list[str] | None = None

    @field_validator("title")
    @classmethod
    def title_valid(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not 1 <= len(value) <= 200:
            raise ValueError("标题需为 1–200 个字符")
        return value

    @field_validator("body")
    @classmethod
    def body_valid(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not 1 <= len(value) <= 20000:
            raise ValueError("正文需为 1–20000 个字符")
        return value

    @field_validator("digitized_at", "publish_at")
    @classmethod
    def datetime_aware(cls, value: datetime | None) -> datetime | None:
        return require_aware(value)

    @field_validator("member_identifiers")
    @classmethod
    def clean_identifiers(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return [item.strip() for item in value if item.strip()]

    @model_validator(mode="after")
    def at_least_one_field(self) -> OriginUpdateRequest:
        if not self.model_fields_set:
            raise ValueError("请至少修改一项内容")
        return self


class AuthorizationGrantRequest(ApiModel):
    scope: Literal["public_display"] = "public_display"
    expires_at: datetime | None = None
    evidence_ref: str | None = Field(default=None, max_length=500)

    @field_validator("expires_at")
    @classmethod
    def expires_aware(cls, value: datetime | None) -> datetime | None:
        return require_aware(value)


class AuthorizationRevokeRequest(ApiModel):
    scope: Literal["public_display"] = "public_display"
    reason: str | None = Field(default=None, max_length=500)


class AuthorizationOut(ApiModel):
    id: uuid.UUID
    origin_id: uuid.UUID
    origin_title: str | None = None
    scope: str
    status: str
    granted_at: UtcDatetime
    expires_at: UtcDatetime | None
    revoked_at: UtcDatetime | None
    revocation_reason: str | None
    evidence_ref: str | None
    created_at: UtcDatetime
    updated_at: UtcDatetime


class AuthorizationListOut(ApiModel):
    items: list[AuthorizationOut]
    total: int


class ModerationDecisionRequest(ApiModel):
    decision: Literal["approved", "rejected", "changes_requested"]
    reason: str | None = Field(default=None, max_length=500)
