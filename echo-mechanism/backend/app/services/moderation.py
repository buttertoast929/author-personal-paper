"""管理员审核原声/回声的事务与审计。"""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.enums import (
    LifecycleStatus,
    ModerationDecision,
    ModerationStatus,
    UserRole,
)
from app.db.models import Echo, ModerationRecord, Origin, User, utc_now
from app.schemas.admin import AdminOverviewOut
from app.schemas.auth import UserOut
from app.schemas.echo import EchoOut
from app.services.access import (
    clear_echo_publication_times,
    materialize_publications,
)
from app.services.audit import log_audit
from app.services.presenters import echo_out, origin_detail


def ensure_admin(actor: User) -> None:
    if actor.role != UserRole.ADMIN.value:
        raise HTTPException(status_code=403, detail="需要管理员权限。")


def _decision_status(decision: str) -> str:
    mapping = {
        ModerationDecision.APPROVED.value: ModerationStatus.APPROVED.value,
        ModerationDecision.REJECTED.value: ModerationStatus.REJECTED.value,
        ModerationDecision.CHANGES_REQUESTED.value: ModerationStatus.CHANGES_REQUESTED.value,
    }
    return mapping[decision]


def decide_origin(
    session: Session, reviewer: User, origin: Origin, decision: str, reason: str | None
) -> Origin:
    ensure_admin(reviewer)
    if origin.lifecycle_status != LifecycleStatus.ACTIVE.value:
        raise HTTPException(status_code=409, detail="只能审核处于有效状态的原声。")
    now = utc_now()
    old = origin.moderation_status
    origin.moderation_status = _decision_status(decision)
    origin.updated_at = now
    if origin.moderation_status != ModerationStatus.APPROVED.value:
        origin.published_at = None
        clear_echo_publication_times(session, origin.id)
    session.add(
        ModerationRecord(
            origin_id=origin.id,
            reviewer_user_id=reviewer.id,
            decision=decision,
            reason=reason,
        )
    )
    session.flush()
    materialize_publications(session, now)
    log_audit(
        session,
        actor_user_id=reviewer.id,
        action="moderation.origin_decided",
        resource_type="origin",
        resource_id=origin.id,
        details={"from": old, "to": origin.moderation_status, "decision": decision},
    )
    session.commit()
    session.refresh(origin)
    return origin


def decide_echo(
    session: Session, reviewer: User, echo: Echo, decision: str, reason: str | None
) -> Echo:
    ensure_admin(reviewer)
    if echo.lifecycle_status != LifecycleStatus.ACTIVE.value:
        raise HTTPException(status_code=409, detail="只能审核处于有效状态的回声。")
    now = utc_now()
    old = echo.moderation_status
    echo.moderation_status = _decision_status(decision)
    echo.updated_at = now
    if echo.moderation_status != ModerationStatus.APPROVED.value:
        echo.published_at = None
    session.add(
        ModerationRecord(
            echo_id=echo.id,
            reviewer_user_id=reviewer.id,
            decision=decision,
            reason=reason,
        )
    )
    session.flush()
    materialize_publications(session, now)
    log_audit(
        session,
        actor_user_id=reviewer.id,
        action="moderation.echo_decided",
        resource_type="echo",
        resource_id=echo.id,
        details={"from": old, "to": echo.moderation_status, "decision": decision},
    )
    session.commit()
    session.refresh(echo)
    return echo


def _pending_origin(origin: Origin) -> bool:
    return origin.moderation_status == ModerationStatus.PENDING.value


def _pending_echo(echo: Echo) -> bool:
    return echo.moderation_status == ModerationStatus.PENDING.value


def admin_overview(session: Session, actor: User) -> AdminOverviewOut:
    ensure_admin(actor)
    users = session.scalars(select(User).order_by(User.created_at, User.id)).all()
    origins = session.scalars(
        select(Origin).where(Origin.lifecycle_status != LifecycleStatus.DELETED.value)
    ).all()
    echoes = session.scalars(
        select(Echo).where(Echo.lifecycle_status != LifecycleStatus.DELETED.value)
    ).all()
    pending_origins = [
        origin_detail(session, origin, actor)
        for origin in origins
        if _pending_origin(origin)
    ]
    pending_echoes: list[EchoOut] = []
    for echo in echoes:
        if not _pending_echo(echo):
            continue
        origin = session.get(Origin, echo.origin_id)
        if origin is not None:
            pending_echoes.append(echo_out(session, echo, origin, actor))
    return AdminOverviewOut(
        users=[UserOut.model_validate(user) for user in users],
        pending_origins=pending_origins,
        pending_echoes=pending_echoes,
        total_users=session.scalar(select(func.count()).select_from(User)) or 0,
        total_origins=session.scalar(select(func.count()).select_from(Origin)) or 0,
        total_echoes=session.scalar(select(func.count()).select_from(Echo)) or 0,
    )
