"""M3 管理员档案独立审核与 8 项授权登记 API。"""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_current_auth, get_db, require_csrf
from app.core.rate_limit import WRITE_LIMIT, enforce_rate_limit
from app.schemas.archive_governance import (
    ArchiveAuthorizationCreateRequest,
    ArchiveAuthorizationListOut,
    ArchiveAuthorizationOut,
    ArchiveAuthorizationRevokeRequest,
    ArchiveReviewCreateRequest,
    ArchiveReviewListOut,
    ArchiveReviewOut,
)
from app.services.archive_governance import (
    create_authorization,
    create_review,
    list_authorizations,
    list_reviews,
    revoke_authorization,
)
from app.services.moderation import ensure_admin

router = APIRouter(prefix="/admin/archive", tags=["档案审核与授权"])


def _write_limit(request: Request, actor_id: uuid.UUID) -> None:
    enforce_rate_limit(request, "archive:governance", str(actor_id), *WRITE_LIMIT)


@router.get(
    "/reviews",
    response_model=ArchiveReviewListOut,
    summary="档案独立审核记录（可按目标筛选）",
)
def archive_review_list(
    target_type: Literal["page", "entry"] | None = None,
    target_id: uuid.UUID | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchiveReviewListOut:
    ensure_admin(auth.user)
    return list_reviews(
        session,
        target_type=target_type,
        target_id=target_id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/reviews",
    response_model=ArchiveReviewOut,
    status_code=status.HTTP_201_CREATED,
    summary="记录独立档案审核决定（追加记录，不自动授权/公开）",
)
def archive_review_create(
    data: ArchiveReviewCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveReviewOut:
    ensure_admin(auth.user)
    _write_limit(request, auth.user.id)
    return create_review(session, data, actor=auth.user)


@router.get(
    "/authorizations",
    response_model=ArchiveAuthorizationListOut,
    summary="档案独立授权登记版本列表（可按目标筛选）",
)
def archive_authorization_list(
    target_type: Literal["page", "entry"] | None = None,
    target_id: uuid.UUID | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchiveAuthorizationListOut:
    ensure_admin(auth.user)
    return list_authorizations(
        session,
        target_type=target_type,
        target_id=target_id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/authorizations",
    response_model=ArchiveAuthorizationOut,
    status_code=status.HTTP_201_CREATED,
    summary="登记档案授权：8 项权限独立、依据与有效期",
)
def archive_authorization_create(
    data: ArchiveAuthorizationCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveAuthorizationOut:
    ensure_admin(auth.user)
    _write_limit(request, auth.user.id)
    return create_authorization(session, data, actor=auth.user)


@router.post(
    "/authorizations/{authorization_id}/revoke",
    response_model=ArchiveAuthorizationOut,
    status_code=status.HTTP_201_CREATED,
    summary="撤回当前有效授权（新建 revoked 版本与事件）",
)
def archive_authorization_revoke(
    authorization_id: uuid.UUID,
    data: ArchiveAuthorizationRevokeRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveAuthorizationOut:
    ensure_admin(auth.user)
    _write_limit(request, auth.user.id)
    return revoke_authorization(session, authorization_id, data, actor=auth.user)
