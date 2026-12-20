"""管理员档案导入 API：只读预览、确认导入、追溯查询与受保护图片访问。"""

from __future__ import annotations

import uuid
from typing import cast

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_current_auth, get_db, require_csrf
from app.core.config import Settings
from app.core.rate_limit import WRITE_LIMIT, enforce_rate_limit
from app.schemas.archive import (
    ArchiveImportCommitRequest,
    ArchiveImportDetailOut,
    ArchiveImportRequest,
    ArchivePageDetailOut,
    ArchivePageListOut,
    ArchivePreviewOut,
    ArchiveSourceListOut,
)
from app.schemas.archive_proofreading import (
    ArchiveProofreadDraftRequest,
    ArchiveProofreadingWorkspaceOut,
    ArchiveProofreadRestoreRequest,
    ArchiveProofreadSubmitRequest,
)
from app.services.archive_import import (
    archive_file_path,
    archive_import_detail,
    archive_page_detail,
    execute_archive_import,
    get_archive_page_or_404,
    get_archive_source_or_404,
    list_archive_pages,
    list_archive_sources,
    preview_archive_import,
)
from app.services.archive_proofreading import (
    get_proofreading_workspace,
    restore_proofread_revision,
    save_proofread_draft,
    submit_proofread,
)
from app.services.moderation import ensure_admin
from app.services.ocr.service import attach_workspace_ocr

router = APIRouter(prefix="/admin/archive", tags=["档案导入"])


def _storage_dir(request: Request) -> str:
    settings = cast(Settings, request.app.state.settings)
    return settings.archive_storage_dir


@router.post(
    "/imports/preview",
    response_model=ArchivePreviewOut,
    summary="只读预览：检查 manifest、页面、文件与去重，不写库",
)
def preview_archive(
    data: ArchiveImportRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchivePreviewOut:
    ensure_admin(auth.user)
    enforce_rate_limit(request, "archive:preview", str(auth.user.id), *WRITE_LIMIT)
    return preview_archive_import(session, data)


@router.post(
    "/imports",
    response_model=ArchiveImportDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="确认导入：核对预览摘要后写入私有档案批次",
)
def commit_archive_import(
    data: ArchiveImportCommitRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveImportDetailOut:
    ensure_admin(auth.user)
    enforce_rate_limit(request, "archive:import", str(auth.user.id), *WRITE_LIMIT)
    return execute_archive_import(session, auth.user, data, _storage_dir(request))


@router.get(
    "/imports",
    response_model=ArchiveSourceListOut,
    summary="档案导入批次（只返回摘要，不含本地绝对路径）",
)
def archive_imports(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchiveSourceListOut:
    ensure_admin(auth.user)
    return list_archive_sources(session, limit=limit, offset=offset)


@router.get(
    "/imports/{source_id}",
    response_model=ArchiveImportDetailOut,
    summary="一次档案导入的计数与失败原因记录",
)
def archive_import(
    source_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchiveImportDetailOut:
    ensure_admin(auth.user)
    source = get_archive_source_or_404(session, source_id)
    return archive_import_detail(session, source)


@router.get(
    "/pages",
    response_model=ArchivePageListOut,
    summary="已导入的私有档案页面（管理员只读）",
)
def archive_pages(
    source_id: uuid.UUID | None = None,
    page_id: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchivePageListOut:
    ensure_admin(auth.user)
    return list_archive_pages(
        session,
        source_id=source_id,
        page_id=page_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/pages/{record_id}",
    response_model=ArchivePageDetailOut,
    summary="档案页面详情：原图/整页/分区、OCR 原文与人工校对版本",
)
def archive_page(
    record_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchivePageDetailOut:
    ensure_admin(auth.user)
    page = get_archive_page_or_404(session, record_id)
    return archive_page_detail(session, page)


@router.get(
    "/pages/{record_id}/proofreading",
    response_model=ArchiveProofreadingWorkspaceOut,
    summary="OCR 人工校对工作台：图片、OCR 原文、草稿、正式版本与历史",
)
def archive_page_proofreading(
    record_id: uuid.UUID,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> ArchiveProofreadingWorkspaceOut:
    ensure_admin(auth.user)
    page = get_archive_page_or_404(session, record_id)
    workspace = get_proofreading_workspace(session, page)
    return attach_workspace_ocr(
        session, page, cast(Settings, request.app.state.settings), workspace
    )


@router.post(
    "/pages/{record_id}/proofreading/drafts",
    response_model=ArchiveProofreadingWorkspaceOut,
    status_code=status.HTTP_201_CREATED,
    summary="保存 OCR 人工校对草稿（不替换当前正式文本）",
)
def save_archive_proofreading_draft(
    record_id: uuid.UUID,
    data: ArchiveProofreadDraftRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveProofreadingWorkspaceOut:
    ensure_admin(auth.user)
    enforce_rate_limit(request, "archive:proofread", str(auth.user.id), *WRITE_LIMIT)
    page = get_archive_page_or_404(session, record_id)
    workspace = save_proofread_draft(
        session,
        page,
        data,
        expected_version_no=data.expected_version_no,
        actor=auth.user,
    )
    return attach_workspace_ocr(
        session, page, cast(Settings, request.app.state.settings), workspace
    )


@router.post(
    "/pages/{record_id}/proofreading/submit",
    response_model=ArchiveProofreadingWorkspaceOut,
    status_code=status.HTTP_201_CREATED,
    summary="提交 OCR 人工校对为新的正式版本；如有修改则重新进入审核",
)
def submit_archive_proofreading(
    record_id: uuid.UUID,
    data: ArchiveProofreadSubmitRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveProofreadingWorkspaceOut:
    ensure_admin(auth.user)
    enforce_rate_limit(request, "archive:proofread", str(auth.user.id), *WRITE_LIMIT)
    page = get_archive_page_or_404(session, record_id)
    workspace = submit_proofread(
        session,
        page,
        data,
        expected_version_no=data.expected_version_no,
        actor=auth.user,
    )
    return attach_workspace_ocr(
        session, page, cast(Settings, request.app.state.settings), workspace
    )


@router.post(
    "/pages/{record_id}/proofreading/revisions/{revision_id}/restore",
    response_model=ArchiveProofreadingWorkspaceOut,
    status_code=status.HTTP_201_CREATED,
    summary="恢复历史已提交校对为新版本（不覆盖历史，不改 OCR 原文）",
)
def restore_archive_proofreading_revision(
    record_id: uuid.UUID,
    revision_id: uuid.UUID,
    data: ArchiveProofreadRestoreRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveProofreadingWorkspaceOut:
    ensure_admin(auth.user)
    enforce_rate_limit(request, "archive:proofread", str(auth.user.id), *WRITE_LIMIT)
    page = get_archive_page_or_404(session, record_id)
    workspace = restore_proofread_revision(
        session,
        page,
        revision_id,
        expected_version_no=data.expected_version_no,
        actor=auth.user,
    )
    return attach_workspace_ocr(
        session, page, cast(Settings, request.app.state.settings), workspace
    )


@router.get(
    "/files/{file_id}",
    response_class=FileResponse,
    summary="受保护档案图片下载（管理员会话；不是静态公开目录）",
)
def archive_file(
    file_id: uuid.UUID,
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> FileResponse:
    ensure_admin(auth.user)
    path, file = archive_file_path(session, _storage_dir(request), file_id)
    return FileResponse(
        path,
        media_type=file.media_type,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
