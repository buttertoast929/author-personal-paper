"""成员邀请：高熵一次性凭证、状态派生、事务接受与撤销。

明文凭证只在创建响应中出现一次；数据库仅保存其 SHA-256 摘要。
接受者必须登录后主动确认，邀请从不修改用户的角色，也不查询邮箱/用户名。
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta
from urllib.parse import quote

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.enums import InvitationStatus, LifecycleStatus, Visibility
from app.db.models import (
    ContentPermission,
    Echo,
    MemberInvitation,
    Origin,
    User,
    utc_now,
)
from app.schemas.invitation import (
    InvitationAcceptOut,
    InvitationCreatedOut,
    InvitationDeclineOut,
    InvitationOut,
)
from app.services.access import can_view_origin, ensure_utc
from app.services.audit import log_audit

INVITATION_TTL_HOURS = 72
INVITATION_MAX_USES = 1
INVITATION_CODE_BYTES = 32
INVALID_INVITE_DETAIL = "这份邀请已失效，无法继续使用。请向邀请者确认。"
INVALID_CODE_DETAIL = "邀请码无效，请检查后重试。"


def invitation_status(
    invitation: MemberInvitation, now: datetime | None = None
) -> InvitationStatus:
    now = now or utc_now()
    if invitation.revoked_at is not None:
        return InvitationStatus.REVOKED
    if invitation.accepted_count >= invitation.max_uses:
        return InvitationStatus.ACCEPTED
    if ensure_utc(invitation.expires_at) <= now:
        return InvitationStatus.EXPIRED
    return InvitationStatus.PENDING


def _hash_code(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def _generate_code() -> str:
    # 标准的 CSPRNG URL-safe 令牌（约 256 位熵），与密码算法无关。
    return secrets.token_urlsafe(INVITATION_CODE_BYTES)


def _find_by_code(session: Session, code: str) -> MemberInvitation | None:
    return session.scalar(
        select(MemberInvitation).where(MemberInvitation.token_hash == _hash_code(code))
    )


def _invitation_out(session: Session, invitation: MemberInvitation) -> InvitationOut:
    origin_id: uuid.UUID
    echo_id: uuid.UUID | None
    resource_title = "内容暂不可用"
    if invitation.origin_id is not None:
        origin = session.get(Origin, invitation.origin_id)
        if origin is None:
            raise HTTPException(status_code=404, detail="没有找到邀请对应的内容。")
        origin_id = origin.id
        echo_id = None
        resource_title = origin.title
        resource_type = "origin"
    elif invitation.echo_id is not None:
        echo = session.get(Echo, invitation.echo_id)
        if echo is None:
            raise HTTPException(status_code=404, detail="没有找到邀请对应的内容。")
        origin = session.get(Origin, echo.origin_id)
        if origin is None:
            raise HTTPException(status_code=404, detail="没有找到邀请对应的内容。")
        origin_id = origin.id
        echo_id = echo.id
        resource_title = origin.title
        resource_type = "echo"
    else:
        raise HTTPException(status_code=404, detail="没有找到邀请对应的内容。")
    return InvitationOut(
        id=invitation.id,
        resource_type=resource_type,
        resource_id=echo_id or origin_id,
        origin_id=origin_id,
        echo_id=echo_id,
        resource_title=resource_title,
        status=invitation_status(invitation),
        permission="view",
        max_uses=invitation.max_uses,
        accepted_count=invitation.accepted_count,
        created_at=invitation.created_at,
        expires_at=invitation.expires_at,
        accepted_at=invitation.accepted_at,
        revoked_at=invitation.revoked_at,
    )


def _invitation_target_for_creation(
    session: Session, actor: User, *, resource_type: str, resource_id: uuid.UUID
) -> tuple[uuid.UUID | None, uuid.UUID | None]:
    if resource_type == "origin":
        origin = session.get(Origin, resource_id)
        if origin is None:
            raise HTTPException(status_code=404, detail="没有找到这份内容。")
        if origin.author_id != actor.id:
            raise HTTPException(status_code=403, detail="只有内容作者可以邀请成员。")
        if origin.lifecycle_status != LifecycleStatus.ACTIVE.value:
            raise HTTPException(status_code=409, detail="只有有效的原声可以创建邀请。")
        if origin.visibility != Visibility.SELECTED.value:
            raise HTTPException(
                status_code=409, detail="只有“指定成员可见”的原声可以创建邀请。"
            )
        return origin.id, None
    echo = session.get(Echo, resource_id)
    if echo is None:
        raise HTTPException(status_code=404, detail="没有找到这份内容。")
    if echo.author_id != actor.id:
        raise HTTPException(status_code=403, detail="只有内容作者可以邀请成员。")
    if echo.lifecycle_status != LifecycleStatus.ACTIVE.value:
        raise HTTPException(status_code=409, detail="只有有效的回声可以创建邀请。")
    if echo.visibility != Visibility.SELECTED.value:
        raise HTTPException(
            status_code=409, detail="只有“指定成员可见”的回声可以创建邀请。"
        )
    origin = session.get(Origin, echo.origin_id)
    if origin is None or origin.lifecycle_status != LifecycleStatus.ACTIVE.value:
        raise HTTPException(
            status_code=409, detail="所属原声当前不可用，不能创建邀请。"
        )
    return None, echo.id


def create_invitation(
    session: Session,
    actor: User,
    *,
    resource_type: str,
    resource_id: uuid.UUID,
) -> InvitationCreatedOut:
    origin_id, echo_id = _invitation_target_for_creation(
        session, actor, resource_type=resource_type, resource_id=resource_id
    )
    now = utc_now()
    raw_code = _generate_code()
    invitation = MemberInvitation(
        inviter_user_id=actor.id,
        origin_id=origin_id,
        echo_id=echo_id,
        token_hash=_hash_code(raw_code),
        permission="view",
        max_uses=INVITATION_MAX_USES,
        accepted_count=0,
        expires_at=now + timedelta(hours=INVITATION_TTL_HOURS),
    )
    session.add(invitation)
    session.flush()
    log_audit(
        session,
        actor_user_id=actor.id,
        action="invitation.created",
        resource_type="membership_invitation",
        resource_id=invitation.id,
        details={"scope": "view"},
    )
    session.commit()
    session.refresh(invitation)
    public = _invitation_out(session, invitation)
    return InvitationCreatedOut(
        **public.model_dump(),
        invite_code=raw_code,
        invite_path=f"/invitations/accept#code={quote(raw_code, safe='')}",
    )


def list_my_invitations(
    session: Session, actor: User, *, limit: int, offset: int
) -> tuple[list[InvitationOut], int]:
    base = select(MemberInvitation).where(MemberInvitation.inviter_user_id == actor.id)
    total = session.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = session.scalars(
        base.order_by(MemberInvitation.created_at.desc(), MemberInvitation.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    now = utc_now()
    items = []
    for invitation in rows:
        public = _invitation_out(session, invitation)
        # 使用同一个 now 生成整页状态，避免跨过到期边界时同一响应状态不一致。
        public.status = invitation_status(invitation, now)
        items.append(public)
    return items, int(total)


def _get_own_invitation_or_404(
    session: Session, actor: User, invitation_id: uuid.UUID
) -> MemberInvitation:
    invitation = session.get(MemberInvitation, invitation_id)
    if invitation is None or invitation.inviter_user_id != actor.id:
        raise HTTPException(status_code=404, detail="没有找到这份邀请。")
    return invitation


def revoke_invitation(
    session: Session, actor: User, invitation_id: uuid.UUID
) -> InvitationOut:
    invitation = _get_own_invitation_or_404(session, actor, invitation_id)
    now = utc_now()
    if invitation.accepted_count >= invitation.max_uses:
        raise HTTPException(status_code=409, detail="已接受的邀请不能撤销。")
    if invitation.revoked_at is None:
        invitation.revoked_at = now
        invitation.revoked_by_user_id = actor.id
        log_audit(
            session,
            actor_user_id=actor.id,
            action="invitation.revoked",
            resource_type="membership_invitation",
            resource_id=invitation.id,
        )
        session.commit()
        session.refresh(invitation)
    return _invitation_out(session, invitation)


def _check_target_accepting(session: Session, invitation: MemberInvitation) -> None:
    if invitation.origin_id is not None:
        origin = session.get(Origin, invitation.origin_id)
        if (
            origin is None
            or origin.lifecycle_status != LifecycleStatus.ACTIVE.value
            or origin.visibility != Visibility.SELECTED.value
        ):
            raise HTTPException(status_code=410, detail=INVALID_INVITE_DETAIL)
        return
    echo = session.get(Echo, invitation.echo_id) if invitation.echo_id else None
    if (
        echo is None
        or echo.lifecycle_status != LifecycleStatus.ACTIVE.value
        or echo.visibility != Visibility.SELECTED.value
    ):
        raise HTTPException(status_code=410, detail=INVALID_INVITE_DETAIL)
    origin = session.get(Origin, echo.origin_id)
    if origin is None or origin.lifecycle_status != LifecycleStatus.ACTIVE.value:
        raise HTTPException(status_code=410, detail=INVALID_INVITE_DETAIL)


def _target_permission_kwargs(
    session: Session, invitation: MemberInvitation
) -> tuple[dict[str, uuid.UUID | None], uuid.UUID]:
    if invitation.origin_id is not None:
        return {
            "origin_id": invitation.origin_id,
            "echo_id": None,
        }, invitation.origin_id
    echo = session.get(Echo, invitation.echo_id) if invitation.echo_id else None
    if echo is None:
        raise HTTPException(status_code=410, detail=INVALID_INVITE_DETAIL)
    return {"origin_id": None, "echo_id": echo.id}, echo.origin_id


def accept_invitation(session: Session, actor: User, code: str) -> InvitationAcceptOut:
    invitation = _find_by_code(session, code)
    if invitation is None:
        raise HTTPException(status_code=404, detail=INVALID_CODE_DETAIL)
    now = utc_now()
    if invitation_status(invitation, now) is not InvitationStatus.PENDING:
        raise HTTPException(status_code=410, detail=INVALID_INVITE_DETAIL)
    if invitation.inviter_user_id == actor.id:
        raise HTTPException(status_code=409, detail="不能接受自己创建的邀请。")
    _check_target_accepting(session, invitation)
    permission_kwargs, origin_id = _target_permission_kwargs(session, invitation)
    if invitation.echo_id is not None:
        origin = session.get(Origin, origin_id)
        if origin is None or not can_view_origin(session, origin, actor, now):
            raise HTTPException(
                status_code=409,
                detail="你尚未获得所属原声的访问权限，不能接受此回声邀请。",
            )
    existing = session.scalar(
        select(ContentPermission.id).where(
            ContentPermission.user_id == actor.id,
            ContentPermission.origin_id == invitation.origin_id
            if invitation.origin_id is not None
            else ContentPermission.echo_id == invitation.echo_id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=409, detail="你已经是这份内容的成员，无需重复加入。"
        )

    # 条件更新是“一次性”的原子保护：只有一个接受请求能把 accepted_count 从 0 改成 1。
    claimed = session.execute(
        update(MemberInvitation)
        .where(
            MemberInvitation.id == invitation.id,
            MemberInvitation.accepted_count < MemberInvitation.max_uses,
            MemberInvitation.revoked_at.is_(None),
            MemberInvitation.expires_at > now,
        )
        .values(
            accepted_count=MemberInvitation.accepted_count + 1,
            accepted_at=now,
            accepted_by_user_id=actor.id,
        )
        .execution_options(synchronize_session=False)
    )
    if claimed.rowcount != 1:
        session.rollback()
        raise HTTPException(status_code=410, detail=INVALID_INVITE_DETAIL)
    session.add(
        ContentPermission(
            **permission_kwargs,
            user_id=actor.id,
            granted_by_user_id=invitation.inviter_user_id,
            permission="view",
        )
    )
    log_audit(
        session,
        actor_user_id=actor.id,
        action="invitation.accepted",
        resource_type="membership_invitation",
        resource_id=invitation.id,
        details={"scope": "view"},
    )
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409, detail="你已经是这份内容的成员。"
        ) from None
    return InvitationAcceptOut(
        resource_type="echo" if invitation.echo_id is not None else "origin",
        resource_id=invitation.echo_id or invitation.origin_id or origin_id,
        origin_id=origin_id,
        echo_id=invitation.echo_id,
        message="已加入，可在对应内容页查看。",
    )


def decline_invitation(
    session: Session, actor: User, code: str
) -> InvitationDeclineOut:
    invitation = _find_by_code(session, code)
    if invitation is None:
        raise HTTPException(status_code=404, detail=INVALID_CODE_DETAIL)
    now = utc_now()
    if invitation_status(invitation, now) is not InvitationStatus.PENDING:
        raise HTTPException(status_code=410, detail=INVALID_INVITE_DETAIL)
    result = session.execute(
        update(MemberInvitation)
        .where(
            MemberInvitation.id == invitation.id,
            MemberInvitation.accepted_count < MemberInvitation.max_uses,
            MemberInvitation.revoked_at.is_(None),
            MemberInvitation.expires_at > now,
        )
        .values(revoked_at=now, revoked_by_user_id=actor.id)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        session.rollback()
        raise HTTPException(status_code=410, detail=INVALID_INVITE_DETAIL)
    log_audit(
        session,
        actor_user_id=actor.id,
        action="invitation.declined",
        resource_type="membership_invitation",
        resource_id=invitation.id,
    )
    session.commit()
    return InvitationDeclineOut(message="已拒绝邀请，这个邀请码不会再生效。")
