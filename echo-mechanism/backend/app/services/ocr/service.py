"""单页 OCR 识别编排：权限闸门、Provider 调用、追加式保存与墨河格式导出。"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import (
    ArchiveAuthorization,
    ArchiveEntry,
    ArchiveEntrySource,
    ArchiveFile,
    ArchiveOcrRun,
    ArchivePage,
    User,
    utc_now,
)
from app.schemas.archive_ocr import (
    ArchiveOcrRecognitionRequest,
    ArchiveOcrRunOut,
    OcrProviderStatusOut,
)
from app.schemas.archive_proofreading import ArchiveProofreadingWorkspaceOut
from app.schemas.common import AuthorOut
from app.services.archive_governance import (
    PERMISSION_COLUMNS,
    refresh_expired_authorizations,
)
from app.services.archive_import import archive_file_path
from app.services.ocr.base import (
    OcrProviderError,
    OcrProviderTimeout,
    OcrProviderUnavailable,
)
from app.services.ocr.mohe_handwriting import (
    MOHE_PROMPT_VERSION,
    MoheHandwritingResult,
    render_mohe_prompt,
    to_mohe_page_json_from_structured,
)
from app.services.ocr.normalization import normalize_text, to_mohe_page_json
from app.services.ocr.registry import (
    get_provider,
    list_provider_statuses,
    preferred_provider_key,
)

logger = logging.getLogger(__name__)

SUPPORTED_STATUSES = {"granted", "partially_granted"}


def load_prompt(page_id: str) -> str:
    """版本化墨河手写规范 + 程序控制的页面编号（模型不能决定目标页/路径）。"""

    return render_mohe_prompt(page_id)


def list_ocr_provider_statuses(settings: Settings) -> list[OcrProviderStatusOut]:
    return list_provider_statuses(settings)


def attach_workspace_ocr(
    session: Session,
    page: ArchivePage,
    settings: Settings,
    workspace: ArchiveProofreadingWorkspaceOut,
) -> ArchiveProofreadingWorkspaceOut:
    """给所有工作台响应同样附上当前识别/历史/Provider 状态（保存草稿响应也不丢）。"""

    return workspace.model_copy(
        update={
            "ocr_runs": list_ocr_runs(session, page),
            "ocr_providers": list_ocr_provider_statuses(settings),
        }
    )


def ocr_run_out(session: Session, run: ArchiveOcrRun) -> ArchiveOcrRunOut:
    creator = (
        session.get(User, run.created_by_user_id) if run.created_by_user_id else None
    )
    return ArchiveOcrRunOut(
        id=run.id,
        archive_page_id=run.archive_page_id,
        archive_file_id=run.archive_file_id,
        input_sha256=run.input_sha256,
        input_media_type=run.input_media_type,
        source_type=run.source_type,
        page_id=run.page_id,
        region_id=run.region_id,
        region_ordinal=run.region_ordinal,
        version_no=run.version_no,
        provider=run.provider,
        model=run.model,
        model_version=run.model_version,
        prompt_version=run.prompt_version,
        raw_text=run.raw_text,
        raw_response=run.raw_response,
        blocks=run.blocks,
        uncertain_marks=run.uncertain_marks or [],
        confidence=run.confidence,
        structured_result=run.structured_result,
        status=run.status,
        error_type=run.error_type,
        error_message=run.error_message,
        external_confirmed=bool(run.external_confirmed),
        external_processing_basis=run.external_processing_basis,
        started_at=run.started_at,
        finished_at=run.finished_at,
        created_by=AuthorOut(
            display_name=creator.display_name, username=creator.username
        )
        if creator
        else None,
        created_at=run.created_at,
    )


def list_ocr_runs(session: Session, page: ArchivePage) -> list[ArchiveOcrRunOut]:
    rows = session.scalars(
        select(ArchiveOcrRun)
        .where(ArchiveOcrRun.archive_page_id == page.id)
        .order_by(ArchiveOcrRun.version_no.desc(), ArchiveOcrRun.created_at.desc())
    ).all()
    return [ocr_run_out(session, row) for row in rows]


def get_current_ocr_run(session: Session, page: ArchivePage) -> ArchiveOcrRun | None:
    return session.scalar(
        select(ArchiveOcrRun)
        .where(
            ArchiveOcrRun.archive_page_id == page.id,
            ArchiveOcrRun.status == "succeeded",
        )
        .order_by(ArchiveOcrRun.version_no.desc(), ArchiveOcrRun.created_at.desc())
        .limit(1)
    )


def _source_file(
    session: Session, page: ArchivePage, request: ArchiveOcrRecognitionRequest
) -> ArchiveFile:
    if request.source_type == "region":
        file = session.get(ArchiveFile, request.region_file_id)
        if file is None or file.archive_page_id != page.id or file.role != "region":
            raise HTTPException(status_code=422, detail="所选分区不属于当前档案页面。")
        return file
    file = session.scalar(
        select(ArchiveFile)
        .where(
            ArchiveFile.archive_page_id == page.id,
            ArchiveFile.role == request.source_type,
        )
        .order_by(ArchiveFile.ordinal, ArchiveFile.id)
        .limit(1)
    )
    if file is None:
        raise HTTPException(status_code=422, detail="当前页面没有所选类型的图片。")
    return file


def _has_external_ai(authorization: ArchiveAuthorization | None) -> bool:
    if authorization is None or authorization.status not in SUPPORTED_STATUSES:
        return False
    return bool(getattr(authorization, PERMISSION_COLUMNS["external_ai"], False))


def ensure_external_processing_authorized(
    session: Session, page: ArchivePage, file: ArchiveFile, source_type: str
) -> None:
    """外部发送前：本页每个引用条目都须有最新有效 external_ai 授权；无条目则用页级授权。"""

    refresh_expired_authorizations(session)
    statements = (
        select(ArchiveEntry)
        .join(ArchiveEntrySource, ArchiveEntrySource.entry_id == ArchiveEntry.id)
        .where(ArchiveEntrySource.archive_page_id == page.id)
    )
    if source_type == "region":
        statements = statements.where(
            or_(
                ArchiveEntrySource.region_file_id.is_(None),
                ArchiveEntrySource.region_file_id == file.id,
            )
        )
    entries = list(session.scalars(statements).unique().all())
    if entries:
        for entry in entries:
            authorization = session.scalar(
                select(ArchiveAuthorization)
                .where(ArchiveAuthorization.archive_entry_id == entry.id)
                .order_by(ArchiveAuthorization.version_no.desc())
                .limit(1)
            )
            if not _has_external_ai(authorization):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="已拒绝外部识别：本页关联的每个内容条目都须有最新有效授权且勾选“外部 AI 处理”；单个作者或公开展示授权不等于整页外发授权。未发送图片。",
                )
        return
    authorization = session.scalar(
        select(ArchiveAuthorization)
        .where(ArchiveAuthorization.archive_page_id == page.id)
        .order_by(ArchiveAuthorization.version_no.desc())
        .limit(1)
    )
    if not _has_external_ai(authorization):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="已拒绝外部识别：本页没有可覆盖该图片的最新有效“外部 AI 处理”页级授权。未发送图片。",
        )


def _next_version(session: Session, page: ArchivePage) -> int:
    value = session.scalar(
        select(func.max(ArchiveOcrRun.version_no)).where(
            ArchiveOcrRun.archive_page_id == page.id
        )
    )
    return int(value or 0) + 1


def recognize_page_ocr(
    session: Session,
    settings: Settings,
    page: ArchivePage,
    request: ArchiveOcrRecognitionRequest,
    actor: User,
) -> ArchiveOcrRunOut:
    key = request.provider or preferred_provider_key(settings) or "local"
    try:
        provider = get_provider(settings, key)
    except OcrProviderUnavailable as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(error)
        ) from error
    file = _source_file(session, page, request)
    if file.media_type not in provider.supports_images:
        raise HTTPException(
            status_code=422, detail="当前图片格式不受所选 OCR 引擎支持。"
        )
    if provider.is_external:
        if not request.external_confirmed:
            raise HTTPException(
                status_code=403,
                detail="外部识别需要管理员明确确认外部处理与可能费用。未发送图片。",
            )
        if not request.external_processing_basis:
            raise HTTPException(
                status_code=422, detail="外部识别必须填写外部处理授权依据。"
            )
        ensure_external_processing_authorized(session, page, file, request.source_type)
    image_path, _ = archive_file_path(session, settings.archive_storage_dir, file.id)
    prompt = load_prompt(page.page_id)
    region_id = str(file.id) if request.source_type == "region" else None
    region_ordinal = file.ordinal if request.source_type == "region" else None
    started = utc_now()
    raw_text = ""
    blocks: list[dict[str, Any]] | None = None
    raw_response: str | None = None
    uncertain_marks: list[dict[str, str]] = []
    confidence: float | None = None
    structured_result: dict[str, Any] | None = None
    model = ""
    model_version: str | None = None
    prompt_version: str | None = None
    status_value = "succeeded"
    error_type: str | None = None
    error_message: str | None = None
    try:
        output = provider.recognize(
            image_path,
            media_type=file.media_type,
            page_id=page.page_id,
            region_id=region_id,
            region_ordinal=region_ordinal,
            prompt=prompt,
            prompt_version=MOHE_PROMPT_VERSION,
        )
        model = output.model
        model_version = output.model_version
        prompt_version = output.prompt_version
        raw_text = normalize_text(output.raw_text)
        blocks = output.blocks
        raw_response = output.raw_response
        uncertain_marks = output.uncertain_marks
        confidence = (
            output.confidence
            if output.confidence is not None and 0 <= output.confidence <= 1
            else None
        )
        structured_result = output.structured_result
    except OcrProviderTimeout as error:
        status_value, error_type, error_message = (
            "timeout",
            error.error_type,
            error.message,
        )
        model = provider.model_info()[0]
    except OcrProviderError as error:
        status_value, error_type, error_message = (
            "failed",
            error.error_type,
            str(error)[:1000],
        )
        raw_response = error.raw_response
        model = provider.model_info()[0]
    except Exception:
        logger.exception("OCR provider unexpected failure (%s)", provider.key)
        status_value, error_type, error_message = (
            "failed",
            "internal_error",
            "识别引擎内部错误；未保存结果，请检查服务端日志。",
        )
        model = provider.model_info()[0]
    finished = utc_now()
    run = ArchiveOcrRun(
        archive_page_id=page.id,
        archive_file_id=file.id,
        input_sha256=file.sha256,
        input_media_type=file.media_type,
        source_type=request.source_type,
        page_id=page.page_id,
        region_id=region_id,
        region_ordinal=region_ordinal,
        version_no=_next_version(session, page),
        provider=provider.key,
        model=model or provider.model_info()[0],
        model_version=model_version,
        prompt_version=prompt_version,
        raw_text=raw_text,
        raw_response=raw_response,
        blocks=blocks,
        uncertain_marks=uncertain_marks,
        confidence=confidence,
        structured_result=structured_result,
        status=status_value,
        error_type=error_type,
        error_message=error_message,
        external_confirmed=bool(provider.is_external and request.external_confirmed),
        external_processing_basis=request.external_processing_basis
        if provider.is_external
        else None,
        started_at=started,
        finished_at=finished,
        created_by_user_id=actor.id,
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    return ocr_run_out(session, run)


def export_ocr_run_as_mohe_json(session: Session, run: ArchiveOcrRun) -> dict[str, Any]:
    file = session.get(ArchiveFile, run.archive_file_id)
    image_name = file.display_name if file is not None else f"{run.page_id}.png"
    if run.structured_result is not None:
        structured = MoheHandwritingResult.model_validate(run.structured_result)
        return to_mohe_page_json_from_structured(
            structured,
            run_id=str(run.id),
            image_name=image_name,
            provider=run.provider,
            model=run.model,
            model_version=run.model_version,
            prompt_version=run.prompt_version,
        )
    return to_mohe_page_json(
        page_id=run.page_id,
        image_name=image_name,
        provider=run.provider,
        model=run.model,
        model_version=run.model_version,
        prompt_version=run.prompt_version,
        raw_text=run.raw_text,
        blocks=run.blocks,
        run_id=str(run.id),
    )
