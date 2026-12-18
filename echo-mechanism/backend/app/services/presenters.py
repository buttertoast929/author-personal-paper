"""把 ORM 对象转换为对当前查看者安全的 API 响应模型。"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.enums import UserRole
from app.db.models import ContentPermission, Echo, Origin, User
from app.schemas.common import AuthorOut
from app.schemas.echo import EchoManagementOut, EchoOut
from app.schemas.origin import (
    ContentTimeOut,
    OriginDetailOut,
    OriginManagementOut,
    OriginSummaryOut,
)
from app.services.access import (
    ensure_utc,
    now_utc,
    visible_echoes_for_origin,
)
from app.services.tags import origin_tag_names


def author_out(user: User) -> AuthorOut:
    return AuthorOut(display_name=user.display_name, username=user.username)


def _members_for(
    session: Session,
    *,
    origin_id: uuid.UUID | None = None,
    echo_id: uuid.UUID | None = None,
) -> list[AuthorOut]:
    condition = (
        ContentPermission.origin_id == origin_id
        if origin_id is not None
        else ContentPermission.echo_id == echo_id
    )
    rows = session.execute(
        select(User)
        .join(ContentPermission, ContentPermission.user_id == User.id)
        .where(condition)
        .order_by(User.username)
    ).scalars()
    return [author_out(user) for user in rows]


def origin_author(
    session: Session, origin: Origin, viewer: User | None
) -> AuthorOut | None:
    show = (
        not origin.is_anonymous
        or viewer is not None
        and (viewer.id == origin.author_id or viewer.role == UserRole.ADMIN.value)
    )
    if not show:
        return None
    author = session.get(User, origin.author_id)
    return author_out(author) if author is not None else None


def echo_author(session: Session, echo: Echo, viewer: User | None) -> AuthorOut | None:
    show = (
        not echo.is_anonymous
        or viewer is not None
        and (viewer.id == echo.author_id or viewer.role == UserRole.ADMIN.value)
    )
    if not show:
        return None
    author = session.get(User, echo.author_id)
    return author_out(author) if author is not None else None


def _excerpt(body: str, limit: int = 140) -> str:
    compact = " ".join(body.split())
    return compact if len(compact) <= limit else compact[: limit - 1].rstrip() + "…"


def origin_summary(
    session: Session,
    origin: Origin,
    viewer: User | None,
    *,
    now=None,
) -> OriginSummaryOut:
    now = now or now_utc()
    visible_echoes = visible_echoes_for_origin(session, origin, viewer, now)
    return OriginSummaryOut(
        id=origin.id,
        title=origin.title,
        excerpt=_excerpt(origin.body),
        source_type=origin.source_type,
        is_anonymous=origin.is_anonymous,
        author=origin_author(session, origin, viewer),
        content_time=ContentTimeOut(
            precision=origin.content_time_precision,
            year=origin.content_created_year,
            month=origin.content_created_month,
            day=origin.content_created_day,
        ),
        publish_at=origin.publish_at,
        published_at=origin.published_at,
        created_at=origin.created_at,
        echo_count=len(visible_echoes),
        tags=origin_tag_names(session, origin.id),
    )


def origin_detail(
    session: Session, origin: Origin, viewer: User | None, *, now=None
) -> OriginDetailOut:
    now = now or now_utc()
    summary = origin_summary(session, origin, viewer, now=now)
    is_owner = viewer is not None and viewer.id == origin.author_id
    show_management = viewer is not None and (
        is_owner or viewer.role == UserRole.ADMIN.value
    )
    management = None
    if show_management:
        management = OriginManagementOut(
            lifecycle_status=origin.lifecycle_status,
            moderation_status=origin.moderation_status,
            authorization_status=origin.authorization_status,
            visibility=origin.visibility,
            is_anonymous=origin.is_anonymous,
            content_time_precision=origin.content_time_precision,
            members=_members_for(session, origin_id=origin.id),
        )
    return OriginDetailOut(
        **summary.model_dump(),
        body=origin.body,
        digitized_at=origin.digitized_at,
        is_owner=is_owner,
        can_manage=is_owner,
        management=management,
    )


def echo_out(
    session: Session,
    echo: Echo,
    origin: Origin,
    viewer: User | None,
    *,
    now=None,
    children: list[EchoOut] | None = None,
) -> EchoOut:
    now = now or now_utc()
    is_mine = viewer is not None and viewer.id == echo.author_id
    is_admin = viewer is not None and viewer.role == UserRole.ADMIN.value
    show_management = is_mine or is_admin
    management = None
    if show_management:
        management = EchoManagementOut(
            lifecycle_status=echo.lifecycle_status,
            moderation_status=echo.moderation_status,
            visibility=echo.visibility,
            is_anonymous=echo.is_anonymous,
            members=_members_for(session, echo_id=echo.id),
        )
    return EchoOut(
        id=echo.id,
        origin_id=echo.origin_id,
        parent_echo_id=echo.parent_echo_id,
        body=echo.body,
        is_anonymous=echo.is_anonymous,
        author=echo_author(session, echo, viewer),
        depth=echo.depth,
        created_at=echo.created_at,
        publish_at=echo.publish_at,
        published_at=echo.published_at,
        is_mine=is_mine,
        can_manage=is_mine,
        is_due=ensure_utc(echo.publish_at) <= now,
        management=management,
        children=children or [],
    )
