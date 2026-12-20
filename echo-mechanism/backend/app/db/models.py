"""回声机制核心数据库模型。

模型定义完整生命周期、审核、授权、可见范围、公开时间、历史时间精度和软删除字段。
状态与结构约束由数据库兜底，业务授权与公开规则由服务层统一执行。
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    func,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.enums import (
    ArchiveAuthorizationEventAction,
    ArchiveAuthorizationStatus,
    ArchiveEntryType,
    ArchiveFileRole,
    ArchiveOcrRunStatus,
    ArchiveOcrSourceType,
    ArchiveOriginLinkRelation,
    ArchiveProofreadRevisionStatus,
    ArchiveProofreadStatus,
    ArchiveRecordOrigin,
    ArchiveReviewDecision,
    ArchiveTargetType,
    ArchiveTextKind,
    AuditOutcome,
    AuthorizationRecordStatus,
    AuthorizationScope,
    AuthorizationStatus,
    LifecycleStatus,
    ModerationDecision,
    ModerationStatus,
    OriginSourceType,
    TimePrecision,
    UserRole,
    Visibility,
    values_for,
)


def utc_now() -> datetime:
    return datetime.now(UTC)


def _id_column() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _created_at_column() -> Mapped[datetime]:
    return mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )


def _updated_at_column() -> Mapped[datetime]:
    return mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _id_column()
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    username: Mapped[str] = mapped_column(String(40), nullable=False)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=UserRole.USER.value,
        server_default=UserRole.USER.value,
    )
    timezone: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="Asia/Shanghai",
        server_default="Asia/Shanghai",
    )
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )
    created_at: Mapped[datetime] = _created_at_column()
    updated_at: Mapped[datetime] = _updated_at_column()
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        UniqueConstraint("username", name="uq_users_username"),
        CheckConstraint(f"role IN ({values_for(UserRole)})", name="role_valid"),
        CheckConstraint(
            "email = lower(email) AND length(trim(email)) > 0", name="email_normalized"
        ),
        CheckConstraint(
            "length(trim(username)) BETWEEN 2 AND 40", name="username_length"
        ),
        CheckConstraint(
            "length(trim(display_name)) BETWEEN 1 AND 80", name="display_name_length"
        ),
        CheckConstraint("timezone <> ''", name="timezone_not_empty"),
        Index("ix_users_role", "role"),
    )


class UserSession(Base):
    """登录会话：Cookie 中只保存随机令牌，数据库只保存令牌摘要。"""

    __tablename__ = "user_sessions"

    id: Mapped[uuid.UUID] = _id_column()
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    csrf_token: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = _created_at_column()
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_user_sessions_token_hash"),
        CheckConstraint("length(token_hash) = 64", name="token_hash_length"),
        CheckConstraint("length(csrf_token) >= 32", name="csrf_token_length"),
        Index("ix_user_sessions_user_created", "user_id", "created_at"),
        Index("ix_user_sessions_expires", "expires_at"),
    )


class Origin(Base):
    __tablename__ = "origins"

    id: Mapped[uuid.UUID] = _id_column()
    author_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=OriginSourceType.USER_TEXT.value,
        server_default=OriginSourceType.USER_TEXT.value,
    )
    lifecycle_status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=LifecycleStatus.ACTIVE.value,
        server_default=LifecycleStatus.ACTIVE.value,
    )
    moderation_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=ModerationStatus.PENDING.value,
        server_default=ModerationStatus.PENDING.value,
    )
    authorization_status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=AuthorizationStatus.MISSING.value,
        server_default=AuthorizationStatus.MISSING.value,
    )
    visibility: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=Visibility.PRIVATE.value,
        server_default=Visibility.PRIVATE.value,
    )
    is_anonymous: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )

    # 原始内容产生时间：允许未知、仅年份或仅年月；绝不把未知日期猜成 1 月 1 日。
    content_time_precision: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default=TimePrecision.UNKNOWN.value,
        server_default=TimePrecision.UNKNOWN.value,
    )
    content_created_year: Mapped[int | None] = mapped_column(
        SmallInteger, nullable=True
    )
    content_created_month: Mapped[int | None] = mapped_column(
        SmallInteger, nullable=True
    )
    content_created_day: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)

    # 数字化时间与数据库创建时间分开；公开时间也分为计划时间和实际时间。
    digitized_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    publish_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = _created_at_column()
    updated_at: Mapped[datetime] = _updated_at_column()
    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0", name="title_not_empty"),
        CheckConstraint("length(trim(body)) > 0", name="body_not_empty"),
        CheckConstraint(
            f"source_type IN ({values_for(OriginSourceType)})", name="source_type_valid"
        ),
        CheckConstraint(
            f"lifecycle_status IN ({values_for(LifecycleStatus)})",
            name="lifecycle_status_valid",
        ),
        CheckConstraint(
            f"moderation_status IN ({values_for(ModerationStatus)})",
            name="moderation_status_valid",
        ),
        CheckConstraint(
            f"authorization_status IN ({values_for(AuthorizationStatus)})",
            name="authorization_status_valid",
        ),
        CheckConstraint(
            f"visibility IN ({values_for(Visibility)})", name="visibility_valid"
        ),
        CheckConstraint(
            f"content_time_precision IN ({values_for(TimePrecision)})",
            name="content_time_precision_valid",
        ),
        CheckConstraint(
            "(content_time_precision = 'unknown' "
            "AND content_created_year IS NULL "
            "AND content_created_month IS NULL "
            "AND content_created_day IS NULL) "
            "OR (content_time_precision = 'year' "
            "AND content_created_year IS NOT NULL "
            "AND content_created_year BETWEEN 1 AND 9999 "
            "AND content_created_month IS NULL "
            "AND content_created_day IS NULL) "
            "OR (content_time_precision = 'month' "
            "AND content_created_year IS NOT NULL "
            "AND content_created_month IS NOT NULL "
            "AND content_created_year BETWEEN 1 AND 9999 "
            "AND content_created_month BETWEEN 1 AND 12 "
            "AND content_created_day IS NULL) "
            "OR (content_time_precision = 'day' "
            "AND content_created_year IS NOT NULL "
            "AND content_created_month IS NOT NULL "
            "AND content_created_day IS NOT NULL "
            "AND content_created_year BETWEEN 1 AND 9999 "
            "AND content_created_month BETWEEN 1 AND 12 "
            "AND content_created_day BETWEEN 1 AND 31)",
            name="content_time_precision_consistent",
        ),
        CheckConstraint(
            "lifecycle_status <> 'archived' OR archived_at IS NOT NULL",
            name="archived_at_required",
        ),
        CheckConstraint(
            "lifecycle_status <> 'deleted' OR deleted_at IS NOT NULL",
            name="deleted_at_required",
        ),
        Index("ix_origins_author_created", "author_id", "created_at"),
        Index("ix_origins_content_year", "content_created_year"),
        Index(
            "ix_origins_pool_candidates",
            "visibility",
            "moderation_status",
            "authorization_status",
            "lifecycle_status",
            "publish_at",
        ),
    )


class Echo(Base):
    __tablename__ = "echoes"

    id: Mapped[uuid.UUID] = _id_column()
    origin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("origins.id", ondelete="RESTRICT"),
        nullable=False,
    )
    parent_echo_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    depth: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default=text("0")
    )
    is_anonymous: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    visibility: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=Visibility.PRIVATE.value,
        server_default=Visibility.PRIVATE.value,
    )
    moderation_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=ModerationStatus.PENDING.value,
        server_default=ModerationStatus.PENDING.value,
    )
    lifecycle_status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=LifecycleStatus.ACTIVE.value,
        server_default=LifecycleStatus.ACTIVE.value,
    )
    publish_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = _created_at_column()
    updated_at: Mapped[datetime] = _updated_at_column()
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("id", "origin_id", name="uq_echoes_id_origin"),
        # 父回声与子回声必须属于同一原声：复合外键直接由数据库检查。
        ForeignKeyConstraint(
            ["parent_echo_id", "origin_id"],
            ["echoes.id", "echoes.origin_id"],
            name="fk_echoes_parent_same_origin",
            ondelete="RESTRICT",
        ),
        CheckConstraint("length(trim(body)) > 0", name="body_not_empty"),
        CheckConstraint(
            "parent_echo_id IS NULL OR parent_echo_id <> id", name="not_own_parent"
        ),
        CheckConstraint("depth BETWEEN 0 AND 20", name="depth_limit"),
        CheckConstraint(
            "parent_echo_id IS NOT NULL OR depth = 0", name="root_echo_depth_zero"
        ),
        CheckConstraint(
            f"visibility IN ({values_for(Visibility)})", name="visibility_valid"
        ),
        CheckConstraint(
            f"moderation_status IN ({values_for(ModerationStatus)})",
            name="moderation_status_valid",
        ),
        CheckConstraint(
            f"lifecycle_status IN ({values_for(LifecycleStatus)})",
            name="lifecycle_status_valid",
        ),
        CheckConstraint(
            "lifecycle_status <> 'deleted' OR deleted_at IS NOT NULL",
            name="deleted_at_required",
        ),
        Index("ix_echoes_origin_created", "origin_id", "created_at"),
        Index("ix_echoes_parent", "parent_echo_id"),
        Index("ix_echoes_author_created", "author_id", "created_at"),
        Index(
            "ix_echoes_visibility_window",
            "visibility",
            "moderation_status",
            "lifecycle_status",
            "publish_at",
        ),
    )


class Attachment(Base):
    __tablename__ = "attachments"

    id: Mapped[uuid.UUID] = _id_column()
    origin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("origins.id", ondelete="RESTRICT"), nullable=True
    )
    echo_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("echoes.id", ondelete="RESTRICT"), nullable=True
    )
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    media_type: Mapped[str] = mapped_column(String(32), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = _created_at_column()
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("storage_key", name="uq_attachments_storage_key"),
        CheckConstraint(
            "(origin_id IS NOT NULL AND echo_id IS NULL) "
            "OR (origin_id IS NULL AND echo_id IS NOT NULL)",
            name="single_owner",
        ),
        CheckConstraint(
            "media_type IN ('image/jpeg', 'image/png', 'image/webp')",
            name="media_type_allowed",
        ),
        CheckConstraint("size_bytes > 0", name="size_positive"),
        CheckConstraint("length(sha256) = 64", name="sha256_length"),
        CheckConstraint("length(trim(storage_key)) > 0", name="storage_key_not_empty"),
        Index("ix_attachments_origin", "origin_id"),
        Index("ix_attachments_echo", "echo_id"),
    )


class Authorization(Base):
    __tablename__ = "authorizations"

    id: Mapped[uuid.UUID] = _id_column()
    origin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("origins.id", ondelete="RESTRICT"),
        nullable=False,
    )
    scope: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    grantor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    recorded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revocation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_ref: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = _created_at_column()
    updated_at: Mapped[datetime] = _updated_at_column()

    __table_args__ = (
        CheckConstraint(
            f"scope IN ({values_for(AuthorizationScope)})", name="scope_valid"
        ),
        CheckConstraint(
            f"status IN ({values_for(AuthorizationRecordStatus)})", name="status_valid"
        ),
        CheckConstraint(
            "status <> 'revoked' OR revoked_at IS NOT NULL", name="revoked_at_required"
        ),
        CheckConstraint(
            "status = 'revoked' OR revoked_at IS NULL",
            name="revoked_at_only_when_revoked",
        ),
        Index("ix_authorizations_origin_scope_status", "origin_id", "scope", "status"),
        # SQLite 与 PostgreSQL 都支持部分唯一索引：同一用途最多一条有效的 granted 记录。
        Index(
            "uq_authorizations_one_granted_scope",
            "origin_id",
            "scope",
            unique=True,
            sqlite_where=text("status = 'granted'"),
            postgresql_where=text("status = 'granted'"),
        ),
    )


class ContentPermission(Base):
    __tablename__ = "content_permissions"

    id: Mapped[uuid.UUID] = _id_column()
    origin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("origins.id", ondelete="RESTRICT"), nullable=True
    )
    echo_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("echoes.id", ondelete="RESTRICT"), nullable=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    granted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    permission: Mapped[str] = mapped_column(
        String(16), nullable=False, default="view", server_default="view"
    )
    created_at: Mapped[datetime] = _created_at_column()
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    __table_args__ = (
        CheckConstraint(
            "(origin_id IS NOT NULL AND echo_id IS NULL) "
            "OR (origin_id IS NULL AND echo_id IS NOT NULL)",
            name="single_target",
        ),
        CheckConstraint("permission = 'view'", name="permission_valid"),
        Index(
            "uq_content_permissions_origin_user",
            "origin_id",
            "user_id",
            unique=True,
            sqlite_where=text("origin_id IS NOT NULL"),
            postgresql_where=text("origin_id IS NOT NULL"),
        ),
        Index(
            "uq_content_permissions_echo_user",
            "echo_id",
            "user_id",
            unique=True,
            sqlite_where=text("echo_id IS NOT NULL"),
            postgresql_where=text("echo_id IS NOT NULL"),
        ),
        Index("ix_content_permissions_user", "user_id"),
    )


class MemberInvitation(Base):
    """指定成员可见内容的邀请。数据库只保存高熵邀请凭证的 SHA-256 摘要。"""

    __tablename__ = "membership_invitations"

    id: Mapped[uuid.UUID] = _id_column()
    inviter_user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    origin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("origins.id", ondelete="RESTRICT"), nullable=True
    )
    echo_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("echoes.id", ondelete="RESTRICT"), nullable=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    permission: Mapped[str] = mapped_column(
        String(16), nullable=False, default="view", server_default="view"
    )
    max_uses: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    accepted_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[datetime] = _created_at_column()
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    accepted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_membership_invitations_token_hash"),
        CheckConstraint(
            "(origin_id IS NOT NULL AND echo_id IS NULL) "
            "OR (origin_id IS NULL AND echo_id IS NOT NULL)",
            name="single_target",
        ),
        CheckConstraint("length(token_hash) = 64", name="token_hash_length"),
        CheckConstraint("permission = 'view'", name="permission_valid"),
        CheckConstraint("max_uses BETWEEN 1 AND 100", name="max_uses_range"),
        CheckConstraint(
            "accepted_count BETWEEN 0 AND max_uses", name="accepted_count_range"
        ),
        CheckConstraint(
            "(accepted_count = 0 AND accepted_at IS NULL) "
            "OR (accepted_count > 0 AND accepted_at IS NOT NULL)",
            name="accepted_consistency",
        ),
        CheckConstraint(
            "revoked_at IS NULL OR accepted_count = 0",
            name="revoked_only_unaccepted",
        ),
        Index(
            "ix_membership_invitations_inviter_created",
            "inviter_user_id",
            "created_at",
        ),
        Index("ix_membership_invitations_origin", "origin_id"),
        Index("ix_membership_invitations_echo", "echo_id"),
        Index("ix_membership_invitations_expires", "expires_at"),
    )


class ModerationRecord(Base):
    __tablename__ = "moderation_records"

    id: Mapped[uuid.UUID] = _id_column()
    origin_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("origins.id", ondelete="RESTRICT"), nullable=True
    )
    echo_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("echoes.id", ondelete="RESTRICT"), nullable=True
    )
    reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        CheckConstraint(
            "(origin_id IS NOT NULL AND echo_id IS NULL) "
            "OR (origin_id IS NULL AND echo_id IS NOT NULL)",
            name="single_target",
        ),
        CheckConstraint(
            f"decision IN ({values_for(ModerationDecision)})", name="decision_valid"
        ),
        Index("ix_moderation_records_origin_created", "origin_id", "created_at"),
        Index("ix_moderation_records_echo_created", "echo_id", "created_at"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = _id_column()
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(40), nullable=False)
    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    outcome: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=AuditOutcome.SUCCESS.value,
        server_default="success",
    )
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # 仅允许记录动作的白名单元数据（如字段名、状态前后值），禁止密码、令牌、正文或附件内容。
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        CheckConstraint(
            f"outcome IN ({values_for(AuditOutcome)})", name="outcome_valid"
        ),
        CheckConstraint("length(trim(action)) > 0", name="action_not_empty"),
        CheckConstraint(
            "length(trim(resource_type)) > 0", name="resource_type_not_empty"
        ),
        Index("ix_audit_logs_actor_created", "actor_user_id", "created_at"),
        Index("ix_audit_logs_resource", "resource_type", "resource_id", "created_at"),
        Index("ix_audit_logs_created", "created_at"),
    )


class Tag(Base):
    """用户可选的公开主题标签；名称由服务层统一小写并去重。"""

    __tablename__ = "tags"

    id: Mapped[uuid.UUID] = _id_column()
    name: Mapped[str] = mapped_column(String(30), nullable=False)
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        UniqueConstraint("name", name="uq_tags_name"),
        CheckConstraint("length(trim(name)) > 0", name="name_not_empty"),
        CheckConstraint("length(name) <= 30", name="name_length"),
    )


class OriginTag(Base):
    __tablename__ = "origin_tags"

    origin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("origins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    tag_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
    )
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        Index("ix_origin_tags_tag", "tag_id"),
        Index("ix_origin_tags_origin", "origin_id"),
    )


class UserTopicPreference(Base):
    __tablename__ = "user_topic_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    tag_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
    )
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (Index("ix_user_topic_preferences_tag", "tag_id"),)


class OriginView(Base):
    """登录用户最近公开浏览记录；每个用户与原声只保留最新时间。"""

    __tablename__ = "origin_views"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    origin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("origins.id", ondelete="CASCADE"),
        primary_key=True,
    )
    viewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )

    __table_args__ = (
        Index("ix_origin_views_viewed_at", "viewed_at"),
        Index("ix_origin_views_origin", "origin_id"),
    )


class DiscoverySettings(Base):
    """单行推荐权重配置；数据库 CHECK 保证六项权重之和为 100。"""

    __tablename__ = "discovery_settings"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, default=1, server_default="1"
    )
    unanswered: Mapped[int] = mapped_column(
        Integer, nullable=False, default=30, server_default="30"
    )
    historical_distance: Mapped[int] = mapped_column(
        Integer, nullable=False, default=20, server_default="20"
    )
    topic_preference: Mapped[int] = mapped_column(
        Integer, nullable=False, default=15, server_default="15"
    )
    long_undiscovered: Mapped[int] = mapped_column(
        Integer, nullable=False, default=15, server_default="15"
    )
    anniversary: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default="10"
    )
    random_exploration: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default="10"
    )
    updated_at: Mapped[datetime] = _updated_at_column()
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        CheckConstraint("id = 1", name="single_row"),
        CheckConstraint("unanswered BETWEEN 0 AND 100", name="unanswered_range"),
        CheckConstraint(
            "historical_distance BETWEEN 0 AND 100",
            name="historical_distance_range",
        ),
        CheckConstraint(
            "topic_preference BETWEEN 0 AND 100", name="topic_preference_range"
        ),
        CheckConstraint(
            "long_undiscovered BETWEEN 0 AND 100", name="long_undiscovered_range"
        ),
        CheckConstraint("anniversary BETWEEN 0 AND 100", name="anniversary_range"),
        CheckConstraint(
            "random_exploration BETWEEN 0 AND 100",
            name="random_exploration_range",
        ),
        CheckConstraint(
            "unanswered + historical_distance + topic_preference "
            "+ long_undiscovered + anniversary + random_exploration = 100",
            name="weights_sum_100",
        ),
    )


class ArchiveSource(Base):
    """一次档案清单导入的批次与来源指纹。

    真实扫描/OCR 只保存在本地数据库与受保护存储目录；清单绝对路径仅作内部追溯，
    不由公开接口返回。重复导入不会重复复制页面，而是按页面内容指纹识别。
    """

    __tablename__ = "archive_sources"

    id: Mapped[uuid.UUID] = _id_column()
    operator_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    # 选择性历史导入只保留可审计的旧主体引用，不把旧账号/凭据/token带入新库。
    record_origin: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=ArchiveRecordOrigin.NATIVE.value,
        server_default=ArchiveRecordOrigin.NATIVE.value,
    )
    legacy_operator_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    imported_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    imported_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    manifest_name: Mapped[str] = mapped_column(String(255), nullable=False)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    manifest_version: Mapped[str] = mapped_column(String(32), nullable=False)
    manifest_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_dir: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_dir: Mapped[str | None] = mapped_column(Text, nullable=True)
    ocr_data_dir: Mapped[str | None] = mapped_column(Text, nullable=True)
    manifest_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    imported_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_pages: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        CheckConstraint(
            "length(trim(manifest_name)) > 0", name="manifest_name_not_empty"
        ),
        CheckConstraint("length(manifest_sha256) = 64", name="manifest_sha256_length"),
        CheckConstraint(
            "length(trim(manifest_version)) > 0", name="manifest_version_not_empty"
        ),
        CheckConstraint(
            "manifest_pages >= 0 AND imported_pages >= 0 "
            "AND duplicate_pages >= 0 AND failed_pages >= 0",
            name="archive_source_counts_nonnegative",
        ),
        CheckConstraint(
            "manifest_pages = imported_pages + duplicate_pages + failed_pages",
            name="archive_source_counts_sum",
        ),
        CheckConstraint(
            f"record_origin IN ({values_for(ArchiveRecordOrigin)})",
            name="record_origin_valid",
        ),
        CheckConstraint(
            "(record_origin = 'native' AND legacy_operator_ref IS NULL "
            "AND imported_at IS NULL AND imported_by_user_id IS NULL) "
            "OR (record_origin = 'legacy_import' AND operator_user_id IS NULL "
            "AND legacy_operator_ref IS NOT NULL AND imported_at IS NOT NULL "
            "AND imported_by_user_id IS NOT NULL)",
            name="legacy_provenance_consistency",
        ),
        Index("ix_archive_sources_manifest_sha", "manifest_sha256"),
        Index("ix_archive_sources_created", "created_at"),
    )


class ArchivePage(Base):
    """独立档案页面；不是 Origin，导入后不会自动进入回声池。"""

    __tablename__ = "archive_pages"

    id: Mapped[uuid.UUID] = _id_column()
    source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    page_id: Mapped[str] = mapped_column(String(200), nullable=False)
    content_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    source_file: Mapped[str] = mapped_column(String(1000), nullable=False)
    processed_file: Mapped[str] = mapped_column(String(1000), nullable=False)
    page_type: Mapped[str] = mapped_column(String(20), nullable=False)
    classification_confidence: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )
    classification_features: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )
    region_source: Mapped[str] = mapped_column(String(20), nullable=False)
    preprocess: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    historical_time_precision: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default=TimePrecision.UNKNOWN.value,
        server_default=TimePrecision.UNKNOWN.value,
    )
    historical_year: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    historical_month: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    historical_day: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)

    proofread_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=ArchiveProofreadStatus.MISSING.value,
        server_default=ArchiveProofreadStatus.MISSING.value,
    )
    review_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=ModerationStatus.PENDING.value,
        server_default=ModerationStatus.PENDING.value,
    )
    authorization_status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=AuthorizationStatus.MISSING.value,
        server_default=AuthorizationStatus.MISSING.value,
    )
    visibility: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=Visibility.PRIVATE.value,
        server_default=Visibility.PRIVATE.value,
    )

    upstream_ocr_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    upstream_manual_review_status: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    upstream_authorization_status: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    upstream_auth_label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = _created_at_column()
    updated_at: Mapped[datetime] = _updated_at_column()

    __table_args__ = (
        UniqueConstraint(
            "content_fingerprint", name="uq_archive_pages_content_fingerprint"
        ),
        CheckConstraint("length(trim(page_id)) > 0", name="page_id_not_empty"),
        CheckConstraint("length(page_id) <= 200", name="page_id_length"),
        CheckConstraint(
            "length(content_fingerprint) = 64", name="content_fingerprint_length"
        ),
        CheckConstraint("length(trim(source_file)) > 0", name="source_file_not_empty"),
        CheckConstraint(
            "length(trim(processed_file)) > 0", name="processed_file_not_empty"
        ),
        CheckConstraint(
            "page_type IN ('text', 'mixed', 'image', 'blank')",
            name="archive_page_type_valid",
        ),
        CheckConstraint(
            "classification_confidence IS NULL OR "
            "(classification_confidence >= 0 AND classification_confidence <= 1)",
            name="archive_confidence_range",
        ),
        CheckConstraint(
            "region_source IN ('automatic', 'manual', 'full_page')",
            name="archive_region_source_valid",
        ),
        CheckConstraint(
            "(historical_time_precision = 'unknown' "
            "AND historical_year IS NULL AND historical_month IS NULL AND historical_day IS NULL) "
            "OR (historical_time_precision = 'year' "
            "AND historical_year IS NOT NULL AND historical_year BETWEEN 1 AND 9999 "
            "AND historical_month IS NULL AND historical_day IS NULL) "
            "OR (historical_time_precision = 'month' "
            "AND historical_year IS NOT NULL AND historical_year BETWEEN 1 AND 9999 "
            "AND historical_month IS NOT NULL AND historical_month BETWEEN 1 AND 12 "
            "AND historical_day IS NULL) "
            "OR (historical_time_precision = 'day' "
            "AND historical_year IS NOT NULL AND historical_year BETWEEN 1 AND 9999 "
            "AND historical_month IS NOT NULL AND historical_month BETWEEN 1 AND 12 "
            "AND historical_day IS NOT NULL AND historical_day BETWEEN 1 AND 31)",
            name="archive_historical_time_consistent",
        ),
        CheckConstraint(
            f"proofread_status IN ({values_for(ArchiveProofreadStatus)})",
            name="proofread_status_valid",
        ),
        CheckConstraint(
            f"review_status IN ({values_for(ModerationStatus)})",
            name="review_status_valid",
        ),
        CheckConstraint(
            f"authorization_status IN ({values_for(AuthorizationStatus)})",
            name="authorization_status_valid",
        ),
        CheckConstraint(
            f"visibility IN ({values_for(Visibility)})",
            name="visibility_valid",
        ),
        Index("ix_archive_pages_source", "source_id"),
        Index("ix_archive_pages_page_id", "page_id"),
    )


class ArchiveFile(Base):
    """受保护档案文件：原图、完整页面图或分区图；磁盘只存内容寻址副本。"""

    __tablename__ = "archive_files"

    id: Mapped[uuid.UUID] = _id_column()
    archive_page_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_pages.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    ordinal: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default=text("0")
    )
    display_name: Mapped[str] = mapped_column(String(1000), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    media_type: Mapped[str] = mapped_column(String(64), nullable=False)
    box_x: Mapped[int | None] = mapped_column(Integer, nullable=True)
    box_y: Mapped[int | None] = mapped_column(Integer, nullable=True)
    box_width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    box_height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        UniqueConstraint(
            "archive_page_id", "role", "ordinal", name="uq_archive_files_role_ordinal"
        ),
        CheckConstraint(f"role IN ({values_for(ArchiveFileRole)})", name="role_valid"),
        CheckConstraint("ordinal >= 0", name="ordinal_nonnegative"),
        CheckConstraint(
            "length(trim(display_name)) > 0", name="display_name_not_empty"
        ),
        CheckConstraint("length(trim(storage_key)) > 0", name="storage_key_not_empty"),
        CheckConstraint("length(sha256) = 64", name="sha256_length"),
        CheckConstraint("size_bytes > 0", name="size_positive"),
        CheckConstraint("length(trim(media_type)) > 0", name="media_type_not_empty"),
        CheckConstraint(
            "role <> 'region' OR "
            "(box_x IS NOT NULL AND box_y IS NOT NULL "
            "AND box_width IS NOT NULL AND box_height IS NOT NULL "
            "AND box_x >= 0 AND box_y >= 0 AND box_width > 0 AND box_height > 0)",
            name="archive_region_box_required",
        ),
        Index("ix_archive_files_page", "archive_page_id"),
    )


class ArchiveTextVersion(Base):
    """OCR 原始文本与人工校对版本分开保存，绝不覆盖原始识别结果。"""

    __tablename__ = "archive_text_versions"

    id: Mapped[uuid.UUID] = _id_column()
    archive_page_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_pages.id", ondelete="CASCADE"),
        nullable=False,
    )
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    blocks: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    engine: Mapped[str | None] = mapped_column(String(100), nullable=True)
    external_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    upstream_updated_at: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        UniqueConstraint("archive_page_id", "kind", name="uq_archive_text_page_kind"),
        CheckConstraint(
            f"kind IN ({values_for(ArchiveTextKind)})", name="text_kind_valid"
        ),
        Index("ix_archive_text_page", "archive_page_id"),
    )


class ArchiveProofreadRevision(Base):
    """人工校对工作台的每次保存版本；草稿与正式提交均保留、不可原地覆盖。

    ``archive_text_versions`` 仍保存 OCR 原文与当前正式校对文本（兼容旧接口）；
    本表保存完整版本链。状态、提交时间、校对人与恢复来源都随版本保存。
    """

    __tablename__ = "archive_proofread_revisions"

    id: Mapped[uuid.UUID] = _id_column()
    archive_page_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_pages.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    uncertain_marks: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON, nullable=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = _created_at_column()
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    restored_from_revision_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_proofread_revisions.id", ondelete="SET NULL"),
        nullable=True,
    )
    # 可选：本次人工校对工作副本最初载入的是哪一次 OCR 识别结果。
    # 只记录关联，不改变/覆盖 OCR 版本，也不改变人工校对本身的版本链。
    source_ocr_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    # 历史导入：保留旧系统记录时间、旧done状态与旧操作者引用；
    # 新管理员只是导入执行人(imported_by_user_id)，不是历史校对创建者。
    record_origin: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=ArchiveRecordOrigin.NATIVE.value,
        server_default=ArchiveRecordOrigin.NATIVE.value,
    )
    legacy_source_table: Mapped[str | None] = mapped_column(String(64), nullable=True)
    legacy_source_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), nullable=True
    )
    legacy_original_status: Mapped[str | None] = mapped_column(
        String(24), nullable=True
    )
    legacy_operator_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    legacy_recorded_at_raw: Mapped[str | None] = mapped_column(Text, nullable=True)
    imported_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    imported_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )

    __table_args__ = (
        UniqueConstraint(
            "archive_page_id", "version_no", name="uq_archive_proofread_page_version"
        ),
        UniqueConstraint(
            "legacy_source_table",
            "legacy_source_id",
            name="uq_archive_proofread_legacy_source",
        ),
        CheckConstraint("version_no >= 1", name="version_no_positive"),
        CheckConstraint(
            f"status IN ({values_for(ArchiveProofreadRevisionStatus)})",
            name="status_valid",
        ),
        CheckConstraint(
            f"record_origin IN ({values_for(ArchiveRecordOrigin)})",
            name="record_origin_valid",
        ),
        CheckConstraint(
            "((record_origin = 'native' AND status = 'submitted' AND submitted_at IS NOT NULL) "
            "OR (record_origin = 'native' AND status = 'draft' AND submitted_at IS NULL) "
            "OR (record_origin = 'legacy_import' AND status = 'submitted' AND submitted_at IS NULL))",
            name="submitted_consistency",
        ),
        CheckConstraint(
            "(record_origin = 'native' AND legacy_source_table IS NULL "
            "AND legacy_source_id IS NULL AND legacy_original_status IS NULL "
            "AND legacy_operator_ref IS NULL AND legacy_recorded_at_raw IS NULL "
            "AND imported_at IS NULL AND imported_by_user_id IS NULL) "
            "OR (record_origin = 'legacy_import' AND status = 'submitted' "
            "AND submitted_at IS NULL AND created_by_user_id IS NULL "
            "AND restored_from_revision_id IS NULL AND source_ocr_run_id IS NULL "
            "AND legacy_source_table IS NOT NULL AND legacy_source_id IS NOT NULL "
            "AND legacy_original_status = 'done' AND legacy_operator_ref IS NOT NULL "
            "AND legacy_recorded_at_raw IS NOT NULL AND imported_at IS NOT NULL "
            "AND imported_by_user_id IS NOT NULL)",
            name="legacy_provenance_consistency",
        ),
        CheckConstraint(
            "restored_from_revision_id IS NULL OR status = 'submitted'",
            name="restored_only_submitted",
        ),
        Index("ix_archive_proofread_revisions_page", "archive_page_id"),
        Index(
            "ix_archive_proofread_revisions_source_ocr_run",
            "source_ocr_run_id",
        ),
    )


class ArchiveCollection(Base):
    """M2 业务漂流本；与导入批次分开，页面通过关联表归入一本漂流本。"""

    __tablename__ = "archive_collections"

    id: Mapped[uuid.UUID] = _id_column()
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = _created_at_column()
    updated_at: Mapped[datetime] = _updated_at_column()

    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0", name="title_not_empty"),
        CheckConstraint("length(title) <= 200", name="title_length"),
        Index("ix_archive_collections_created", "created_at"),
    )


class ArchiveCollectionPage(Base):
    """漂流本→档案页关联；一个档案页至多属于一本业务漂流本。"""

    __tablename__ = "archive_collection_pages"

    id: Mapped[uuid.UUID] = _id_column()
    collection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_collections.id", ondelete="CASCADE"),
        nullable=False,
    )
    archive_page_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_pages.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        UniqueConstraint("archive_page_id", name="uq_archive_collection_pages_page"),
        Index("ix_archive_collection_pages_collection", "collection_id"),
    )


class ArchiveEntry(Base):
    """M2 内容条目：不是页面本身，可来源多页/多分区；审核与授权独立状态。"""

    __tablename__ = "archive_entries"

    id: Mapped[uuid.UUID] = _id_column()
    entry_code: Mapped[str] = mapped_column(String(64), nullable=False)
    collection_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_collections.id", ondelete="RESTRICT"),
        nullable=False,
    )
    entry_type: Mapped[str] = mapped_column(String(32), nullable=False)
    author_display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    author_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    historical_time_precision: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default=TimePrecision.UNKNOWN.value,
        server_default=TimePrecision.UNKNOWN.value,
    )
    historical_year: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    historical_month: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    historical_day: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    raw_text: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    proofread_text: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    usage_scope: Mapped[str | None] = mapped_column(String(200), nullable=True)
    review_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default=ModerationStatus.PENDING.value,
        server_default=ModerationStatus.PENDING.value,
    )
    authorization_status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=AuthorizationStatus.MISSING.value,
        server_default=AuthorizationStatus.MISSING.value,
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = _created_at_column()
    updated_at: Mapped[datetime] = _updated_at_column()

    __table_args__ = (
        UniqueConstraint("entry_code", name="uq_archive_entries_entry_code"),
        CheckConstraint("length(trim(entry_code)) > 0", name="entry_code_not_empty"),
        CheckConstraint("length(entry_code) <= 64", name="entry_code_length"),
        CheckConstraint(
            "length(trim(author_display_name)) > 0", name="author_not_empty"
        ),
        CheckConstraint("length(author_display_name) <= 200", name="author_length"),
        CheckConstraint(
            f"entry_type IN ({values_for(ArchiveEntryType)})", name="entry_type_valid"
        ),
        CheckConstraint(
            f"review_status IN ({values_for(ModerationStatus)})",
            name="review_status_valid",
        ),
        CheckConstraint(
            f"authorization_status IN ({values_for(AuthorizationStatus)})",
            name="authorization_status_valid",
        ),
        CheckConstraint(
            "(historical_time_precision = 'unknown' AND historical_year IS NULL "
            "AND historical_month IS NULL AND historical_day IS NULL) "
            "OR (historical_time_precision = 'year' AND historical_year IS NOT NULL "
            "AND historical_year BETWEEN 1 AND 9999 AND historical_month IS NULL "
            "AND historical_day IS NULL) "
            "OR (historical_time_precision = 'month' AND historical_year IS NOT NULL "
            "AND historical_year BETWEEN 1 AND 9999 AND historical_month IS NOT NULL "
            "AND historical_month BETWEEN 1 AND 12 AND historical_day IS NULL) "
            "OR (historical_time_precision = 'day' AND historical_year IS NOT NULL "
            "AND historical_year BETWEEN 1 AND 9999 AND historical_month IS NOT NULL "
            "AND historical_month BETWEEN 1 AND 12 AND historical_day IS NOT NULL "
            "AND historical_day BETWEEN 1 AND 31)",
            name="historical_time_consistent",
        ),
        Index("ix_archive_entries_collection", "collection_id"),
        Index("ix_archive_entries_author_user", "author_user_id"),
    )


class ArchiveEntrySource(Base):
    """条目来源：多页、多分区、可保留当时采用的正式校对版本。"""

    __tablename__ = "archive_entry_sources"

    id: Mapped[uuid.UUID] = _id_column()
    entry_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_entries.id", ondelete="CASCADE"),
        nullable=False,
    )
    ordinal: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    archive_page_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_pages.id", ondelete="RESTRICT"),
        nullable=False,
    )
    region_file_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_files.id", ondelete="SET NULL"),
        nullable=True,
    )
    proofread_revision_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_proofread_revisions.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        CheckConstraint("ordinal >= 1", name="ordinal_positive"),
        Index("ix_archive_entry_sources_entry", "entry_id"),
        Index("ix_archive_entry_sources_page", "archive_page_id"),
    )


_ARCHIVE_TARGET_CHECK = (
    "(target_type = 'page' AND archive_page_id IS NOT NULL AND archive_entry_id IS NULL) "
    "OR (target_type = 'entry' AND archive_entry_id IS NOT NULL AND archive_page_id IS NULL)"
)


class ArchiveReview(Base):
    """M3 独立档案审核决定；append-only，和原声 moderation_records 分开。"""

    __tablename__ = "archive_reviews"

    id: Mapped[uuid.UUID] = _id_column()
    target_type: Mapped[str] = mapped_column(String(16), nullable=False)
    archive_page_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_pages.id", ondelete="RESTRICT"),
        nullable=True,
    )
    archive_entry_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_entries.id", ondelete="RESTRICT"),
        nullable=True,
    )
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        CheckConstraint(
            f"target_type IN ({values_for(ArchiveTargetType)})",
            name="target_type_valid",
        ),
        CheckConstraint(
            f"decision IN ({values_for(ArchiveReviewDecision)})", name="decision_valid"
        ),
        CheckConstraint(_ARCHIVE_TARGET_CHECK, name="target_consistent"),
        Index("ix_archive_reviews_page", "archive_page_id"),
        Index("ix_archive_reviews_entry", "archive_entry_id"),
        Index("ix_archive_reviews_created", "created_at"),
    )


class ArchiveAuthorization(Base):
    """M3 档案独立授权登记的 append-only 版本；8 项权限各自独立，不是原声授权。"""

    __tablename__ = "archive_authorizations"

    id: Mapped[uuid.UUID] = _id_column()
    target_type: Mapped[str] = mapped_column(String(16), nullable=False)
    archive_page_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_pages.id", ondelete="RESTRICT"),
        nullable=True,
    )
    archive_entry_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_entries.id", ondelete="RESTRICT"),
        nullable=True,
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    permission_digital_save: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    permission_internal_view: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    permission_public_display: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    permission_generate_origin: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    permission_allow_echo: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    permission_allow_recommendation: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    permission_allow_download: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    permission_external_ai: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    basis_text: Mapped[str] = mapped_column(Text, nullable=False)
    basis_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    recorded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = _created_at_column()
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    revocation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint("version_no >= 1", name="version_positive"),
        CheckConstraint(
            f"target_type IN ({values_for(ArchiveTargetType)})",
            name="target_type_valid",
        ),
        CheckConstraint(_ARCHIVE_TARGET_CHECK, name="target_consistent"),
        CheckConstraint(
            f"status IN ({values_for(ArchiveAuthorizationStatus)})", name="status_valid"
        ),
        CheckConstraint("length(trim(basis_text)) > 0", name="basis_not_empty"),
        UniqueConstraint(
            "archive_page_id",
            "version_no",
            name="uq_archive_authorizations_page_version",
        ),
        UniqueConstraint(
            "archive_entry_id",
            "version_no",
            name="uq_archive_authorizations_entry_version",
        ),
        Index("ix_archive_authorizations_page", "archive_page_id"),
        Index("ix_archive_authorizations_entry", "archive_entry_id"),
        Index("ix_archive_authorizations_created", "created_at"),
    )


class ArchiveAuthorizationEvent(Base):
    """档案授权事件流水：登记/撤回/到期；不记录依据全文到审计。"""

    __tablename__ = "archive_authorization_events"

    id: Mapped[uuid.UUID] = _id_column()
    authorization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_authorizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        CheckConstraint(
            f"action IN ({values_for(ArchiveAuthorizationEventAction)})",
            name="action_valid",
        ),
        Index("ix_archive_authorization_events_auth", "authorization_id"),
        Index("ix_archive_authorization_events_created", "created_at"),
    )


class ArchiveEntryOriginLink(Base):
    """M4 条目→原声关联：一页一条最多一条；保存生成/关联时的来源与授权快照。"""

    __tablename__ = "archive_entry_origin_links"

    id: Mapped[uuid.UUID] = _id_column()
    entry_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_entries.id", ondelete="RESTRICT"),
        nullable=False,
    )
    origin_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("origins.id", ondelete="RESTRICT"),
        nullable=False,
    )
    relation_type: Mapped[str] = mapped_column(String(16), nullable=False)
    authorization_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_authorizations.id", ondelete="SET NULL"),
        nullable=True,
    )
    linked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    provenance_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        CheckConstraint(
            f"relation_type IN ({values_for(ArchiveOriginLinkRelation)})",
            name="relation_type_valid",
        ),
        UniqueConstraint("entry_id", name="uq_archive_entry_origin_links_entry"),
        UniqueConstraint("origin_id", name="uq_archive_entry_origin_links_origin"),
        Index("ix_archive_entry_origin_links_entry", "entry_id"),
        Index("ix_archive_entry_origin_links_origin", "origin_id"),
    )


class ArchiveImportFailure(Base):
    """失败页面/文件路径/来源冲突的隔离记录；不创建可展示的 ArchivePage。"""

    __tablename__ = "archive_import_failures"

    id: Mapped[uuid.UUID] = _id_column()
    source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    page_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source_file: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    stage: Mapped[str] = mapped_column(String(32), nullable=False)
    error_code: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        CheckConstraint(
            "page_index IS NULL OR page_index > 0", name="page_index_positive"
        ),
        CheckConstraint("length(trim(stage)) > 0", name="stage_not_empty"),
        CheckConstraint("length(trim(error_code)) > 0", name="error_code_not_empty"),
        CheckConstraint("length(trim(message)) > 0", name="message_not_empty"),
        Index("ix_archive_failures_source", "source_id"),
    )


class ArchiveOcrRun(Base):
    """追加式 OCR 识别运行记录；不覆盖旧归档 OCR、人工校对或任何审核/授权/原声。"""

    __tablename__ = "archive_ocr_runs"

    id: Mapped[uuid.UUID] = _id_column()
    archive_page_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_pages.id", ondelete="CASCADE"),
        nullable=False,
    )
    archive_file_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("archive_files.id", ondelete="CASCADE"),
        nullable=False,
    )
    input_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    input_media_type: Mapped[str] = mapped_column(String(100), nullable=False)
    source_type: Mapped[str] = mapped_column(String(16), nullable=False)
    page_id: Mapped[str] = mapped_column(String(200), nullable=False)
    region_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    region_ordinal: Mapped[int | None] = mapped_column(Integer, nullable=True)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    model_version: Mapped[str | None] = mapped_column(String(100), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    raw_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    blocks: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    uncertain_marks: Mapped[list[dict[str, str]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    # VLM 的正式 Pydantic 校验结果（segments/self-report 候选等）；本地 RapidOCR 旧行为为 null。
    structured_result: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    error_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    external_confirmed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=false()
    )
    external_processing_basis: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = _created_at_column()

    __table_args__ = (
        UniqueConstraint(
            "archive_page_id", "version_no", name="uq_archive_ocr_runs_page_version"
        ),
        CheckConstraint("version_no > 0", name="version_no_positive"),
        CheckConstraint(
            f"status IN ({values_for(ArchiveOcrRunStatus)})", name="status_valid"
        ),
        CheckConstraint(
            f"source_type IN ({values_for(ArchiveOcrSourceType)})",
            name="source_type_valid",
        ),
        CheckConstraint("length(trim(provider)) > 0", name="provider_not_empty"),
        CheckConstraint("length(trim(model)) > 0", name="model_not_empty"),
        CheckConstraint("length(trim(page_id)) > 0", name="page_id_not_empty"),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="confidence_range",
        ),
        CheckConstraint(
            "(source_type = 'region' AND region_id IS NOT NULL AND region_ordinal IS NOT NULL) "
            "OR (source_type <> 'region' AND region_id IS NULL AND region_ordinal IS NULL)",
            name="region_fields_consistent",
        ),
        Index("ix_archive_ocr_runs_page_version", "archive_page_id", "version_no"),
        Index("ix_archive_ocr_runs_page_created", "archive_page_id", "created_at"),
    )
