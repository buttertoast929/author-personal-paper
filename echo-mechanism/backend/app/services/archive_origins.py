"""M4 档案条目→原声：生成私有草稿、关联已有原声、来源快照与公开可见性闸门。"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.enums import (
    ArchiveAuthorizationStatus,
    ArchiveOriginLinkRelation,
    LifecycleStatus,
    ModerationStatus,
    OriginSourceType,
    Visibility,
)
from app.db.models import (
    ArchiveAuthorization,
    ArchiveCollection,
    ArchiveEntry,
    ArchiveEntryOriginLink,
    ArchiveEntrySource,
    ArchiveFile,
    ArchivePage,
    ArchiveProofreadRevision,
    Origin,
    User,
    utc_now,
)
from app.schemas.archive_governance import ArchiveAuthorizationOut
from app.schemas.archive_origins import (
    ArchiveEntryOriginLinkListOut,
    ArchiveEntryOriginLinkOut,
    ArchiveOriginCandidateListOut,
    ArchiveOriginCandidateOut,
    ArchiveOriginGenerateRequest,
    ArchiveOriginLinkRequest,
    ArchiveOriginPreviewOut,
)
from app.services.archive_governance import (
    _authorization_out,
    _effective_status,
    _permissions_out,
    refresh_expired_authorizations,
)
from app.services.audit import log_audit
from app.services.presenters import author_out


def _latest_entry_authorization(
    session: Session, entry_id: uuid.UUID
) -> ArchiveAuthorization | None:
    return session.scalar(
        select(ArchiveAuthorization)
        .where(ArchiveAuthorization.archive_entry_id == entry_id)
        .order_by(ArchiveAuthorization.version_no.desc())
        .limit(1)
    )


def _entry_blockers(
    session: Session,
    entry: ArchiveEntry,
    *,
    include_link: bool = True,
) -> tuple[ArchiveAuthorization | None, list[str]]:
    refresh_expired_authorizations(session)
    blockers: list[str] = []
    if entry.review_status != ModerationStatus.APPROVED.value:
        blockers.append("内容条目尚未审核通过（需独立档案审核 approved）。")
    if not entry.proofread_text.strip():
        blockers.append("内容条目的校对文字为空，无法生成原声。")
    authorization = _latest_entry_authorization(session, entry.id)
    if authorization is None:
        blockers.append("缺少有效的档案授权登记。")
    else:
        effective = _effective_status(authorization)
        permissions = _permissions_out(authorization)
        if effective not in (
            ArchiveAuthorizationStatus.GRANTED,
            ArchiveAuthorizationStatus.PARTIALLY_GRANTED,
        ):
            blockers.append("当前最新授权不是有效授权状态。")
        elif not permissions.generate_origin:
            blockers.append("当前有效授权未勾选「生成原声」。")
    if include_link and session.scalar(
        select(ArchiveEntryOriginLink).where(
            ArchiveEntryOriginLink.entry_id == entry.id
        )
    ):
        blockers.append("该条目已经关联原声，不能重复生成或再次关联。")
    return authorization, blockers


def archive_origin_public_gate(session: Session, origin: Origin) -> bool:
    """统一公开可见性闸门：有档案关联的原声还必须满足条目审核与授权。"""

    link = session.scalar(
        select(ArchiveEntryOriginLink).where(
            ArchiveEntryOriginLink.origin_id == origin.id
        )
    )
    if link is None:
        return True
    entry = session.get(ArchiveEntry, link.entry_id)
    if entry is None or entry.review_status != ModerationStatus.APPROVED.value:
        return False
    refresh_expired_authorizations(session)
    authorization = _latest_entry_authorization(session, entry.id)
    if authorization is None:
        return False
    if _effective_status(authorization) not in (
        ArchiveAuthorizationStatus.GRANTED,
        ArchiveAuthorizationStatus.PARTIALLY_GRANTED,
    ):
        return False
    return _permissions_out(authorization).public_display


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _provenance_snapshot(
    session: Session,
    entry: ArchiveEntry,
    authorization: ArchiveAuthorization,
    actor: User,
    relation_type: str,
    origin_id: uuid.UUID,
) -> dict[str, Any]:
    collection = session.get(ArchiveCollection, entry.collection_id)
    source_rows = session.scalars(
        select(ArchiveEntrySource)
        .where(ArchiveEntrySource.entry_id == entry.id)
        .order_by(ArchiveEntrySource.ordinal, ArchiveEntrySource.id)
    ).all()
    sources: list[dict[str, Any]] = []
    for source in source_rows:
        page = session.get(ArchivePage, source.archive_page_id)
        region = (
            session.get(ArchiveFile, source.region_file_id)
            if source.region_file_id is not None
            else None
        )
        revision = (
            session.get(ArchiveProofreadRevision, source.proofread_revision_id)
            if source.proofread_revision_id is not None
            else None
        )
        sources.append(
            {
                "ordinal": source.ordinal,
                "archive_page_id": str(source.archive_page_id),
                "archive_page_code": page.page_id if page is not None else None,
                "region_file_id": str(source.region_file_id)
                if source.region_file_id
                else None,
                "region_ordinal": region.ordinal if region is not None else None,
                "proofread_revision_id": str(source.proofread_revision_id)
                if source.proofread_revision_id
                else None,
                "proofread_version_no": revision.version_no
                if revision is not None
                else None,
            }
        )
    permissions = _permissions_out(authorization)
    return {
        "entry_id": str(entry.id),
        "entry_code": entry.entry_code,
        "entry_type": entry.entry_type,
        "collection_id": str(entry.collection_id),
        "collection_title": collection.title if collection is not None else None,
        "author_display_name": entry.author_display_name,
        "author_user_id": str(entry.author_user_id) if entry.author_user_id else None,
        "historical_date": {
            "precision": entry.historical_time_precision,
            "year": entry.historical_year,
            "month": entry.historical_month,
            "day": entry.historical_day,
        },
        "entry_review_status": entry.review_status,
        "origin_id": str(origin_id),
        "relation_type": relation_type,
        "linked_by_user_id": str(actor.id),
        "linked_at": _iso(utc_now()),
        "sources": sources,
        "authorization": {
            "id": str(authorization.id),
            "version_no": authorization.version_no,
            "status": _effective_status(authorization).value,
            "basis_text": authorization.basis_text,
            "basis_reference": authorization.basis_reference,
            "expires_at": _iso(authorization.expires_at),
            "permissions": permissions.model_dump(),
        },
    }


def archive_origin_link_out(
    session: Session, link: ArchiveEntryOriginLink
) -> ArchiveEntryOriginLinkOut:
    entry = session.get(ArchiveEntry, link.entry_id)
    origin = session.get(Origin, link.origin_id)
    authorization = (
        session.get(ArchiveAuthorization, link.authorization_id)
        if link.authorization_id is not None
        else None
    )
    linked_by = (
        session.get(User, link.linked_by_user_id)
        if link.linked_by_user_id is not None
        else None
    )
    if entry is None or origin is None:
        raise HTTPException(status_code=404, detail="关联的条目或原声不存在。")
    return ArchiveEntryOriginLinkOut(
        id=link.id,
        entry_id=link.entry_id,
        entry_code=entry.entry_code,
        origin_id=link.origin_id,
        origin_title=origin.title,
        origin_is_anonymous=origin.is_anonymous,
        origin_visibility=origin.visibility,
        origin_moderation_status=origin.moderation_status,
        origin_authorization_status=origin.authorization_status,
        relation_type=ArchiveOriginLinkRelation(link.relation_type),
        authorization_id=link.authorization_id,
        authorization_version_no=authorization.version_no
        if authorization is not None
        else None,
        linked_by=author_out(linked_by) if linked_by is not None else None,
        created_at=link.created_at,
        provenance_snapshot=link.provenance_snapshot,
    )


def _entry_link(session: Session, entry_id: uuid.UUID) -> ArchiveEntryOriginLink | None:
    return session.scalar(
        select(ArchiveEntryOriginLink).where(
            ArchiveEntryOriginLink.entry_id == entry_id
        )
    )


def _default_title(entry: ArchiveEntry) -> str:
    return f"{entry.entry_code} · {entry.author_display_name}"[:200]


def archive_origin_preview(
    session: Session, entry: ArchiveEntry
) -> ArchiveOriginPreviewOut:
    authorization, blockers = _entry_blockers(session, entry)
    link = _entry_link(session, entry.id)
    authorization_out: ArchiveAuthorizationOut | None = (
        _authorization_out(session, authorization)
        if authorization is not None
        else None
    )
    warnings: list[str] = []
    if authorization is not None and not _permissions_out(authorization).public_display:
        warnings.append(
            "当前授权未勾选「公开展示」；生成后仍须另行完成原声审核、授权与公开展示登记，不能直接公开。"
        )
    return ArchiveOriginPreviewOut(
        entry_id=entry.id,
        linked=archive_origin_link_out(session, link) if link is not None else None,
        eligible=not blockers and link is None,
        blockers=blockers,
        warnings=warnings,
        default_title=_default_title(entry),
        default_body=entry.proofread_text,
        default_is_anonymous=entry.author_user_id is None,
        review_status=entry.review_status,
        authorization=authorization_out,
    )


def _assert_can_create_link(
    session: Session, entry: ArchiveEntry
) -> ArchiveAuthorization:
    authorization, _blockers = _entry_blockers(session, entry)
    if _entry_link(session, entry.id) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="该条目已经关联原声，不能重复生成或再次关联。",
        )
    if entry.review_status != ModerationStatus.APPROVED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="内容条目尚未审核通过，不能生成或关联原声。",
        )
    if authorization is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="缺少有效的档案授权登记，不能生成或关联原声。",
        )
    effective = _effective_status(authorization)
    if (
        effective
        not in (
            ArchiveAuthorizationStatus.GRANTED,
            ArchiveAuthorizationStatus.PARTIALLY_GRANTED,
        )
        or not _permissions_out(authorization).generate_origin
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="当前有效档案授权未勾选「生成原声」或已不是有效授权。",
        )
    if not entry.proofread_text.strip():
        raise HTTPException(
            status_code=422, detail="内容条目的校对文字为空，无法生成原声。"
        )
    return authorization


def generate_archive_origin(
    session: Session,
    entry: ArchiveEntry,
    request: ArchiveOriginGenerateRequest,
    *,
    actor: User,
) -> ArchiveEntryOriginLinkOut:
    authorization = _assert_can_create_link(session, entry)
    origin = Origin(
        author_id=actor.id,
        title=request.title,
        body=entry.proofread_text,
        source_type=OriginSourceType.ARCHIVE_IMPORT.value,
        lifecycle_status=LifecycleStatus.ACTIVE.value,
        moderation_status=ModerationStatus.PENDING.value,
        authorization_status="missing",
        visibility=Visibility.PRIVATE.value,
        is_anonymous=request.is_anonymous,
        content_time_precision=entry.historical_time_precision,
        content_created_year=entry.historical_year,
        content_created_month=entry.historical_month,
        content_created_day=entry.historical_day,
        digitized_at=utc_now(),
        publish_at=None,
    )
    session.add(origin)
    session.flush()
    link = ArchiveEntryOriginLink(
        entry_id=entry.id,
        origin_id=origin.id,
        relation_type=ArchiveOriginLinkRelation.GENERATED.value,
        authorization_id=authorization.id,
        linked_by_user_id=actor.id,
        provenance_snapshot=_provenance_snapshot(
            session,
            entry,
            authorization,
            actor,
            ArchiveOriginLinkRelation.GENERATED.value,
            origin.id,
        ),
    )
    session.add(link)
    session.flush()
    log_audit(
        session,
        actor_user_id=actor.id,
        action="origin.created",
        resource_type="origin",
        resource_id=origin.id,
        details={"visibility": origin.visibility, "to": origin.moderation_status},
    )
    log_audit(
        session,
        actor_user_id=actor.id,
        action="archive.origin_generated",
        resource_type="archive_entry",
        resource_id=entry.id,
        details={
            "scope": "entry",
            "count": len(link.provenance_snapshot.get("sources", [])),
        },
    )
    session.commit()
    return archive_origin_link_out(session, link)


def link_archive_origin(
    session: Session,
    entry: ArchiveEntry,
    request: ArchiveOriginLinkRequest,
    *,
    actor: User,
) -> ArchiveEntryOriginLinkOut:
    authorization = _assert_can_create_link(session, entry)
    origin = session.get(Origin, request.origin_id)
    if origin is None:
        raise HTTPException(status_code=404, detail="找不到要关联的原声。")
    if origin.lifecycle_status != LifecycleStatus.ACTIVE.value:
        raise HTTPException(status_code=409, detail="只能关联仍有效的原声。")
    existing = session.scalar(
        select(ArchiveEntryOriginLink).where(
            ArchiveEntryOriginLink.origin_id == origin.id
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=409, detail="该原声已关联另一个档案条目，避免重复生成/关联。"
        )
    if (
        origin.visibility == Visibility.PUBLIC.value
        and not _permissions_out(authorization).public_display
    ):
        raise HTTPException(
            status_code=409,
            detail="目标原声当前为公开，但条目尚无有效「公开展示」授权登记；请先登记或不要关联公开原声。",
        )
    link = ArchiveEntryOriginLink(
        entry_id=entry.id,
        origin_id=origin.id,
        relation_type=ArchiveOriginLinkRelation.LINKED.value,
        authorization_id=authorization.id,
        linked_by_user_id=actor.id,
        provenance_snapshot=_provenance_snapshot(
            session,
            entry,
            authorization,
            actor,
            ArchiveOriginLinkRelation.LINKED.value,
            origin.id,
        ),
    )
    session.add(link)
    session.flush()
    log_audit(
        session,
        actor_user_id=actor.id,
        action="archive.origin_linked",
        resource_type="archive_entry",
        resource_id=entry.id,
        details={
            "scope": "entry",
            "count": len(link.provenance_snapshot.get("sources", [])),
        },
    )
    session.commit()
    return archive_origin_link_out(session, link)


def list_archive_origin_links(
    session: Session, *, limit: int, offset: int
) -> ArchiveEntryOriginLinkListOut:
    total = int(
        session.scalar(select(func.count()).select_from(ArchiveEntryOriginLink)) or 0
    )
    rows = session.scalars(
        select(ArchiveEntryOriginLink)
        .order_by(ArchiveEntryOriginLink.created_at.desc(), ArchiveEntryOriginLink.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return ArchiveEntryOriginLinkListOut(
        items=[archive_origin_link_out(session, item) for item in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def list_archive_origin_candidates(
    session: Session, *, limit: int, offset: int
) -> ArchiveOriginCandidateListOut:
    total = int(
        session.scalar(
            select(func.count())
            .select_from(Origin)
            .where(Origin.lifecycle_status == LifecycleStatus.ACTIVE.value)
        )
        or 0
    )
    rows = session.scalars(
        select(Origin)
        .where(Origin.lifecycle_status == LifecycleStatus.ACTIVE.value)
        .order_by(Origin.created_at.desc(), Origin.id)
        .limit(limit)
        .offset(offset)
    ).all()
    linked_ids = set(session.scalars(select(ArchiveEntryOriginLink.origin_id)).all())
    return ArchiveOriginCandidateListOut(
        items=[
            ArchiveOriginCandidateOut(
                id=origin.id,
                title=origin.title,
                is_anonymous=origin.is_anonymous,
                visibility=origin.visibility,
                moderation_status=origin.moderation_status,
                authorization_status=origin.authorization_status,
                linked_to_entry=origin.id in linked_ids,
                created_at=origin.created_at,
            )
            for origin in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )
