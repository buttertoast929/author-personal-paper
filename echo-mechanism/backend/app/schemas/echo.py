"""回声、关系树与时间胶囊的请求/响应模型。"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field, field_validator, model_validator

from app.db.enums import Visibility
from app.schemas.common import ApiModel, AuthorOut, UtcDatetime, require_aware


class EchoManagementOut(ApiModel):
    lifecycle_status: str
    moderation_status: str
    visibility: str
    is_anonymous: bool
    members: list[AuthorOut]


class EchoOut(ApiModel):
    id: uuid.UUID
    origin_id: uuid.UUID
    parent_echo_id: uuid.UUID | None
    body: str
    is_anonymous: bool
    author: AuthorOut | None
    depth: int
    created_at: UtcDatetime
    publish_at: UtcDatetime
    published_at: UtcDatetime | None
    is_mine: bool
    can_manage: bool
    is_due: bool
    management: EchoManagementOut | None = None
    children: list[EchoOut] = Field(default_factory=list)


EchoOut.model_rebuild()


class EchoTreeOut(ApiModel):
    origin_id: uuid.UUID
    items: list[EchoOut]
    total: int
    root_total: int
    limit: int
    offset: int
    max_depth: int


class EchoListOut(ApiModel):
    items: list[EchoOut]
    total: int
    limit: int
    offset: int


def _clean_body(value: str) -> str:
    value = value.strip()
    if not 1 <= len(value) <= 10000:
        raise ValueError("回声正文需为 1–10000 个字符")
    return value


def _clean_identifiers(value: list[str]) -> list[str]:
    return [item.strip() for item in value if item.strip()]


class EchoCreateRequest(ApiModel):
    body: str
    parent_echo_id: uuid.UUID | None = None
    is_anonymous: bool = False
    visibility: Visibility = Visibility.PRIVATE
    publish_at: datetime | None = None
    member_identifiers: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("body")
    @classmethod
    def body_valid(cls, value: str) -> str:
        return _clean_body(value)

    @field_validator("publish_at")
    @classmethod
    def aware(cls, value: datetime | None) -> datetime | None:
        return require_aware(value)

    @field_validator("member_identifiers")
    @classmethod
    def identifiers_valid(cls, value: list[str]) -> list[str]:
        return _clean_identifiers(value)


class EchoReplyRequest(ApiModel):
    body: str
    is_anonymous: bool = False
    visibility: Visibility = Visibility.PRIVATE
    publish_at: datetime | None = None
    member_identifiers: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("body")
    @classmethod
    def body_valid(cls, value: str) -> str:
        return _clean_body(value)

    @field_validator("publish_at")
    @classmethod
    def aware(cls, value: datetime | None) -> datetime | None:
        return require_aware(value)

    @field_validator("member_identifiers")
    @classmethod
    def identifiers_valid(cls, value: list[str]) -> list[str]:
        return _clean_identifiers(value)


class EchoUpdateRequest(ApiModel):
    body: str | None = None
    is_anonymous: bool | None = None
    visibility: Visibility | None = None
    publish_at: datetime | None = None
    member_identifiers: list[str] | None = Field(default=None, max_length=50)

    @field_validator("body")
    @classmethod
    def body_valid(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_body(value)

    @field_validator("publish_at")
    @classmethod
    def aware(cls, value: datetime | None) -> datetime | None:
        return require_aware(value)

    @field_validator("member_identifiers")
    @classmethod
    def identifiers_valid(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _clean_identifiers(value)

    @model_validator(mode="after")
    def at_least_one_field(self) -> EchoUpdateRequest:
        if not self.model_fields_set:
            raise ValueError("请至少修改一项内容")
        return self
