"""原声、审核提交、授权授予与撤回的事务化业务规则。"""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.db.enums import (
    AuthorizationRecordStatus,
    AuthorizationScope,
    AuthorizationStatus,
    LifecycleStatus,
    ModerationStatus,
    Visibility,
)
from app.db.models import (
    Authorization,
    ContentPermission,
    Origin,
    User,
    utc_now,
)
from app.schemas.common import validate_content_time_fields
from app.schemas.origin import (
    AuthorizationGrantRequest,
    AuthorizationOut,
    AuthorizationRevokeRequest,
    OriginCreateRequest,
    OriginUpdateRequest,
)
from app.services.access import (
    clear_echo_publication_times,
    ensure_utc,
    materialize_publications,
)
from app.services.audit import log_audit
from app.services.tags import replace_origin_tags


def get_origin_or_404(session: Session, origin_id: uuid.UUID) -> Origin:
    origin = session.get(Origin, origin_id)
    if origin is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="没有找到这段原声。"
        )
    return origin


def ensure_origin_owner(origin: Origin, actor: User) -> None:
    if origin.author_id != actor.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="只能管理自己的原声。"
        )


def resolve_members(
    session: Session, identifiers: list[str], *, owner_id: uuid.UUID | None = None
) -> list[User]:
    users: list[User] = []
    seen: set[uuid.UUID] = set()
    for identifier in identifiers:
        normalized = identifier.strip().lower()
        if not normalized:
            continue
        user = session.scalar(
            select(User).where(
                or_(
                    func.lower(User.email) == normalized,
                    func.lower(User.username) == normalized,
                )
            )
        )
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"找不到可用的成员：{identifier}",
            )
        if owner_id is not None and user.id == owner_id:
            continue
        if user.id not in seen:
            seen.add(user.id)
            users.append(user)
    return users


def _replace_origin_members(
    session: Session, origin: Origin, identifiers: list[str]
) -> None:
    session.execute(
        delete(ContentPermission).where(ContentPermission.origin_id == origin.id)
    )
    session.flush()
    for user in resolve_members(session, identifiers, owner_id=origin.author_id):
        session.add(
            ContentPermission(
                origin_id=origin.id,
                user_id=user.id,
                granted_by_user_id=origin.author_id,
                permission="view",
            )
        )
    session.flush()


def _clear_origin_members(session: Session, origin: Origin) -> None:
    session.execute(
        delete(ContentPermission).where(ContentPermission.origin_id == origin.id)
    )


def _revoke_active_public_grants(
    session: Session, origin: Origin, *, reason: str, actor_id: uuid.UUID, now: datetime
) -> None:
    grants = session.scalars(
        select(Authorization).where(
            Authorization.origin_id == origin.id,
            Authorization.scope == AuthorizationScope.PUBLIC_DISPLAY.value,
            Authorization.status == AuthorizationRecordStatus.GRANTED.value,
        )
    ).all()
    if not grants:
        if origin.authorization_status == AuthorizationStatus.GRANTED.value:
            origin.authorization_status = AuthorizationStatus.REVOKED.value
        return
    for grant in grants:
        grant.status = AuthorizationRecordStatus.REVOKED.value
        grant.revoked_at = now
        grant.revocation_reason = reason
    origin.authorization_status = AuthorizationStatus.REVOKED.value
    log_audit(
        session,
        actor_user_id=actor_id,
        action="authorization.auto_revoked",
        resource_type="origin",
        resource_id=origin.id,
        details={
            "scope": AuthorizationScope.PUBLIC_DISPLAY.value,
            "reason_code": reason[:100],
        },
    )


def create_origin(session: Session, actor: User, data: OriginCreateRequest) -> Origin:
    now = utc_now()
    publish_at = data.publish_at
    if data.visibility is Visibility.PUBLIC and publish_at is None:
        publish_at = now
    origin = Origin(
        author_id=actor.id,
        title=data.title,
        body=data.body,
        source_type=data.source_type,
        visibility=data.visibility.value,
        is_anonymous=data.is_anonymous,
        lifecycle_status=LifecycleStatus.ACTIVE.value,
        moderation_status=ModerationStatus.PENDING.value,
        authorization_status=AuthorizationStatus.MISSING.value,
        content_time_precision=data.content_time_precision.value,
        content_created_year=data.content_created_year,
        content_created_month=data.content_created_month,
        content_created_day=data.content_created_day,
        digitized_at=data.digitized_at,
        publish_at=publish_at,
    )
    session.add(origin)
    session.flush()
    replace_origin_tags(session, origin.id, data.tag_names)
    if data.visibility is Visibility.SELECTED:
        _replace_origin_members(session, origin, data.member_identifiers)
    log_audit(
        session,
        actor_user_id=actor.id,
        action="origin.created",
        resource_type="origin",
        resource_id=origin.id,
        details={"visibility": origin.visibility, "to": origin.moderation_status},
    )
    session.commit()
    session.refresh(origin)
    return origin


