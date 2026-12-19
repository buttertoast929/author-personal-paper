"""统一权限、可见性与物化公开时间。

所有读取接口都必须通过本模块判断，禁止只在页面隐藏。
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.enums import (
    AuthorizationRecordStatus,
    AuthorizationScope,
    AuthorizationStatus,
    LifecycleStatus,
    ModerationStatus,
    UserRole,
    Visibility,
)
from app.db.models import Authorization, ContentPermission, Echo, Origin, User


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def now_utc() -> datetime:
    return datetime.now(UTC)


def _permission_active(permission: ContentPermission, now: datetime) -> bool:
    return permission.expires_at is None or ensure_utc(permission.expires_at) > now


def active_membership(
    session: Session,
    *,
    origin_id: uuid.UUID | None = None,
    echo_id: uuid.UUID | None = None,
    user_id: uuid.UUID,
    now: datetime | None = None,
) -> bool:
    now = now or now_utc()
    if (origin_id is None) == (echo_id is None):
        raise ValueError("成员权限必须且只能指向一个内容")
    permissions = session.scalars(
        select(ContentPermission).where(
            ContentPermission.user_id == user_id,
            ContentPermission.permission == "view",
            ContentPermission.origin_id == origin_id
            if origin_id is not None
            else ContentPermission.echo_id == echo_id,
        )
    ).all()
    return any(_permission_active(item, now) for item in permissions)


def active_public_authorization(
    session: Session, origin_id: uuid.UUID, now: datetime | None = None
) -> bool:
    now = now or now_utc()
    records = session.scalars(
        select(Authorization).where(
            Authorization.origin_id == origin_id,
            Authorization.scope == AuthorizationScope.PUBLIC_DISPLAY.value,
            Authorization.status == AuthorizationRecordStatus.GRANTED.value,
        )
    ).all()
    return any(
        record.expires_at is None or ensure_utc(record.expires_at) > now
        for record in records
    )


def publicly_visible_origin(
    session: Session, origin: Origin, now: datetime | None = None
) -> bool:
    now = now or now_utc()
    if origin.lifecycle_status != LifecycleStatus.ACTIVE.value:
        return False
    if origin.visibility != Visibility.PUBLIC.value:
        return False
    if origin.moderation_status != ModerationStatus.APPROVED.value:
        return False
    if origin.authorization_status != AuthorizationStatus.GRANTED.value:
        return False
    if origin.publish_at is None or ensure_utc(origin.publish_at) > now:
        return False
    # M4：有档案条目的原声，公开可见性还取决于该条目最新的有效公开展示授权与审核。
    from app.services.archive_origins import archive_origin_public_gate

    if not archive_origin_public_gate(session, origin):
        return False
    return active_public_authorization(session, origin.id, now)


def can_view_origin(
    session: Session,
    origin: Origin,
    viewer: User | None,
    now: datetime | None = None,
) -> bool:
    """私有/指定成员/公开的统一入口，已删除内容一律不可见。"""

    now = now or now_utc()
    if origin.lifecycle_status == LifecycleStatus.DELETED.value:
        return False
    if viewer is not None and viewer.role == UserRole.ADMIN.value:
        return True
    if viewer is not None and origin.author_id == viewer.id:
        return origin.lifecycle_status in {
            LifecycleStatus.ACTIVE.value,
            LifecycleStatus.ARCHIVED.value,
            LifecycleStatus.WITHDRAWN.value,
        }
    if publicly_visible_origin(session, origin, now):
        return True
    return (
        origin.lifecycle_status == LifecycleStatus.ACTIVE.value
        and origin.visibility == Visibility.SELECTED.value
        and origin.moderation_status == ModerationStatus.APPROVED.value
        and viewer is not None
        and active_membership(session, origin_id=origin.id, user_id=viewer.id, now=now)
    )


def echo_basic_visible(
    session: Session,
    echo: Echo,
    origin: Origin,
    viewer: User | None,
    now: datetime | None = None,
) -> bool:
    """判断回声自身状态（调用方已经确认可查看所属原声）。"""

    now = now or now_utc()
    if echo.lifecycle_status == LifecycleStatus.DELETED.value:
        return False
    if viewer is not None and viewer.role == UserRole.ADMIN.value:
        return True
    if viewer is not None and echo.author_id == viewer.id:
        return echo.lifecycle_status in {
            LifecycleStatus.ACTIVE.value,
            LifecycleStatus.ARCHIVED.value,
            LifecycleStatus.WITHDRAWN.value,
        }
    if echo.lifecycle_status != LifecycleStatus.ACTIVE.value:
        return False
    if echo.moderation_status != ModerationStatus.APPROVED.value:
        return False
    if ensure_utc(echo.publish_at) > now:
        return False
    if echo.visibility == Visibility.PUBLIC.value:
        return True
    if echo.visibility == Visibility.SELECTED.value and viewer is not None:
        if viewer.id == origin.author_id:
            return True
        return active_membership(session, echo_id=echo.id, user_id=viewer.id, now=now)
    return False


def can_view_echo(
    session: Session,
    echo: Echo,
    origin: Origin,
    viewer: User | None,
    now: datetime | None = None,
) -> bool:
    now = now or now_utc()
    if not can_view_origin(session, origin, viewer, now):
        return False
    if not echo_basic_visible(session, echo, origin, viewer, now):
        return False
    if viewer is not None and (
        viewer.role == UserRole.ADMIN.value or viewer.id == echo.author_id
    ):
        return True
    # 普通读者必须能看见父回声，避免隐藏的父节点通过子回声泄露关系/正文。
    parent_id = echo.parent_echo_id
    seen: set[uuid.UUID] = set()
    while parent_id is not None:
        if parent_id in seen:
            return False
        seen.add(parent_id)
        parent = session.get(Echo, parent_id)
        if parent is None or parent.origin_id != origin.id:
            return False
        if not echo_basic_visible(session, parent, origin, viewer, now):
            return False
        parent_id = parent.parent_echo_id
    return True


def visible_echoes_for_origin(
    session: Session,
    origin: Origin,
    viewer: User | None,
    now: datetime | None = None,
) -> dict[uuid.UUID, Echo]:
    now = now or now_utc()
    if not can_view_origin(session, origin, viewer, now):
        return {}
    echoes = session.scalars(
        select(Echo).where(
            Echo.origin_id == origin.id,
            Echo.lifecycle_status != LifecycleStatus.DELETED.value,
        )
    ).all()
    visible = {
        echo.id: echo
        for echo in echoes
        if echo_basic_visible(session, echo, origin, viewer, now)
    }
    changed = True
    while changed:
        changed = False
        for echo_id, echo in list(visible.items()):
            if echo.parent_echo_id is not None and echo.parent_echo_id not in visible:
                del visible[echo_id]
                changed = True
    return visible


def clear_echo_publication_times(session: Session, origin_id: uuid.UUID) -> None:
    for echo in session.scalars(select(Echo).where(Echo.origin_id == origin_id)).all():
        if echo.published_at is not None:
            echo.published_at = None


def materialize_publications(session: Session, now: datetime | None = None) -> bool:
    """幂等记录已到公开时间且全部条件满足的原声/回声的实际公开时间。"""

    now = now or now_utc()
    changed = False

    origins = session.scalars(select(Origin)).all()
    public_origins: set[uuid.UUID] = set()
    for origin in origins:
        visible = publicly_visible_origin(session, origin, now)
        if visible:
            public_origins.add(origin.id)
            if origin.published_at is None:
                origin.published_at = now
                changed = True
        elif origin.published_at is not None:
            origin.published_at = None
            clear_echo_publication_times(session, origin.id)
            changed = True

    for echo in session.scalars(select(Echo)).all():
        due_public = (
            echo.origin_id in public_origins
            and echo.visibility == Visibility.PUBLIC.value
            and echo.lifecycle_status == LifecycleStatus.ACTIVE.value
            and echo.moderation_status == ModerationStatus.APPROVED.value
            and ensure_utc(echo.publish_at) <= now
        )
        if due_public and echo.published_at is None:
            echo.published_at = now
            changed = True
        elif not due_public and echo.published_at is not None:
            echo.published_at = None
            changed = True
    if changed:
        session.flush()
    return changed
