"""档案 OCR 人工校对工作台：不可变原始 OCR、草稿、正式版本、恢复与并发保护。"""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.enums import (
    ArchiveProofreadRevisionStatus,
    ArchiveProofreadStatus,
    ArchiveTextKind,
    ModerationStatus,
)
from app.db.models import (
    ArchiveOcrRun,
    ArchivePage,
    ArchiveProofreadRevision,
    ArchiveTextVersion,
    User,
    utc_now,
)
from app.schemas.archive_proofreading import (
    ArchiveProofreadContentRequest,
    ArchiveProofreadingWorkspaceOut,
    ArchiveProofreadMark,
    ArchiveProofreadRevisionOut,
)
from app.services.archive_import import archive_page_detail
from app.services.audit import log_audit
from app.services.presenters import author_out


def _marks_as_dicts(marks: list[ArchiveProofreadMark]) -> list[dict[str, str]]:
    return [{"text": mark.text, "kind": mark.kind} for mark in marks]


def _mark_set(
    items: list[dict[str, str]] | list[ArchiveProofreadMark],
) -> set[tuple[str, str]]:
    result: set[tuple[str, str]] = set()
    for item in items:
        if isinstance(item, ArchiveProofreadMark):
            result.add((item.text, item.kind))
        else:
            result.add((str(item.get("text", "")), str(item.get("kind", ""))))
    return result


def _revision_out(
    session: Session, revision: ArchiveProofreadRevision
) -> ArchiveProofreadRevisionOut:
    creator = (
        session.get(User, revision.created_by_user_id)
        if revision.created_by_user_id is not None
        else None
    )
    restored_version: int | None = None
    if revision.restored_from_revision_id is not None:
        restored = session.get(
            ArchiveProofreadRevision, revision.restored_from_revision_id
        )
        restored_version = restored.version_no if restored is not None else None
    raw_marks = revision.uncertain_marks or []
    importer = (
        session.get(User, revision.imported_by_user_id)
        if revision.imported_by_user_id is not None
        else None
    )
    marks = [
        ArchiveProofreadMark.model_validate(
            {"text": str(item.get("text", "")), "kind": item.get("kind")}
        )
        for item in raw_marks
        if isinstance(item, dict)
    ]
    return ArchiveProofreadRevisionOut(
        id=revision.id,
        version_no=revision.version_no,
        status=revision.status,
        text=revision.text,
        notes=revision.notes,
        uncertain_marks=marks,
        created_by=author_out(creator) if creator is not None else None,
        created_at=revision.created_at,
        submitted_at=revision.submitted_at,
        restored_from_revision_id=revision.restored_from_revision_id,
        restored_from_version_no=restored_version,
        source_ocr_run_id=revision.source_ocr_run_id,
        record_origin=revision.record_origin or "native",
        legacy_source_table=revision.legacy_source_table,
        legacy_source_id=revision.legacy_source_id,
        legacy_original_status=revision.legacy_original_status,
        legacy_operator_ref=revision.legacy_operator_ref,
        legacy_recorded_at_raw=revision.legacy_recorded_at_raw,
        imported_at=revision.imported_at,
        imported_by=author_out(importer) if importer is not None else None,
    )


def get_proofreading_workspace(
    session: Session, page: ArchivePage
) -> ArchiveProofreadingWorkspaceOut:
    """返回工作台所需页面资料、当前编辑版本、正式版本与完整版本历史。

    版本号单调递增且永不重用。``draft`` 只在最新版本仍为草稿时存在；
    较旧的草稿保留在 ``revisions`` 中，但不会复活为当前编辑内容。
    """

    revisions = session.scalars(
        select(ArchiveProofreadRevision)
        .where(ArchiveProofreadRevision.archive_page_id == page.id)
        .order_by(ArchiveProofreadRevision.version_no.desc())
    ).all()
    outputs = [_revision_out(session, revision) for revision in revisions]
    head = revisions[0] if revisions else None
    draft = (
        outputs[0]
        if head is not None
        and head.status == ArchiveProofreadRevisionStatus.DRAFT.value
        else None
    )
    official = next((item for item in outputs if item.status == "submitted"), None)

    siblings = session.scalars(
        select(ArchivePage)
        .where(ArchivePage.source_id == page.source_id)
        .order_by(ArchivePage.page_id, ArchivePage.id)
    ).all()
    ids = [item.id for item in siblings]
    if page.id in ids:
        index = ids.index(page.id)
        previous_id = ids[index - 1] if index > 0 else None
        next_id = ids[index + 1] if index + 1 < len(ids) else None
        position = index + 1
    else:
        previous_id = None
        next_id = None
        position = 0
    return ArchiveProofreadingWorkspaceOut(
        page=archive_page_detail(session, page),
        head_version_no=head.version_no if head is not None else 0,
        draft=draft,
        official=official,
        revisions=outputs,
        previous_record_id=previous_id,
        next_record_id=next_id,
        page_position=position,
        source_page_count=len(ids),
    )