def update_origin(
    session: Session, actor: User, origin: Origin, data: OriginUpdateRequest
) -> Origin:
    ensure_origin_owner(origin, actor)
    if origin.lifecycle_status != LifecycleStatus.ACTIVE.value:
        raise HTTPException(status_code=409, detail="已归档或撤回的原声不可编辑。")
    now = utc_now()
    fields = data.model_fields_set
    old_visibility = origin.visibility

    precision = (
        data.content_time_precision.value
        if "content_time_precision" in fields
        and data.content_time_precision is not None
        else origin.content_time_precision
    )
    year = (
        data.content_created_year
        if "content_created_year" in fields
        else origin.content_created_year
    )
    month = (
        data.content_created_month
        if "content_created_month" in fields
        else origin.content_created_month
    )
    day = (
        data.content_created_day
        if "content_created_day" in fields
        else origin.content_created_day
    )
    validate_content_time_fields(precision, year, month, day)

    content_changed = False
    if "title" in fields and data.title is not None:
        content_changed |= data.title != origin.title
        origin.title = data.title
    if "body" in fields and data.body is not None:
        content_changed |= data.body != origin.body
        origin.body = data.body
    if "source_type" in fields and data.source_type is not None:
        content_changed |= data.source_type != origin.source_type
        origin.source_type = data.source_type
    if (
        precision != origin.content_time_precision
        or year != origin.content_created_year
        or month != origin.content_created_month
        or day != origin.content_created_day
    ):
        content_changed = True
    origin.content_time_precision = precision
    origin.content_created_year = year
    origin.content_created_month = month
    origin.content_created_day = day
    if "digitized_at" in fields:
        origin.digitized_at = data.digitized_at
    if "is_anonymous" in fields and data.is_anonymous is not None:
        origin.is_anonymous = data.is_anonymous
    if (
        "tag_names" in fields
        and data.tag_names is not None
        and replace_origin_tags(session, origin.id, data.tag_names)
    ):
        content_changed = True

    if "visibility" in fields and data.visibility is not None:
        origin.visibility = data.visibility.value
    if "publish_at" in fields:
        origin.publish_at = data.publish_at
    if origin.visibility == Visibility.PUBLIC.value and origin.publish_at is None:
        origin.publish_at = now

    final_visibility = Visibility(origin.visibility)
    if data.member_identifiers is not None and data.member_identifiers:
        if final_visibility is not Visibility.SELECTED:
            raise HTTPException(
                status_code=422, detail="只有“指定成员可见”时才能设置成员。"
            )
        _replace_origin_members(session, origin, data.member_identifiers)
    elif (
        final_visibility is Visibility.SELECTED and data.member_identifiers is not None
    ):
        # 显式空名单且最终范围仍为 selected：清空旧成员。
        _replace_origin_members(session, origin, [])
    elif final_visibility is not Visibility.SELECTED:
        # 空名单不构成“设置成员”；旧客户端在非 selected 范围发送 [] 是允许的无操作。
        # 非空名单仍严格拒绝（只有 selected 才能设置成员）。
        _clear_origin_members(session, origin)

    if content_changed:
        origin.moderation_status = ModerationStatus.PENDING.value
        _revoke_active_public_grants(
            session,
            origin,
            reason="内容修改后需重新确认授权",
            actor_id=actor.id,
            now=now,
        )
    origin.updated_at = now
    origin.published_at = None
    clear_echo_publication_times(session, origin.id)
    session.flush()
    materialize_publications(session, now)
    log_audit(
        session,
        actor_user_id=actor.id,
        action="origin.updated",
        resource_type="origin",
        resource_id=origin.id,
        details={
            "fields": ",".join(sorted(fields)),
            "from": old_visibility,
            "to": origin.visibility,
        },
    )
    session.commit()
    session.refresh(origin)
    return origin


def submit_origin(session: Session, actor: User, origin: Origin) -> Origin:
    ensure_origin_owner(origin, actor)
    if origin.lifecycle_status != LifecycleStatus.ACTIVE.value:
        raise HTTPException(status_code=409, detail="只有有效的原声可以提交审核。")
    if origin.moderation_status in {
        ModerationStatus.PENDING.value,
        ModerationStatus.APPROVED.value,
    }:
        return origin
    old = origin.moderation_status
    origin.moderation_status = ModerationStatus.PENDING.value
    origin.updated_at = utc_now()
    session.flush()
    materialize_publications(session)
    log_audit(
        session,
        actor_user_id=actor.id,
        action="origin.submitted",
        resource_type="origin",
        resource_id=origin.id,
        details={"from": old, "to": origin.moderation_status},
    )
    session.commit()
    session.refresh(origin)
    return origin


