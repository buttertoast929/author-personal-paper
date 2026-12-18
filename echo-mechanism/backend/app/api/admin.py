"""基础管理后台：管理员概览与内容审核。"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_current_auth, get_db, require_csrf
from app.core.rate_limit import WRITE_LIMIT, enforce_rate_limit
from app.db.models import Origin
from app.schemas.admin import AdminOverviewOut
from app.schemas.echo import EchoOut
from app.schemas.origin import ModerationDecisionRequest, OriginDetailOut
from app.services.echoes import get_echo_or_404
from app.services.moderation import (
    admin_overview,
    decide_echo,
    decide_origin,
    ensure_admin,
)
from app.services.origins import get_origin_or_404
from app.services.presenters import echo_out, origin_detail

router = APIRouter(prefix="/admin", tags=["管理后台"])


@router.get(
    "/overview", response_model=AdminOverviewOut, summary="管理员概览与待审核队列"
)
def overview(
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(get_current_auth),
) -> AdminOverviewOut:
    return admin_overview(session, auth.user)


@router.post(
    "/origins/{origin_id}/moderation",
    response_model=OriginDetailOut,
    summary="管理员审核原声",
)
def moderate_origin(
    origin_id: uuid.UUID,
    data: ModerationDecisionRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> OriginDetailOut:
    ensure_admin(auth.user)
    enforce_rate_limit(request, "admin:moderate", str(auth.user.id), *WRITE_LIMIT)
    origin = get_origin_or_404(session, origin_id)
    decided = decide_origin(session, auth.user, origin, data.decision, data.reason)
    return origin_detail(session, decided, auth.user)


@router.post(
    "/echoes/{echo_id}/moderation",
    response_model=EchoOut,
    summary="管理员审核回声",
)
def moderate_echo(
    echo_id: uuid.UUID,
    data: ModerationDecisionRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> EchoOut:
    ensure_admin(auth.user)
    enforce_rate_limit(request, "admin:moderate", str(auth.user.id), *WRITE_LIMIT)
    echo = get_echo_or_404(session, echo_id)
    origin = session.get(Origin, echo.origin_id)
    decided = decide_echo(session, auth.user, echo, data.decision, data.reason)
    assert origin is not None
    return echo_out(session, decided, origin, auth.user)
