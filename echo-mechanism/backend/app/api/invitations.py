"""成员邀请接口。接收者只凭高熵邀请码主动确认，不按邮箱/用户名搜索用户。"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_current_auth, get_db, require_csrf
from app.core.rate_limit import WRITE_LIMIT, enforce_rate_limit
from app.schemas.invitation import (
    InvitationAcceptOut,
    InvitationCodeRequest,
    InvitationCreatedOut,
    InvitationCreateRequest,
    InvitationDeclineOut,
    InvitationListOut,
    InvitationOut,
)
from app.services.invitations import (
    accept_invitation,
    create_invitation,
    decline_invitation,
    list_my_invitations,
    revoke_invitation,
)

router = APIRouter(prefix="/invitations", tags=["成员邀请"])


@router.post(
    "",
    response_model=InvitationCreatedOut,
    status_code=status.HTTP_201_CREATED,
    summary="为指定成员可见的原声或回声创建一次性邀请",
)
def create_invitation_route(
    data: InvitationCreateRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> InvitationCreatedOut:
    enforce_rate_limit(request, "invitation:create", str(auth.user.id), *WRITE_LIMIT)
    return create_invitation(
        session,
        auth.user,
        resource_type=data.resource_type,
        resource_id=data.resource_id,
    )


@router.get(
    "/mine",
    response_model=InvitationListOut,
    summary="管理我创建的邀请（不含明文邀请码或接受者身份）",
)
def my_invitations(
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(get_current_auth),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> InvitationListOut:
    items, total = list_my_invitations(session, auth.user, limit=limit, offset=offset)
    return InvitationListOut(items=items, total=total, limit=limit, offset=offset)


@router.post(
    "/accept",
    response_model=InvitationAcceptOut,
    summary="已登录用户主动确认接受一次性成员邀请",
)
def accept_invitation_route(
    data: InvitationCodeRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> InvitationAcceptOut:
    enforce_rate_limit(request, "invitation:accept", str(auth.user.id), *WRITE_LIMIT)
    return accept_invitation(session, auth.user, data.code)


@router.post(
    "/decline",
    response_model=InvitationDeclineOut,
    summary="已登录用户拒绝一次性成员邀请",
)
def decline_invitation_route(
    data: InvitationCodeRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> InvitationDeclineOut:
    enforce_rate_limit(request, "invitation:decline", str(auth.user.id), *WRITE_LIMIT)
    return decline_invitation(session, auth.user, data.code)


@router.post(
    "/{invitation_id}/revoke",
    response_model=InvitationOut,
    summary="邀请创建者撤销尚未接受的邀请",
)
def revoke_invitation_route(
    invitation_id: uuid.UUID,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> InvitationOut:
    enforce_rate_limit(request, "invitation:revoke", str(auth.user.id), *WRITE_LIMIT)
    return revoke_invitation(session, auth.user, invitation_id)