def archive_origin(session: Session, actor: User, origin: Origin) -> Origin:
    ensure_origin_owner(origin, actor)
    if origin.lifecycle_status == LifecycleStatus.ARCHIVED.value:
        return origin
    if origin.lifecycle_status != LifecycleStatus.ACTIVE.value:
        raise HTTPException(status_code=409, detail="这段原声当前不可归档。")
    now = utc_now()
    old = origin.lifecycle_status
    origin.lifecycle_status = LifecycleStatus.ARCHIVED.value
    origin.archived_at = now
    origin.published_at = None
    clear_echo_publication_times(session, origin.id)
    _revoke_active_public_grants(
        session, origin, reason="原声已归档", actor_id=actor.id, now=now
    )
    origin.updated_at = now
    session.flush()
    materialize_publications(session, now)
    log_audit(
        session,
        actor_user_id=actor.id,
        action="origin.archived",
        resource_type="origin",
        resource_id=origin.id,
        details={"from": old, "to": origin.lifecycle_status},
    )
    session.commit()
    session.refresh(origin)
    return origin


def grant_public_authorization(
    session: Session, actor: User, origin: Origin, data: AuthorizationGrantRequest
) -> Authorization:
    ensure_origin_owner(origin, actor)
    if origin.lifecycle_status != LifecycleStatus.ACTIVE.value:
        raise HTTPException(status_code=409, detail="只有有效的原声可以确认公开授权。")
    now = utc_now()
    if data.expires_at is not None and ensure_utc(data.expires_at) <= now:
        raise HTTPException(status_code=422, detail="授权到期时间必须晚于当前时间。")
    scope = data.scope
    grants = session.scalars(
        select(Authorization).where(
            Authorization.origin_id == origin.id,
            Authorization.scope == scope,
            Authorization.status == AuthorizationRecordStatus.GRANTED.value,
        )
    ).all()
    active = [
        grant
        for grant in grants
        if grant.expires_at is None or ensure_utc(grant.expires_at) > now
    ]
    if active:
        return active[0]
    for expired in grants:
        expired.status = AuthorizationRecordStatus.EXPIRED.value
    record = Authorization(
        origin_id=origin.id,
        scope=scope,
        status=AuthorizationRecordStatus.GRANTED.value,
        grantor_user_id=actor.id,
        recorded_by_user_id=actor.id,
        granted_at=now,
        expires_at=data.expires_at,
        evidence_ref=data.evidence_ref,
    )
    session.add(record)
    origin.authorization_status = AuthorizationStatus.GRANTED.value
    origin.updated_at = now
    session.flush()
    materialize_publications(session, now)
    log_audit(
        session,
        actor_user_id=actor.id,
        action="authorization.granted",
        resource_type="origin",
        resource_id=origin.id,
        details={"scope": scope, "to": AuthorizationStatus.GRANTED.value},
    )
    session.commit()
    session.refresh(record)
    session.refresh(origin)
    return record


def revoke_public_authorization(
    session: Session, actor: User, origin: Origin, data: AuthorizationRevokeRequest
) -> Origin:
    ensure_origin_owner(origin, actor)
    now = utc_now()
    grants = session.scalars(
        select(Authorization).where(
            Authorization.origin_id == origin.id,
            Authorization.scope == data.scope,
            Authorization.status == AuthorizationRecordStatus.GRANTED.value,
        )
    ).all()
    if not grants:
        raise HTTPException(
            status_code=409, detail="当前没有已授予的公开授权可供撤回。"
        )
    for grant in grants:
        grant.status = (
            AuthorizationRecordStatus.EXPIRED.value
            if grant.expires_at is not None and ensure_utc(grant.expires_at) <= now
            else AuthorizationRecordStatus.REVOKED.value
        )
        if grant.status == AuthorizationRecordStatus.REVOKED.value:
            grant.revoked_at = now
            grant.revocation_reason = data.reason or "作者撤回公开授权"
    origin.authorization_status = AuthorizationStatus.REVOKED.value
    origin.published_at = None
    clear_echo_publication_times(session, origin.id)
    origin.updated_at = now
    session.flush()
    materialize_publications(session, now)
    log_audit(
        session,
        actor_user_id=actor.id,
        action="authorization.revoked",
        resource_type="origin",
        resource_id=origin.id,
        details={
            "scope": data.scope,
            "from": AuthorizationStatus.GRANTED.value,
            "to": origin.authorization_status,
        },
    )
    session.commit()
    session.refresh(origin)
    return origin


def authorization_out(
    record: Authorization, origin_title: str | None = None
) -> AuthorizationOut:
    return AuthorizationOut(
        id=record.id,
        origin_id=record.origin_id,
        origin_title=origin_title,
        scope=record.scope,
        status=record.status,
        granted_at=record.granted_at,
        expires_at=record.expires_at,
        revoked_at=record.revoked_at,
        revocation_reason=record.revocation_reason,
        evidence_ref=record.evidence_ref,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )
