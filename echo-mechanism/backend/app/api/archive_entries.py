"""M2 管理员档案工作台 API：漂流本、页面归属与内容条目。"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_current_auth, get_db, require_csrf
from app.core.rate_limit import WRITE_LIMIT, enforce_rate_limit
from app.schemas.archive_entries import (
    ArchiveAssignmentResultOut,
    ArchiveCollectionCreateRequest,
    ArchiveCollectionDetailOut,
    ArchiveCollectionListOut,
    ArchiveCollectionOut,
    ArchiveCollectionUpdateRequest,
    ArchiveEntryCreateRequest,
    ArchiveEntryListOut,
    ArchiveEntryOut,
    ArchiveEntryUpdateRequest,
)
from app.services.archive_entries import (
    archive_entry_out,
    assign_page,
    collection_detail,
    create_collection,
    create_entry,
    get_collection_or_404,
    get_entry_or_404,
    list_collections,
    list_entries,
    remove_page,
    update_collection,
    update_entry,
)
from app.services.archive_import import get_archive_page_or_404
from app.services.moderation import ensure_admin

router = APIRouter(prefix="/admin/archive", tags=["档案工作台"])


def _write_limit(request: Request, actor_id: uuid.UUID) -> None:
    enforce_rate_limit(request, "archive:metadata", str(actor_id), *WRITE_LIMIT)


@router.get(
    "/collections",
    response_model=ArchiveCollectionListOut,
    summary="漂流本列表（管理员）",
)
def archive_collections(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchiveCollectionListOut:
    ensure_admin(auth.user)
    return list_collections(session, limit=limit, offset=offset)


@router.post(
    "/collections",
    response_model=ArchiveCollectionOut,
    status_code=status.HTTP_201_CREATED,
    summary="新建业务漂流本（不是导入批次）",
)
def create_archive_collection(
    data: ArchiveCollectionCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveCollectionOut:
    ensure_admin(auth.user)
    _write_limit(request, auth.user.id)
    return create_collection(session, data, actor=auth.user)


@router.get(
    "/collections/{collection_id}",
    response_model=ArchiveCollectionDetailOut,
    summary="漂流本详情：页面、分区图片与内容条目",
)
def archive_collection_detail(
    collection_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchiveCollectionDetailOut:
    ensure_admin(auth.user)
    collection = get_collection_or_404(session, collection_id)
    return collection_detail(session, collection)


@router.patch(
    "/collections/{collection_id}",
    response_model=ArchiveCollectionOut,
    summary="修改漂流本标题/说明",
)
def update_archive_collection(
    collection_id: uuid.UUID,
    data: ArchiveCollectionUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveCollectionOut:
    ensure_admin(auth.user)
    _write_limit(request, auth.user.id)
    collection = get_collection_or_404(session, collection_id)
    return update_collection(session, collection, data, actor=auth.user)


@router.post(
    "/collections/{collection_id}/pages/{record_id}",
    response_model=ArchiveAssignmentResultOut,
    summary="把档案页归入一本漂流本（一页至多一本）",
)
def assign_archive_collection_page(
    collection_id: uuid.UUID,
    record_id: uuid.UUID,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveAssignmentResultOut:
    ensure_admin(auth.user)
    _write_limit(request, auth.user.id)
    collection = get_collection_or_404(session, collection_id)
    page = get_archive_page_or_404(session, record_id)
    detail = assign_page(session, collection, page, actor=auth.user)
    return ArchiveAssignmentResultOut(collection=detail, message="页面已归入漂流本。")


@router.delete(
    "/collections/{collection_id}/pages/{record_id}",
    response_model=ArchiveAssignmentResultOut,
    summary="从漂流本移出页面；被条目引用时拒绝",
)
def remove_archive_collection_page(
    collection_id: uuid.UUID,
    record_id: uuid.UUID,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveAssignmentResultOut:
    ensure_admin(auth.user)
    _write_limit(request, auth.user.id)
    collection = get_collection_or_404(session, collection_id)
    page = get_archive_page_or_404(session, record_id)
    detail = remove_page(session, collection, page, actor=auth.user)
    return ArchiveAssignmentResultOut(collection=detail, message="页面已从漂流本移出。")


@router.get(
    "/entries",
    response_model=ArchiveEntryListOut,
    summary="内容条目列表（可按 collection_id 过滤）",
)
def archive_entry_list(
    collection_id: uuid.UUID | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchiveEntryListOut:
    ensure_admin(auth.user)
    return list_entries(
        session, collection_id=collection_id, limit=limit, offset=offset
    )


@router.post(
    "/entries",
    response_model=ArchiveEntryOut,
    status_code=status.HTTP_201_CREATED,
    summary="新建内容条目：多页/多分区来源、作者显示名与独立状态",
)
def create_archive_entry(
    data: ArchiveEntryCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveEntryOut:
    ensure_admin(auth.user)
    _write_limit(request, auth.user.id)
    return create_entry(session, data, actor=auth.user)


@router.get(
    "/entries/{entry_id}",
    response_model=ArchiveEntryOut,
    summary="内容条目详情与全部来源",
)
def archive_entry_detail(
    entry_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchiveEntryOut:
    ensure_admin(auth.user)
    return archive_entry_out(session, get_entry_or_404(session, entry_id))


@router.patch(
    "/entries/{entry_id}",
    response_model=ArchiveEntryOut,
    summary="修改内容条目/来源；内容变化回到待审核，不改变授权状态",
)
def update_archive_entry(
    entry_id: uuid.UUID,
    data: ArchiveEntryUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveEntryOut:
    ensure_admin(auth.user)
    _write_limit(request, auth.user.id)
    entry = get_entry_or_404(session, entry_id)
    return update_entry(session, entry, data, actor=auth.user)
