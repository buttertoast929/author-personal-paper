"""M3 档案独立审核、8 项授权登记与撤回的请求/返回模型。"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from app.db.enums import (
    ArchiveAuthorizationStatus,
    ArchiveReviewDecision,
    ArchiveTargetType,
)
from app.schemas.common import ApiModel, AuthorOut, UtcDatetime


class ArchivePermissions(ApiModel):
    """8 项独立权限；未列出的默认为 false，不使用模糊的“全部授权”。"""

    digital_save: bool = False
    internal_view: bool = False
    public_display: bool = False
    generate_origin: bool = False
    allow_echo: bool = False
    allow_recommendation: bool = False
    allow_download: bool = False
    external_ai: bool = False

    def any_enabled(self) -> bool:
        return any(self.model_dump().values())

    def all_enabled(self) -> bool:
        return all(self.model_dump().values())


class ArchiveReviewCreateRequest(ApiModel):
    target_type: ArchiveTargetType
    target_id: uuid.UUID
    decision: ArchiveReviewDecision
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("notes")
    @classmethod
    def normalize_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @model_validator(mode="after")
    def require_note_for_non_approval(self) -> Self:
        if self.decision != ArchiveReviewDecision.APPROVED and not self.notes:
            raise ValueError("拒绝或要求修改时必须填写审核说明。")
        return self


class ArchiveReviewOut(ApiModel):
    id: uuid.UUID
    target_type: ArchiveTargetType
    target_id: uuid.UUID
    decision: ArchiveReviewDecision
    notes: str | None
    reviewer: AuthorOut | None
    created_at: UtcDatetime


class ArchiveReviewListOut(ApiModel):
    items: list[ArchiveReviewOut]
    total: int
    limit: int
    offset: int


class ArchiveAuthorizationCreateRequest(ApiModel):
    target_type: ArchiveTargetType
    target_id: uuid.UUID
    outcome: Literal["pending", "granted", "rejected"]
    permissions: ArchivePermissions = Field(default_factory=ArchivePermissions)
    basis_text: str = Field(min_length=1, max_length=4000)
    basis_reference: str | None = Field(default=None, max_length=500)
    expires_at: datetime | None = None

    @field_validator("basis_text")
    @classmethod
    def normalize_basis_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("请填写授权依据说明。")
        return value

    @field_validator("basis_reference")
    @classmethod
    def normalize_reference(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @model_validator(mode="after")
    def check_outcome_permissions(self) -> Self:
        if self.outcome == "granted" and not self.permissions.any_enabled():
            raise ValueError(
                "选择授予时至少勾选一项权限；全部勾选为已授权，部分勾选为部分授权。"
            )
        if self.outcome in ("pending", "rejected") and self.permissions.any_enabled():
            raise ValueError(
                "待确认或已拒绝不应同时勾选权限；请改为授予，或取消所有权限。"
            )
        return self


class ArchiveAuthorizationRevokeRequest(ApiModel):
    reason: str = Field(min_length=1, max_length=2000)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("撤回授权必须填写撤回原因。")
        return value


class ArchiveAuthorizationOut(ApiModel):
    id: uuid.UUID
    target_type: ArchiveTargetType
    target_id: uuid.UUID
    version_no: int
    status: ArchiveAuthorizationStatus
    permissions: ArchivePermissions
    basis_text: str
    basis_reference: str | None
    expires_at: UtcDatetime | None
    recorded_by: AuthorOut | None
    created_at: UtcDatetime
    revoked_at: UtcDatetime | None
    revoked_by: AuthorOut | None
    revocation_reason: str | None


class ArchiveAuthorizationListOut(ApiModel):
    items: list[ArchiveAuthorizationOut]
    total: int
    limit: int
    offset: int
