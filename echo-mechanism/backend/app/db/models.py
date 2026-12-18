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
