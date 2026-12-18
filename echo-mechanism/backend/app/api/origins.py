"""原声、审核提交、授权和回声树接口。"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    AuthContext,
    get_current_auth,
    get_db,
    get_optional_auth,
    require_csrf,
)
from app.core.rate_limit import WRITE_LIMIT, enforce_rate_limit
from app.db.enums import LifecycleStatus, UserRole
from app.db.models import Authorization, Origin, User
from app.schemas.echo import EchoCreateRequest, EchoOut, EchoTreeOut
from app.schemas.origin import (
    AuthorizationGrantRequest,
    AuthorizationListOut,
    AuthorizationOut,
    AuthorizationRevokeRequest,
    MyOriginListOut,
    OriginCreateRequest,
    OriginDetailOut,
    OriginListOut,
    OriginUpdateRequest,
)
from app.services.access import (
    can_view_origin,
    materialize_publications,
    publicly_visible_origin,
)
from app.services.echoes import create_echo, echo_tree
from app.services.origins import (
    archive_origin,
    authorization_out,
    create_origin,
    get_origin_or_404,
    grant_public_authorization,
    revoke_public_authorization,
    update_origin,
)
from app.services.origins import submit_origin as submit_origin_review
from app.services.presenters import echo_out, origin_detail, origin_summary

router = APIRouter(prefix="/origins", tags=["原声"])


def _viewer(auth: AuthContext | None) -> User | None:
    return auth.user if auth is not None else None


def _materialize(session: Session, now=None) -> None:
    if materialize_publications(session, now):
        session.commit()


def _viewable_origin(
    session: Session, origin_id: uuid.UUID, viewer: User | None
) -> Origin:
    origin = get_origin_or_404(session, origin_id)
    if not can_view_origin(session, origin, viewer):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="没有找到这段原声。"
        )
    return origin


@router.get("", response_model=OriginListOut, summary="公开原声列表")
def list_public_origins(
    session: Session = Depends(get_db),
    auth: AuthContext | None = Depends(get_optional_auth),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> OriginListOut:
    _materialize(session)
    viewer = _viewer(auth)
    candidates = session.scalars(
        select(Origin).where(
            Origin.visibility == "public",
            Origin.moderation_status == "approved",
            Origin.authorization_status == "granted",
            Origin.lifecycle_status == LifecycleStatus.ACTIVE.value,
        )
    ).all()
    visible = [
        origin for origin in candidates if publicly_visible_origin(session, origin)
    ]
    visible.sort(
        key=lambda item: (
            item.published_at is not None,
            item.published_at or item.created_at,
            str(item.id),
        ),
        reverse=True,
    )
    page = visible[offset : offset + limit]
    return OriginListOut(
        items=[origin_summary(session, origin, viewer) for origin in page],
        total=len(visible),
        limit=limit,
        offset=offset,
    )


@router.get("/mine", response_model=MyOriginListOut, summary="我的原声（含未公开）")
def list_my_origins(
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(get_current_auth),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> MyOriginListOut:
    _materialize(session)
    origins = session.scalars(
        select(Origin)
        .where(
            Origin.author_id == auth.user.id,
            Origin.lifecycle_status != LifecycleStatus.DELETED.value,
        )
        .order_by(Origin.created_at.desc())
    ).all()
    page = origins[offset : offset + limit]
    return MyOriginListOut(
        items=[origin_detail(session, origin, auth.user) for origin in page],
        total=len(origins),
        limit=limit,
        offset=offset,
    )


@router.post(
    "",
    response_model=OriginDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="创建原声（默认私有、待审核、未授权）",
)
def create_origin_route(
    data: OriginCreateRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> OriginDetailOut:
    enforce_rate_limit(request, "origin:create", str(auth.user.id), *WRITE_LIMIT)
    origin = create_origin(session, auth.user, data)
    return origin_detail(session, origin, auth.user)


@router.get(
    "/{origin_id}", response_model=OriginDetailOut, summary="原声详情（后端统一权限）"
)
def get_origin(
    origin_id: uuid.UUID,
    session: Session = Depends(get_db),
    auth: AuthContext | None = Depends(get_optional_auth),
) -> OriginDetailOut:
    _materialize(session)
    origin = _viewable_origin(session, origin_id, _viewer(auth))
    return origin_detail(session, origin, _viewer(auth))


@router.patch("/{origin_id}", response_model=OriginDetailOut, summary="编辑自己的原声")
def edit_origin(
    origin_id: uuid.UUID,
    data: OriginUpdateRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> OriginDetailOut:
    enforce_rate_limit(request, "origin:update", str(auth.user.id), *WRITE_LIMIT)
    origin = _viewable_origin(session, origin_id, auth.user)
    updated = update_origin(session, auth.user, origin, data)
    return origin_detail(session, updated, auth.user)


@router.post(
    "/{origin_id}/submit",
    response_model=OriginDetailOut,
    summary="提交审核（重置被退回/拒绝的内容为待审核）",
)
def submit_origin(
    origin_id: uuid.UUID,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> OriginDetailOut:
    enforce_rate_limit(request, "origin:submit", str(auth.user.id), *WRITE_LIMIT)
    origin = _viewable_origin(session, origin_id, auth.user)
    submitted = submit_origin_review(session, auth.user, origin)
    return origin_detail(session, submitted, auth.user)


@router.post(
    "/{origin_id}/archive", response_model=OriginDetailOut, summary="归档自己的原声"
)
def archive_origin_route(
    origin_id: uuid.UUID,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> OriginDetailOut:
    enforce_rate_limit(request, "origin:archive", str(auth.user.id), *WRITE_LIMIT)
    origin = _viewable_origin(session, origin_id, auth.user)
    archived = archive_origin(session, auth.user, origin)
    return origin_detail(session, archived, auth.user)


@router.post(
    "/{origin_id}/authorizations",
    response_model=AuthorizationOut,
    summary="作者确认公开授权",
)
def grant_authorization(
    origin_id: uuid.UUID,
    data: AuthorizationGrantRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> AuthorizationOut:
    enforce_rate_limit(request, "origin:authorize", str(auth.user.id), *WRITE_LIMIT)
    origin = _viewable_origin(session, origin_id, auth.user)
    record = grant_public_authorization(session, auth.user, origin, data)
    return authorization_out(record, origin.title)


@router.post(
    "/{origin_id}/authorizations/revoke",
    response_model=OriginDetailOut,
    summary="作者撤回公开授权（立即停止公开展示）",
)
def revoke_authorization(
    origin_id: uuid.UUID,
    data: AuthorizationRevokeRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> OriginDetailOut:
    enforce_rate_limit(request, "origin:revoke", str(auth.user.id), *WRITE_LIMIT)
    origin = _viewable_origin(session, origin_id, auth.user)
    updated = revoke_public_authorization(session, auth.user, origin, data)
    return origin_detail(session, updated, auth.user)


@router.get(
    "/{origin_id}/authorizations",
    response_model=AuthorizationListOut,
    summary="查看原声授权历史（仅所有者/管理员）",
)
def list_authorizations(
    origin_id: uuid.UUID,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(get_current_auth),
) -> AuthorizationListOut:
    origin = _viewable_origin(session, origin_id, auth.user)
    if origin.author_id != auth.user.id and auth.user.role != UserRole.ADMIN.value:
        raise HTTPException(status_code=403, detail="只能查看自己原声的授权记录。")
    records = session.scalars(
        select(Authorization)
        .where(Authorization.origin_id == origin.id)
        .order_by(Authorization.created_at.desc())
    ).all()
    return AuthorizationListOut(
        items=[authorization_out(record, origin.title) for record in records],
        total=len(records),
    )


@router.get(
    "/{origin_id}/echoes",
    response_model=EchoTreeOut,
    summary="回声关系树（只含有权查看的节点）",
)
def get_echo_tree(
    origin_id: uuid.UUID,
    session: Session = Depends(get_db),
    auth: AuthContext | None = Depends(get_optional_auth),
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    max_depth: int = Query(default=8, ge=0, le=20),
) -> EchoTreeOut:
    _materialize(session)
    origin = _viewable_origin(session, origin_id, _viewer(auth))
    return echo_tree(
        session,
        origin,
        _viewer(auth),
        limit=limit,
        offset=offset,
        max_depth=max_depth,
    )


@router.post(
    "/{origin_id}/echoes",
    response_model=EchoOut,
    status_code=status.HTTP_201_CREATED,
    summary="给原声留下回声或回复某条回声（可延迟公开）",
)
def create_echo_route(
    origin_id: uuid.UUID,
    data: EchoCreateRequest,
    request: Request,
    session: Session = Depends(get_db),
    auth: AuthContext = Depends(require_csrf),
) -> EchoOut:
    enforce_rate_limit(request, "echo:create", str(auth.user.id), *WRITE_LIMIT)
    origin = get_origin_or_404(session, origin_id)
    echo = create_echo(session, auth.user, origin, data)
    return echo_out(session, echo, origin, auth.user)
