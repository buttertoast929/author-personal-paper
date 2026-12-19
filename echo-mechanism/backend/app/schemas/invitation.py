"""成员邀请的请求/响应模型；不包含可枚举的用户资料或明文凭证。"""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.db.enums import InvitationStatus
from app.schemas.common import ApiModel, UtcDatetime


class InvitationCreateRequest(ApiModel):
    resource_type: Literal["origin", "echo"]
    resource_id: uuid.UUID


class InvitationOut(ApiModel):
    id: uuid.UUID
    resource_type: Literal["origin", "echo"]
    resource_id: uuid.UUID
    origin_id: uuid.UUID
    echo_id: uuid.UUID | None
    resource_title: str
    status: InvitationStatus
    permission: Literal["view"] = "view"
    max_uses: int
    accepted_count: int
    created_at: UtcDatetime
    expires_at: UtcDatetime
    accepted_at: UtcDatetime | None
    revoked_at: UtcDatetime | None


class InvitationCreatedOut(InvitationOut):
    """创建响应是唯一返回明文邀请凭证的地方；客户端必须提示只显示一次。"""

    invite_code: str
    invite_path: str


class InvitationListOut(ApiModel):
    items: list[InvitationOut]
    total: int
    limit: int
    offset: int


class InvitationCodeRequest(ApiModel):
    code: str = Field(min_length=20, max_length=256)

    @field_validator("code")
    @classmethod
    def clean_code(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 20:
            raise ValueError("邀请码无效。")
        return value

    @model_validator(mode="after")
    def no_whitespace(self) -> InvitationCodeRequest:
        if any(character.isspace() for character in self.code):
            raise ValueError("邀请码无效。")
        return self


class InvitationAcceptOut(ApiModel):
    status: Literal["accepted"] = "accepted"
    resource_type: Literal["origin", "echo"]
    resource_id: uuid.UUID
    origin_id: uuid.UUID
    echo_id: uuid.UUID | None
    message: str


class InvitationDeclineOut(ApiModel):
    status: Literal["revoked"] = "revoked"
    message: str