def _head_version_no(session: Session, page_id: uuid.UUID) -> int:
    value = session.scalar(
        select(func.max(ArchiveProofreadRevision.version_no)).where(
            ArchiveProofreadRevision.archive_page_id == page_id
        )
    )
    return int(value or 0)


def _latest_submitted(
    session: Session, page_id: uuid.UUID
) -> ArchiveProofreadRevision | None:
    return session.scalar(
        select(ArchiveProofreadRevision)
        .where(
            ArchiveProofreadRevision.archive_page_id == page_id,
            ArchiveProofreadRevision.status
            == ArchiveProofreadRevisionStatus.SUBMITTED.value,
        )
        .order_by(ArchiveProofreadRevision.version_no.desc())
        .limit(1)
    )


def _check_expected_version(
    session: Session, page: ArchivePage, expected_version_no: int
) -> int:
    current = _head_version_no(session, page.id)
    if current != expected_version_no:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"这页已有新的校对保存（当前第 {current} 版）。"
                "请先刷新最新内容，再继续编辑；本次内容尚未保存。"
            ),
        )
    return current


def _content_changed(
    previous: ArchiveProofreadRevision | None,
    text: str,
    marks: list[dict[str, str]],
) -> bool:
    if previous is None:
        return True
    return previous.text != text or _mark_set(
        previous.uncertain_marks or []
    ) != _mark_set(marks)


def _upsert_current_proofread_text(
    session: Session, page: ArchivePage, text: str
) -> None:
    """同步旧接口读取的当前正式人工文本；OCR 原文行永远不在这里被修改。"""

    current = session.scalar(
        select(ArchiveTextVersion).where(
            ArchiveTextVersion.archive_page_id == page.id,
            ArchiveTextVersion.kind == ArchiveTextKind.MANUAL_PROOFREAD.value,
        )
    )
    if current is None:
        session.add(
            ArchiveTextVersion(
                archive_page_id=page.id,
                kind=ArchiveTextKind.MANUAL_PROOFREAD.value,
                text=text,
                blocks=None,
                engine="manual_workspace",
                external_status=None,
                upstream_updated_at=None,
            )
        )
        return
    current.text = text
    current.engine = "manual_workspace"
    current.external_status = None
    current.upstream_updated_at = None


def _new_revision(
    session: Session,
    page: ArchivePage,
    *,
    text: str,
    notes: str | None,
    marks: list[dict[str, str]],
    created_by_user_id: uuid.UUID,
    version_no: int,
    submitted: bool,
    restored_from_revision_id: uuid.UUID | None = None,
    source_ocr_run_id: uuid.UUID | None = None,
) -> ArchiveProofreadRevision:
    now = utc_now()
    revision = ArchiveProofreadRevision(
        archive_page_id=page.id,
        version_no=version_no,
        status=(
            ArchiveProofreadRevisionStatus.SUBMITTED.value
            if submitted
            else ArchiveProofreadRevisionStatus.DRAFT.value
        ),
        text=text,
        notes=notes,
        uncertain_marks=marks,
        created_by_user_id=created_by_user_id,
        created_at=now,
        submitted_at=now if submitted else None,
        restored_from_revision_id=restored_from_revision_id,
        source_ocr_run_id=source_ocr_run_id,
    )
    session.add(revision)
    page.updated_at = now
    return revision


def _checked_source_ocr_run_id(
    session: Session, page: ArchivePage, run_id: uuid.UUID | None
) -> uuid.UUID | None:
    """可选关联必须存在且属于当前档案页；不能拿另一漂流本的同名页 OCR 结果。"""

    if run_id is None:
        return None
    run = session.get(ArchiveOcrRun, run_id)
    if run is None or run.archive_page_id != page.id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="关联的 OCR 识别版本不属于当前档案页面，未保存人工校对。",
        )
    return run.id


def _workspace_after_commit(
    session: Session, page: ArchivePage
) -> ArchiveProofreadingWorkspaceOut:
    # 路由携带的 page 属于本 session；commit 后 SQLAlchemy 会按需刷新其属性。
    return get_proofreading_workspace(session, page)


