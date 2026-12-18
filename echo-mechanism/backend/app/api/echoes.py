"""单条回声、回复、我的回声与编辑归档接口。"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    AuthContext,
    get_current_auth,
    get_db,
    get_optional_auth,
    require_csrf,
)
from app.core.rate_limit import WRITE_LIMIT, enforce_rate_limit
from app.db.models import Origin, User
from app.schemas.echo import (
    EchoListOut,
    EchoOut,
    EchoReplyRequest,
    EchoUpdateRequest,
)
from app.services.access import can_view_echo, materialize_publications
from app.services.echoes import (
    archive_echo,
    create_reply,
    get_echo_or_404,
    list_my_echoes,
    submit_echo,
    update_echo,
)
from app.services.presenters import echo_out

router = APIRouter(prefix="/echoes", tags=["回声"])


def _viewer(auth: AuthContext | None) -> User | None:
    return auth.user if auth is not None else None


def _viewable_echo(
    session: Session, echo_id: uuid.UUID, viewer: User | None
) -> tuple[object, Origin]:
    echo = get_echo_or_404(session, echo_id)
    origin = session.get(Origin, echo.origin_id)
    if origin is None or not can_view_echo(session, echo, origin, viewer):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="没有找到这条回声。"
        )
    return echo, origin


@router.get(
    "/mine", response_model=EchoListOut, summary="我的回声（含未公开与定时回声）"
)
def my_echoes(
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(get_current_auth),
    limit: int = Query(default=50, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> EchoListOut:
    if materialize_publications(session):
        session.commit()
    items, total = list_my_echoes(session, auth.user, limit=limit, offset=offset)
    return EchoListOut(items=items, total=total, limit=limit, offset=offset)


@router.get("/{echo_id}", response_model=EchoOut, summary="回声详情（后端统一权限）")
def read_echo(
    echo_id: uuid.UUID,
    session: Session = Depends(get_db),
    auth: AuthContext | None = Depends(get_optional_auth),
) -> EchoOut:
    if materialize_publications(session):
        session.commit()
    echo, origin = _viewable_echo(session, echo_id, _viewer(auth))
    return echo_out(session, echo, origin, _viewer(auth))


@router.post(
    "/{echo_id}/replies",
    response_model=EchoOut,
    status_code=status.HTTP_201_CREATED,
    summary="回复某条回声（可延迟公开）",
)
def reply_to_echo(
    echo_id: uuid.UUID,
    data: EchoReplyRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> EchoOut:
    enforce_rate_limit(request, "echo:reply", str(auth.user.id), *WRITE_LIMIT)
    parent = get_echo_or_404(session, echo_id)
    created = create_reply(session, auth.user, parent, data)
    origin = session.get(Origin, created.origin_id)
    assert origin is not None
    return echo_out(session, created, origin, auth.user)


@router.patch(
    "/{echo_id}", response_model=EchoOut, summary="编辑自己的回声（编辑后重新待审核）"
)
def patch_echo(
    echo_id: uuid.UUID,
    data: EchoUpdateRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> EchoOut:
    enforce_rate_limit(request, "echo:update", str(auth.user.id), *WRITE_LIMIT)
    echo, origin = _viewable_echo(session, echo_id, auth.user)
    updated = update_echo(session, auth.user, echo, data)
    return echo_out(session, updated, origin, auth.user)


@router.post(
    "/{echo_id}/submit", response_model=EchoOut, summary="重新提交自己的回声审核"
)
def resubmit_echo(
    echo_id: uuid.UUID,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> EchoOut:
    enforce_rate_limit(request, "echo:submit", str(auth.user.id), *WRITE_LIMIT)
    echo, origin = _viewable_echo(session, echo_id, auth.user)
    submitted = submit_echo(session, auth.user, echo)
    return echo_out(session, submitted, origin, auth.user)


@router.post("/{echo_id}/archive", response_model=EchoOut, summary="归档自己的回声")
def retire_echo(
    echo_id: uuid.UUID,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> EchoOut:
    enforce_rate_limit(request, "echo:archive", str(auth.user.id), *WRITE_LIMIT)
    echo, origin = _viewable_echo(session, echo_id, auth.user)
    archived = archive_echo(session, auth.user, echo)
    return echo_out(session, archived, origin, auth.user)
