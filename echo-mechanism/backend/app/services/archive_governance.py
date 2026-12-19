"""M3 独立档案审核与 8 项授权登记。审核与授权独立；本服务不公开/不创建原声。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.enums import (
    ArchiveAuthorizationEventAction,
    ArchiveAuthorizationStatus,
    ArchiveReviewDecision,
    ArchiveTargetType,
)
from app.db.models import (
    ArchiveAuthorization,
    ArchiveAuthorizationEvent,
    ArchiveEntry,
    ArchivePage,
    ArchiveReview,
    User,
    utc_now,
)
from app.schemas.archive_governance import (
    ArchiveAuthorizationCreateRequest,
    ArchiveAuthorizationListOut,
    ArchiveAuthorizationOut,
    ArchiveAuthorizationRevokeRequest,
    ArchivePermissions,
    ArchiveReviewCreateRequest,
    ArchiveReviewListOut,
    ArchiveReviewOut,
)
from app.services.audit import log_audit
from app.services.presenters import author_out

PERMISSION_COLUMNS: dict[str, str] = {
    "digital_save": "permission_digital_save",
    "internal_view": "permission_internal_view",
    "public_display": "permission_public_display",
    "generate_origin": "permission_generate_origin",
    "allow_echo": "permission_allow_echo",
    "allow_recommendation": "permission_allow_recommendation",
    "allow_download": "permission_allow_download",
    "external_ai": "permission_external_ai",
}


def _target_column(target_type: str):
    if target_type == ArchiveTargetType.PAGE.value:
        return ArchiveAuthorization.archive_page_id
    return ArchiveAuthorization.archive_entry_id


def _get_target(session: Session, target_type: str, target_id: uuid.UUID):
    if target_type == ArchiveTargetType.PAGE.value:
        target = session.get(ArchivePage, target_id)
        if target is None:
            raise HTTPException(status_code=404, detail="找不到要审核/登记的档案页。")
        return target
    if target_type == ArchiveTargetType.ENTRY.value:
        target = session.get(ArchiveEntry, target_id)
        if target is None:
            raise HTTPException(status_code=404, detail="找不到要审核/登记的内容条目。")
        return target
    raise HTTPException(status_code=422, detail="target_type 只能是 page 或 entry。")


def _target_id(review_or_auth: ArchiveReview | ArchiveAuthorization) -> uuid.UUID:
    if review_or_auth.target_type == ArchiveTargetType.PAGE.value:
        assert review_or_auth.archive_page_id is not None
        return review_or_auth.archive_page_id
    assert review_or_auth.archive_entry_id is not None
    return review_or_auth.archive_entry_id


def _review_out(session: Session, review: ArchiveReview) -> ArchiveReviewOut:
    reviewer = (
        session.get(User, review.reviewer_user_id) if review.reviewer_user_id else None
    )
    return ArchiveReviewOut(
        id=review.id,
        target_type=ArchiveTargetType(review.target_type),
        target_id=_target_id(review),
        decision=ArchiveReviewDecision(review.decision),
        notes=review.notes,
        reviewer=author_out(reviewer) if reviewer is not None else None,
        created_at=review.created_at,
    )


def list_reviews(
    session: Session,
    *,
    target_type: str | None,
    target_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> ArchiveReviewListOut:
    conditions = []
    if target_type is not None:
        conditions.append(ArchiveReview.target_type == target_type)
    if target_id is not None:
        if target_type == ArchiveTargetType.PAGE.value:
            conditions.append(ArchiveReview.archive_page_id == target_id)
        elif target_type == ArchiveTargetType.ENTRY.value:
            conditions.append(ArchiveReview.archive_entry_id == target_id)
        else:
            conditions.extend(
                [
                    (
                        (ArchiveReview.archive_page_id == target_id)
                        | (ArchiveReview.archive_entry_id == target_id)
                    )
                ]
            )
    total = int(
        session.scalar(
            select(func.count()).select_from(ArchiveReview).where(*conditions)
        )
        or 0
    )
    rows = session.scalars(
        select(ArchiveReview)
        .where(*conditions)
        .order_by(ArchiveReview.created_at.desc(), ArchiveReview.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return ArchiveReviewListOut(
        items=[_review_out(session, row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def create_review(
    session: Session,
    request: ArchiveReviewCreateRequest,
    *,
    actor: User,
) -> ArchiveReviewOut:
    target_type = request.target_type.value
    target = _get_target(session, target_type, request.target_id)
    review = ArchiveReview(
        target_type=target_type,
        archive_page_id=request.target_id if target_type == "page" else None,
        archive_entry_id=request.target_id if target_type == "entry" else None,
        decision=request.decision.value,
        notes=request.notes,
        reviewer_user_id=actor.id,
    )
    # 审核决定是独立状态；不会触碰 authorization_status 或可见性/原声。
    target.review_status = request.decision.value
    session.add(review)
    session.flush()
    log_audit(
        session,
        actor_user_id=actor.id,
        action="archive.review_recorded",
        resource_type="archive_review",
        resource_id=review.id,
        details={"scope": target_type, "decision": request.decision.value},
    )
    session.commit()
    return _review_out(session, review)


def _permissions_out(record: ArchiveAuthorization) -> ArchivePermissions:
    return ArchivePermissions(
        **{
            key: bool(getattr(record, column))
            for key, column in PERMISSION_COLUMNS.items()
        }
    )


def _effective_status(
    record: ArchiveAuthorization, now: datetime | None = None
) -> ArchiveAuthorizationStatus:
    current_status = ArchiveAuthorizationStatus(record.status)
    if (
        current_status
        in (
            ArchiveAuthorizationStatus.GRANTED,
            ArchiveAuthorizationStatus.PARTIALLY_GRANTED,
        )
        and record.expires_at is not None
    ):
        expires = record.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=UTC)
        if expires <= (now or utc_now()):
            return ArchiveAuthorizationStatus.EXPIRED
    return current_status


def _authorization_out(
    session: Session, record: ArchiveAuthorization
) -> ArchiveAuthorizationOut:
    recorded_by = (
        session.get(User, record.recorded_by_user_id)
        if record.recorded_by_user_id
        else None
    )
    revoked_by = (
        session.get(User, record.revoked_by_user_id)
        if record.revoked_by_user_id
        else None
    )
    return ArchiveAuthorizationOut(
        id=record.id,
        target_type=ArchiveTargetType(record.target_type),
        target_id=_target_id(record),
        version_no=record.version_no,
        status=_effective_status(record),
        permissions=_permissions_out(record),
        basis_text=record.basis_text,
        basis_reference=record.basis_reference,
        expires_at=record.expires_at,
        recorded_by=author_out(recorded_by) if recorded_by is not None else None,
        created_at=record.created_at,
        revoked_at=record.revoked_at,
        revoked_by=author_out(revoked_by) if revoked_by is not None else None,
        revocation_reason=record.revocation_reason,
    )


def _latest_authorization(
    session: Session, target_type: str, target_id: uuid.UUID
) -> ArchiveAuthorization | None:
    column = _target_column(target_type)
    return session.scalar(
        select(ArchiveAuthorization)
        .where(column == target_id)
        .order_by(ArchiveAuthorization.version_no.desc())
        .limit(1)
    )


def refresh_expired_authorizations(session: Session) -> None:
    """读到期的已登记授权时，幂等转 expired 并记事件/审计；非后台任务。"""

    now = utc_now()
    rows = session.scalars(
        select(ArchiveAuthorization).where(
            ArchiveAuthorization.status.in_(
                [
                    ArchiveAuthorizationStatus.GRANTED.value,
                    ArchiveAuthorizationStatus.PARTIALLY_GRANTED.value,
                ]
            ),
            ArchiveAuthorization.expires_at.is_not(None),
        )
    ).all()
    changed = False
    for record in rows:
        if _effective_status(record, now) != ArchiveAuthorizationStatus.EXPIRED:
            continue
        record.status = ArchiveAuthorizationStatus.EXPIRED.value
        session.add(
            ArchiveAuthorizationEvent(
                authorization_id=record.id,
                action=ArchiveAuthorizationEventAction.EXPIRED.value,
                actor_user_id=None,
                reason="授权有效期已到（系统按读取时刻判定）",
            )
        )
        latest = _latest_authorization(session, record.target_type, _target_id(record))
        if latest is not None and latest.id == record.id:
            target = _get_target(session, record.target_type, _target_id(record))
            target.authorization_status = "expired"
        log_audit(
            session,
            actor_user_id=None,
            action="archive.authorization_expired",
            resource_type="archive_authorization",
            resource_id=record.id,
            details={"scope": record.target_type, "decision": "expired"},
        )
        changed = True
    if changed:
        from app.services.access import materialize_publications

        session.flush()
        materialize_publications(session, now)
        session.commit()


def list_authorizations(
    session: Session,
    *,
    target_type: str | None,
    target_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> ArchiveAuthorizationListOut:
    refresh_expired_authorizations(session)
    conditions = []
    if target_type is not None:
        conditions.append(ArchiveAuthorization.target_type == target_type)
    if target_id is not None:
        if target_type == ArchiveTargetType.PAGE.value:
            conditions.append(ArchiveAuthorization.archive_page_id == target_id)
        elif target_type == ArchiveTargetType.ENTRY.value:
            conditions.append(ArchiveAuthorization.archive_entry_id == target_id)
        else:
            conditions.append(
                (ArchiveAuthorization.archive_page_id == target_id)
                | (ArchiveAuthorization.archive_entry_id == target_id)
            )
    total = int(
        session.scalar(
            select(func.count()).select_from(ArchiveAuthorization).where(*conditions)
        )
        or 0
    )
    rows = session.scalars(
        select(ArchiveAuthorization)
        .where(*conditions)
        .order_by(
            ArchiveAuthorization.created_at.desc(),
            ArchiveAuthorization.version_no.desc(),
            ArchiveAuthorization.id,
        )
        .limit(limit)
        .offset(offset)
    ).all()
    return ArchiveAuthorizationListOut(
        items=[_authorization_out(session, row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def _new_authorization(
    session: Session,
    *,
    target_type: str,
    target_id: uuid.UUID,
    version_no: int,
    status_value: str,
    permissions: ArchivePermissions,
    basis_text: str,
    basis_reference: str | None,
    expires_at: datetime | None,
    actor: User,
) -> ArchiveAuthorization:
    values = {
        column: bool(getattr(permissions, key))
        for key, column in PERMISSION_COLUMNS.items()
    }
    return ArchiveAuthorization(
        target_type=target_type,
        archive_page_id=target_id if target_type == "page" else None,
        archive_entry_id=target_id if target_type == "entry" else None,
        version_no=version_no,
        status=status_value,
        basis_text=basis_text,
        basis_reference=basis_reference,
        expires_at=expires_at,
        recorded_by_user_id=actor.id,
        **values,
    )


def _coarse_target_status(status_value: ArchiveAuthorizationStatus) -> str:
    if status_value in (
        ArchiveAuthorizationStatus.GRANTED,
        ArchiveAuthorizationStatus.PARTIALLY_GRANTED,
    ):
        return "granted"
    if status_value == ArchiveAuthorizationStatus.PENDING:
        return "pending"
    if status_value == ArchiveAuthorizationStatus.EXPIRED:
        return "expired"
    if status_value == ArchiveAuthorizationStatus.REVOKED:
        return "revoked"
    # rejected 在旧粗粒度状态里没有对应值：missing 表示当前没有有效授权。
    return "missing"


def create_authorization(
    session: Session,
    request: ArchiveAuthorizationCreateRequest,
    *,
    actor: User,
) -> ArchiveAuthorizationOut:
    refresh_expired_authorizations(session)
    target_type = request.target_type.value
    target = _get_target(session, target_type, request.target_id)
    expires_at: datetime | None = None
    if request.expires_at is not None:
        if request.expires_at.utcoffset() is None:
            raise HTTPException(status_code=422, detail="到期时间必须包含时区。")
        expires_at = request.expires_at.astimezone(UTC)
        if expires_at <= utc_now():
            raise HTTPException(status_code=422, detail="到期时间必须晚于当前时间。")
    if request.outcome == "granted":
        status_value = (
            ArchiveAuthorizationStatus.GRANTED
            if request.permissions.all_enabled()
            else ArchiveAuthorizationStatus.PARTIALLY_GRANTED
        )
    else:
        status_value = ArchiveAuthorizationStatus(request.outcome)
    latest = _latest_authorization(session, target_type, request.target_id)
    version_no = (latest.version_no + 1) if latest is not None else 1
    record = _new_authorization(
        session,
        target_type=target_type,
        target_id=request.target_id,
        version_no=version_no,
        status_value=status_value.value,
        permissions=request.permissions,
        basis_text=request.basis_text,
        basis_reference=request.basis_reference,
        expires_at=expires_at,
        actor=actor,
    )
    session.add(record)
    session.flush()
    session.add(
        ArchiveAuthorizationEvent(
            authorization_id=record.id,
            action=ArchiveAuthorizationEventAction.REGISTERED.value,
            actor_user_id=actor.id,
            reason=request.basis_text,
        )
    )
    target.authorization_status = _coarse_target_status(status_value)
    session.flush()
    from app.services.access import materialize_publications

    materialize_publications(session, utc_now())
    log_audit(
        session,
        actor_user_id=actor.id,
        action="archive.authorization_recorded",
        resource_type="archive_authorization",
        resource_id=record.id,
        details={"scope": target_type, "decision": status_value.value},
    )
    session.commit()
    return _authorization_out(session, record)


def revoke_authorization(
    session: Session,
    authorization_id: uuid.UUID,
    request: ArchiveAuthorizationRevokeRequest,
    *,
    actor: User,
) -> ArchiveAuthorizationOut:
    refresh_expired_authorizations(session)
    original = session.get(ArchiveAuthorization, authorization_id)
    if original is None:
        raise HTTPException(status_code=404, detail="找不到要撤回的授权记录。")
    effective = _effective_status(original)
    if effective not in (
        ArchiveAuthorizationStatus.GRANTED,
        ArchiveAuthorizationStatus.PARTIALLY_GRANTED,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="只能撤回当前有效的授权记录（已撤回/已到期/已拒绝/待确认不可再次撤回）。",
        )
    latest = _latest_authorization(session, original.target_type, _target_id(original))
    if latest is None or latest.id != original.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="只有当前有效的授权版本可以撤回；旧版本仅作为历史记录。",
        )
    version_no = original.version_no + 1
    revoked = _new_authorization(
        session,
        target_type=original.target_type,
        target_id=_target_id(original),
        version_no=version_no,
        status_value=ArchiveAuthorizationStatus.REVOKED.value,
        permissions=_permissions_out(original),
        basis_text=original.basis_text,
        basis_reference=original.basis_reference,
        expires_at=original.expires_at,
        actor=actor,
    )
    revoked.revoked_at = utc_now()
    revoked.revoked_by_user_id = actor.id
    revoked.revocation_reason = request.reason
    session.add(revoked)
    session.flush()
    session.add(
        ArchiveAuthorizationEvent(
            authorization_id=revoked.id,
            action=ArchiveAuthorizationEventAction.REVOKED.value,
            actor_user_id=actor.id,
            reason=request.reason,
        )
    )
    target = _get_target(session, original.target_type, _target_id(original))
    target.authorization_status = "revoked"
    session.flush()
    from app.services.access import materialize_publications

    materialize_publications(session, utc_now())
    log_audit(
        session,
        actor_user_id=actor.id,
        action="archive.authorization_revoked",
        resource_type="archive_authorization",
        resource_id=revoked.id,
        details={"scope": original.target_type, "decision": "revoked"},
    )
    session.commit()
    return _authorization_out(session, revoked)
