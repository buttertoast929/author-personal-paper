"""回声、回复、关系树、延迟公开和防循环规则。"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.enums import LifecycleStatus, ModerationStatus, Visibility
from app.db.models import ContentPermission, Echo, Origin, User, utc_now
from app.schemas.echo import (
    EchoCreateRequest,
    EchoOut,
    EchoReplyRequest,
    EchoTreeOut,
    EchoUpdateRequest,
)
from app.services.access import (
    can_view_echo,
    can_view_origin,
    ensure_utc,
    materialize_publications,
    visible_echoes_for_origin,
)
from app.services.audit import log_audit
from app.services.origins import resolve_members
from app.services.presenters import echo_out

MAX_ECHO_DEPTH = 20
MAX_TREE_DEPTH = 20
MAX_PAGE_SIZE = 50


def get_echo_or_404(session: Session, echo_id: uuid.UUID) -> Echo:
    echo = session.get(Echo, echo_id)
    if echo is None:
        raise HTTPException(status_code=404, detail="没有找到这条回声。")
    return echo


def ensure_echo_owner(echo: Echo, actor: User) -> None:
    if echo.author_id != actor.id:
        raise HTTPException(status_code=403, detail="只能管理自己的回声。")


def _replace_echo_members(session: Session, echo: Echo, identifiers: list[str]) -> None:
    session.execute(
        delete(ContentPermission).where(ContentPermission.echo_id == echo.id)
    )
    session.flush()
    for user in resolve_members(session, identifiers, owner_id=echo.author_id):
        session.add(
            ContentPermission(
                echo_id=echo.id,
                user_id=user.id,
                granted_by_user_id=echo.author_id,
                permission="view",
            )
        )
    session.flush()


def _clear_echo_members(session: Session, echo: Echo) -> None:
    session.execute(
        delete(ContentPermission).where(ContentPermission.echo_id == echo.id)
    )


def ensure_no_cycle(
    session: Session,
    *,
    origin_id: uuid.UUID,
    echo_id: uuid.UUID,
    parent_echo_id: uuid.UUID | None,
) -> None:
    """沿父链向上遍历；若回到自身、发现环或跨原声，拒绝关系变更。

    当前 API 不提供更改父回声的入口；该检查仍用于创建回声和未来关系调整，
    防止任何调用路径绕过树形结构约束。
    """

    current = parent_echo_id
    visited: set[uuid.UUID] = set()
    while current is not None:
        if current == echo_id or current in visited:
            raise HTTPException(status_code=422, detail="回声关系不能形成循环。")
        visited.add(current)
        parent = session.get(Echo, current)
        if parent is None or parent.origin_id != origin_id:
            raise HTTPException(
                status_code=422, detail="父回声不存在或不属于这条原声。"
            )
        if parent.depth >= MAX_ECHO_DEPTH:
            raise HTTPException(status_code=422, detail="回声最多嵌套 20 层。")
        current = parent.parent_echo_id


def _validate_user_can_reply(
    session: Session, actor: User, origin: Origin, parent: Echo | None, now: datetime
) -> None:
    if origin.lifecycle_status != LifecycleStatus.ACTIVE.value or not can_view_origin(
        session, origin, actor, now
    ):
        raise HTTPException(status_code=404, detail="没有找到这段原声。")
    if parent is not None:
        if parent.origin_id != origin.id:
            raise HTTPException(status_code=422, detail="父回声不属于这条原声。")
        if not can_view_echo(session, parent, origin, actor, now):
            raise HTTPException(status_code=404, detail="没有找到要回复的回声。")


def create_echo(
    session: Session, actor: User, origin: Origin, data: EchoCreateRequest
) -> Echo:
    now = utc_now()
    parent = session.get(Echo, data.parent_echo_id) if data.parent_echo_id else None
    if data.parent_echo_id is not None and parent is None:
        raise HTTPException(status_code=422, detail="父回声不存在或不属于这条原声。")
    _validate_user_can_reply(session, actor, origin, parent, now)
    echo_id = uuid.uuid4()
    ensure_no_cycle(
        session,
        origin_id=origin.id,
        echo_id=echo_id,
        parent_echo_id=data.parent_echo_id,
    )
    depth = 0 if parent is None else parent.depth + 1
    if depth > MAX_ECHO_DEPTH:
        raise HTTPException(status_code=422, detail="回声最多嵌套 20 层。")
    publish_at = data.publish_at or now
    echo = Echo(
        id=echo_id,
        origin_id=origin.id,
        parent_echo_id=data.parent_echo_id,
        author_id=actor.id,
        body=data.body,
        depth=depth,
        is_anonymous=data.is_anonymous,
        visibility=data.visibility.value,
        moderation_status=ModerationStatus.PENDING.value,
        lifecycle_status=LifecycleStatus.ACTIVE.value,
        publish_at=publish_at,
    )
    session.add(echo)
    session.flush()
    if data.visibility is Visibility.SELECTED:
        _replace_echo_members(session, echo, data.member_identifiers)
    materialize_publications(session, now)
    log_audit(
        session,
        actor_user_id=actor.id,
        action="echo.created",
        resource_type="echo",
        resource_id=echo.id,
        details={"from": echo.moderation_status, "scope": echo.visibility},
    )
    session.commit()
    session.refresh(echo)
    return echo


def create_reply(
    session: Session, actor: User, parent: Echo, data: EchoReplyRequest
) -> Echo:
    origin = session.get(Origin, parent.origin_id)
    if origin is None:
        raise HTTPException(status_code=404, detail="没有找到这段原声。")
    request = EchoCreateRequest(
        body=data.body,
        parent_echo_id=parent.id,
        is_anonymous=data.is_anonymous,
        visibility=data.visibility,
        publish_at=data.publish_at,
        member_identifiers=data.member_identifiers,
    )
    return create_echo(session, actor, origin, request)


def update_echo(
    session: Session, actor: User, echo: Echo, data: EchoUpdateRequest
) -> Echo:
    ensure_echo_owner(echo, actor)
    if echo.lifecycle_status != LifecycleStatus.ACTIVE.value:
        raise HTTPException(status_code=409, detail="已归档的回声不可编辑。")
    now = utc_now()
    fields = data.model_fields_set
    content_changed = False
    old_visibility = echo.visibility
    if "body" in fields and data.body is not None:
        content_changed = data.body != echo.body
        echo.body = data.body
    if "is_anonymous" in fields and data.is_anonymous is not None:
        echo.is_anonymous = data.is_anonymous
    if "visibility" in fields and data.visibility is not None:
        echo.visibility = data.visibility.value
    if "publish_at" in fields and data.publish_at is not None:
        echo.publish_at = data.publish_at
    final_visibility = Visibility(echo.visibility)
    if data.member_identifiers is not None and data.member_identifiers:
        if final_visibility is not Visibility.SELECTED:
            raise HTTPException(
                status_code=422, detail="只有“指定成员可见”时才能设置成员。"
            )
        _replace_echo_members(session, echo, data.member_identifiers)
    elif (
        final_visibility is Visibility.SELECTED and data.member_identifiers is not None
    ):
        # 显式空名单且最终范围仍为 selected：清空旧成员。
        _replace_echo_members(session, echo, [])
    elif final_visibility is not Visibility.SELECTED:
        # 空名单不构成“设置成员”；旧客户端在非 selected 范围发送 [] 是允许的无操作。
        # 非空名单仍严格拒绝（只有 selected 才能设置成员）。
        _clear_echo_members(session, echo)
    if content_changed:
        echo.moderation_status = ModerationStatus.PENDING.value
    echo.published_at = None
    echo.updated_at = now
    session.flush()
    materialize_publications(session, now)
    log_audit(
        session,
        actor_user_id=actor.id,
        action="echo.updated",
        resource_type="echo",
        resource_id=echo.id,
        details={
            "fields": ",".join(sorted(fields)),
            "from": old_visibility,
            "to": echo.visibility,
        },
    )
    session.commit()
    session.refresh(echo)
    return echo


def submit_echo(session: Session, actor: User, echo: Echo) -> Echo:
    ensure_echo_owner(echo, actor)
    if echo.lifecycle_status != LifecycleStatus.ACTIVE.value:
        raise HTTPException(status_code=409, detail="只有有效的回声可以提交审核。")
    if echo.moderation_status in {
        ModerationStatus.PENDING.value,
        ModerationStatus.APPROVED.value,
    }:
        return echo
    old = echo.moderation_status
    echo.moderation_status = ModerationStatus.PENDING.value
    echo.updated_at = utc_now()
    session.flush()
    materialize_publications(session)
    log_audit(
        session,
        actor_user_id=actor.id,
        action="echo.submitted",
        resource_type="echo",
        resource_id=echo.id,
        details={"from": old, "to": echo.moderation_status},
    )
    session.commit()
    session.refresh(echo)
    return echo


def archive_echo(session: Session, actor: User, echo: Echo) -> Echo:
    ensure_echo_owner(echo, actor)
    if echo.lifecycle_status == LifecycleStatus.ARCHIVED.value:
        return echo
    if echo.lifecycle_status != LifecycleStatus.ACTIVE.value:
        raise HTTPException(status_code=409, detail="这条回声当前不可归档。")
    old = echo.lifecycle_status
    echo.lifecycle_status = LifecycleStatus.ARCHIVED.value
    echo.published_at = None
    echo.updated_at = utc_now()
    session.flush()
    materialize_publications(session)
    log_audit(
        session,
        actor_user_id=actor.id,
        action="echo.archived",
        resource_type="echo",
        resource_id=echo.id,
        details={"from": old, "to": echo.lifecycle_status},
    )
    session.commit()
    session.refresh(echo)
    return echo


def echo_tree(
    session: Session,
    origin: Origin,
    viewer: User | None,
    *,
    limit: int = 20,
    offset: int = 0,
    max_depth: int = 8,
) -> EchoTreeOut:
    now = utc_now()
    limit = max(1, min(limit, MAX_PAGE_SIZE))
    offset = max(0, offset)
    max_depth = max(0, min(max_depth, MAX_TREE_DEPTH))
    visible = visible_echoes_for_origin(session, origin, viewer, now)
    by_parent: dict[uuid.UUID | None, list[Echo]] = defaultdict(list)
    for echo in visible.values():
        by_parent[echo.parent_echo_id].append(echo)
    for children in by_parent.values():
        children.sort(key=lambda item: (ensure_utc(item.created_at), str(item.id)))
    all_roots = sorted(
        by_parent.get(None, []),
        key=lambda item: (ensure_utc(item.created_at), str(item.id)),
        reverse=True,
    )
    selected_roots = all_roots[offset : offset + limit]

    def build(echo: Echo) -> EchoOut:
        children: list[EchoOut] = []
        if echo.depth < max_depth:
            children = [build(child) for child in by_parent.get(echo.id, [])]
        return echo_out(session, echo, origin, viewer, now=now, children=children)

    items = [build(root) for root in selected_roots]
    return EchoTreeOut(
        origin_id=origin.id,
        items=items,
        total=len(visible),
        root_total=len(all_roots),
        limit=limit,
        offset=offset,
        max_depth=max_depth,
    )


def list_my_echoes(
    session: Session, actor: User, *, limit: int = 50, offset: int = 0
) -> tuple[list[EchoOut], int]:
    limit = max(1, min(limit, MAX_PAGE_SIZE))
    offset = max(0, offset)
    echoes = session.scalars(
        select(Echo).where(Echo.author_id == actor.id).order_by(Echo.created_at.desc())
    ).all()
    now = utc_now()
    page = echoes[offset : offset + limit]
    items: list[EchoOut] = []
    for echo in page:
        origin = session.get(Origin, echo.origin_id)
        if origin is None:
            continue
        items.append(echo_out(session, echo, origin, actor, now=now))
    return items, len(echoes)


def viewed_echo(
    session: Session, echo: Echo, origin: Origin, viewer: User | None
) -> EchoOut:
    return echo_out(session, echo, origin, viewer)
