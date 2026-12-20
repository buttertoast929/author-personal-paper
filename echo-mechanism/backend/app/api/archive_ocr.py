"""管理员单页 OCR API：配置/可用引擎、识别、识别历史与墨河格式导出。"""

from __future__ import annotations

import uuid
from typing import cast

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_current_auth, get_db, require_csrf
from app.core.config import Settings
from app.core.rate_limit import WRITE_LIMIT, enforce_rate_limit
from app.db.models import ArchiveOcrRun
from app.schemas.archive_ocr import (
    ArchiveOcrRecognitionRequest,
    ArchiveOcrRunOut,
    OcrProviderStatusOut,
)
from app.schemas.archive_proofreading import ArchiveProofreadingWorkspaceOut
from app.services.archive_import import get_archive_page_or_404
from app.services.archive_proofreading import get_proofreading_workspace
from app.services.moderation import ensure_admin
from app.services.ocr.service import (
    attach_workspace_ocr,
    export_ocr_run_as_mohe_json,
    list_ocr_provider_statuses,
    list_ocr_runs,
    recognize_page_ocr,
)

router = APIRouter(prefix="/admin/archive", tags=["OCR 识别"])


def _settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


@router.get(
    "/ocr/providers",
    response_model=list[OcrProviderStatusOut],
    summary="OCR Provider 配置状态；只返回非秘密信息",
)
def get_ocr_providers(
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
) -> list[OcrProviderStatusOut]:
    ensure_admin(auth.user)
    return list_ocr_provider_statuses(_settings(request))


@router.get(
    "/pages/{record_id}/ocr/runs",
    response_model=list[ArchiveOcrRunOut],
    summary="本页所有 OCR 识别尝试/版本（含失败，不覆盖历史）",
)
def get_ocr_run_history(
    record_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> list[ArchiveOcrRunOut]:
    ensure_admin(auth.user)
    page = get_archive_page_or_404(session, record_id)
    return list_ocr_runs(session, page)


@router.post(
    "/pages/{record_id}/ocr/recognize",
    response_model=ArchiveProofreadingWorkspaceOut,
    status_code=status.HTTP_201_CREATED,
    summary="识别处理后的整页/原始扫描/当前分区；追加式保存并返回最新工作台",
)
def recognize_archive_page_ocr(
    record_id: uuid.UUID,
    data: ArchiveOcrRecognitionRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> ArchiveProofreadingWorkspaceOut:
    ensure_admin(auth.user)
    enforce_rate_limit(request, "archive:ocr", str(auth.user.id), *WRITE_LIMIT)
    page = get_archive_page_or_404(session, record_id)
    recognize_page_ocr(session, _settings(request), page, data, auth.user)
    workspace = get_proofreading_workspace(session, page)
    return attach_workspace_ocr(session, page, _settings(request), workspace)


@router.get(
    "/ocr/runs/{run_id}/export/mohe",
    summary="把某次 OCR 结果导出为墨河计划 page JSON 形状（受保护正文，仅管理员）",
)
def export_ocr_run(
    run_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> dict:
    ensure_admin(auth.user)
    run = session.get(ArchiveOcrRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="找不到这次 OCR 识别记录。")
    return export_ocr_run_as_mohe_json(session, run)