def save_proofread_draft(
    session: Session,
    page: ArchivePage,
    request: ArchiveProofreadContentRequest,
    *,
    expected_version_no: int,
    actor: User,
) -> ArchiveProofreadingWorkspaceOut:
    current = _check_expected_version(session, page, expected_version_no)
    source_ocr_run_id = _checked_source_ocr_run_id(
        session, page, request.source_ocr_run_id
    )
    marks = _marks_as_dicts(request.uncertain_marks)
    try:
        revision = _new_revision(
            session,
            page,
            text=request.text,
            notes=request.notes,
            marks=marks,
            created_by_user_id=actor.id,
            version_no=current + 1,
            submitted=False,
            source_ocr_run_id=source_ocr_run_id,
        )
        page.proofread_status = ArchiveProofreadStatus.DRAFT.value
        log_audit(
            session,
            actor_user_id=actor.id,
            action="archive.proofread_draft_saved",
            resource_type="archive_page",
            resource_id=page.id,
            details={
                "version_no": revision.version_no,
                "to": "draft",
                "scope": "proofread",
            },
        )
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="这页已有新的校对保存。请先刷新最新内容，再继续编辑；本次内容尚未保存。",
        ) from None
    except HTTPException:
        session.rollback()
        raise
    except Exception:
        session.rollback()
        raise
    return _workspace_after_commit(session, page)


def submit_proofread(
    session: Session,
    page: ArchivePage,
    request: ArchiveProofreadContentRequest,
    *,
    expected_version_no: int,
    actor: User,
) -> ArchiveProofreadingWorkspaceOut:
    current = _check_expected_version(session, page, expected_version_no)
    source_ocr_run_id = _checked_source_ocr_run_id(
        session, page, request.source_ocr_run_id
    )
    previous_official = _latest_submitted(session, page.id)
    marks = _marks_as_dicts(request.uncertain_marks)
    changed = _content_changed(previous_official, request.text, marks)
    try:
        revision = _new_revision(
            session,
            page,
            text=request.text,
            notes=request.notes,
            marks=marks,
            created_by_user_id=actor.id,
            version_no=current + 1,
            submitted=True,
            source_ocr_run_id=source_ocr_run_id,
        )
        _upsert_current_proofread_text(session, page, request.text)
        page.proofread_status = (
            ArchiveProofreadStatus.NEEDS_REVIEW.value
            if marks
            else ArchiveProofreadStatus.DONE.value
        )
        if changed:
            page.review_status = ModerationStatus.PENDING.value
        log_audit(
            session,
            actor_user_id=actor.id,
            action="archive.proofread_submitted",
            resource_type="archive_page",
            resource_id=page.id,
            details={
                "version_no": revision.version_no,
                "from": str(previous_official.version_no)
                if previous_official
                else "none",
                "to": "submitted",
                "scope": "proofread",
            },
        )
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="这页已有新的校对保存。请先刷新最新内容，再继续编辑；本次内容尚未保存。",
        ) from None
    except HTTPException:
        session.rollback()
        raise
    except Exception:
        session.rollback()
        raise
    return _workspace_after_commit(session, page)


def restore_proofread_revision(
    session: Session,
    page: ArchivePage,
    revision_id: uuid.UUID,
    *,
    expected_version_no: int,
    actor: User,
) -> ArchiveProofreadingWorkspaceOut:
    current = _check_expected_version(session, page, expected_version_no)
    target = session.get(ArchiveProofreadRevision, revision_id)
    if target is None or target.archive_page_id != page.id:
        raise HTTPException(status_code=404, detail="找不到这个校对版本。")
    if target.status != ArchiveProofreadRevisionStatus.SUBMITTED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="只能恢复已提交的校对版本；草稿请继续编辑后提交。",
        )
    previous_official = _latest_submitted(session, page.id)
    marks = [
        {"text": str(item.get("text", "")), "kind": str(item.get("kind", ""))}
        for item in (target.uncertain_marks or [])
        if isinstance(item, dict)
    ]
    changed = _content_changed(previous_official, target.text, marks)
    try:
        revision = _new_revision(
            session,
            page,
            text=target.text,
            notes=f"恢复自第 {target.version_no} 版",
            marks=marks,
            created_by_user_id=actor.id,
            version_no=current + 1,
            submitted=True,
            restored_from_revision_id=target.id,
            source_ocr_run_id=target.source_ocr_run_id,
        )
        _upsert_current_proofread_text(session, page, target.text)
        page.proofread_status = (
            ArchiveProofreadStatus.NEEDS_REVIEW.value
            if marks
            else ArchiveProofreadStatus.DONE.value
        )
        if changed:
            page.review_status = ModerationStatus.PENDING.value
        log_audit(
            session,
            actor_user_id=actor.id,
            action="archive.proofread_restored",
            resource_type="archive_page",
            resource_id=page.id,
            details={
                "version_no": revision.version_no,
                "from": str(previous_official.version_no)
                if previous_official
                else "none",
                "restored_from_version": target.version_no,
                "to": "submitted",
                "scope": "proofread",
            },
        )
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="这页已有新的校对保存。请先刷新最新内容，再继续编辑；本次内容尚未保存。",
        ) from None
    except HTTPException:
        session.rollback()
        raise
    except Exception:
        session.rollback()
        raise
    return _workspace_after_commit(session, page)
