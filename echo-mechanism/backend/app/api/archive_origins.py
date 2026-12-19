"""M4 管理员档案条目→原声预览/生成/关联已有原声 API。"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_current_auth, get_db, require_csrf
from app.core.rate_limit import WRITE_LIMIT, enforce_rate_limit
from app.schemas.archive_origins import (
    ArchiveEntryOriginLinkListOut,
    ArchiveEntryOriginLinkOut,
    ArchiveOriginCandidateListOut,
    ArchiveOriginGenerateRequest,
    ArchiveOriginLinkRequest,
    ArchiveOriginPreviewOut,
)
from app.services.archive_entries import get_entry_or_404
from app.services.archive_origins import (
    archive_origin_preview,
    generate_archive_origin,
    link_archive_origin,
    list_archive_origin_candidates,
    list_archive_origin_links,
)
from app.services.moderation import ensure_admin

router = APIRouter(prefix="/admin/archive", tags=["档案原声闭环"])


def _write_limit(request: Request, actor_id: uuid.UUID) -> None:
    enforce_rate_limit(request, "archive:origin", str(actor_id), *WRITE_LIMIT)


@router.get(
    "/entries/{entry_id}/origin-preview",
    response_model=ArchiveOriginPreviewOut,
    summary="原声生成预览：条目/授权/来源快照/阻塞原因与当前关联",
)
def archive_entry_origin_preview_route(
    entry_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchiveOriginPreviewOut:
    ensure_admin(auth.user)
    entry = get_entry_or_404(session, entry_id)
    return archive_origin_preview(session, entry)


@router.post(
    "/entries/{entry_id}/generate-origin",
    response_model=ArchiveEntryOriginLinkOut,
    status_code=status.HTTP_201_CREATED,
    summary="由档案条目生成私有原声草稿并保留来源/授权快照（需审核通过+生成原声授权）",
)
def generate_archive_entry_origin(
    entry_id: uuid.UUID,
    data: ArchiveOriginGenerateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveEntryOriginLinkOut:
    ensure_admin(auth.user)
    _write_limit(request, auth.user.id)
    entry = get_entry_or_404(session, entry_id)
    return generate_archive_origin(session, entry, data, actor=auth.user)


@router.post(
    "/entries/{entry_id}/link-origin",
    response_model=ArchiveEntryOriginLinkOut,
    status_code=status.HTTP_201_CREATED,
    summary="关联已有原声（不重复生成；保留来源与授权快照；需审核通过+生成原声授权）",
)
def link_archive_entry_origin(
    entry_id: uuid.UUID,
    data: ArchiveOriginLinkRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveEntryOriginLinkOut:
    ensure_admin(auth.user)
    _write_limit(request, auth.user.id)
    entry = get_entry_or_404(session, entry_id)
    return link_archive_origin(session, entry, data, actor=auth.user)


@router.get(
    "/origin-links",
    response_model=ArchiveEntryOriginLinkListOut,
    summary="已关联原声的档案条目与来源/授权快照",
)
def archive_origin_link_list(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchiveEntryOriginLinkListOut:
    ensure_admin(auth.user)
    return list_archive_origin_links(session, limit=limit, offset=offset)


@router.get(
    "/origin-candidates",
    response_model=ArchiveOriginCandidateListOut,
    summary="可关联的现有原声候选（管理员）",
)
def archive_origin_candidates(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchiveOriginCandidateListOut:
    ensure_admin(auth.user)
    return list_archive_origin_candidates(session, limit=limit, offset=offset)
