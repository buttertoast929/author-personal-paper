"""M2 档案漂流本、内容条目与多页/多分区来源；所有操作仍为管理员私有档案。"""

from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.enums import (
    ArchiveEntryType,
    ArchiveFileRole,
    ArchiveProofreadRevisionStatus,
    ArchiveTextKind,
    AuthorizationStatus,
    ModerationStatus,
    TimePrecision,
)
from app.db.models import (
    ArchiveCollection,
    ArchiveCollectionPage,
    ArchiveEntry,
    ArchiveEntrySource,
    ArchiveFile,
    ArchivePage,
    ArchiveProofreadRevision,
    ArchiveTextVersion,
    User,
    utc_now,
)
from app.schemas.archive_entries import (
    ArchiveCollectionCreateRequest,
    ArchiveCollectionDetailOut,
    ArchiveCollectionListOut,
    ArchiveCollectionOut,
    ArchiveCollectionPageOut,
    ArchiveCollectionUpdateRequest,
    ArchiveEntryCreateRequest,
    ArchiveEntryListOut,
    ArchiveEntryOut,
    ArchiveEntrySourceIn,
    ArchiveEntrySourceOut,
    ArchiveEntryUpdateRequest,
)
from app.schemas.origin import ContentTimeOut
from app.services.archive_governance import refresh_expired_authorizations
from app.services.archive_import import _file_out, _page_out
from app.services.audit import log_audit
from app.services.presenters import author_out


def get_collection_or_404(
    session: Session, collection_id: uuid.UUID
) -> ArchiveCollection:
    collection = session.get(ArchiveCollection, collection_id)
    if collection is None:
        raise HTTPException(status_code=404, detail="找不到这本漂流本。")
    return collection


def get_entry_or_404(session: Session, entry_id: uuid.UUID) -> ArchiveEntry:
    entry = session.get(ArchiveEntry, entry_id)
    if entry is None:
        raise HTTPException(status_code=404, detail="找不到这个内容条目。")
    return entry


def _collection_counts(session: Session, collection_id: uuid.UUID) -> tuple[int, int]:
    page_count = int(
        session.scalar(
            select(func.count())
            .select_from(ArchiveCollectionPage)
            .where(ArchiveCollectionPage.collection_id == collection_id)
        )
        or 0
    )
    entry_count = int(
        session.scalar(
            select(func.count())
            .select_from(ArchiveEntry)
            .where(ArchiveEntry.collection_id == collection_id)
        )
        or 0
    )
    return page_count, entry_count


def _collection_out(
    session: Session, collection: ArchiveCollection
) -> ArchiveCollectionOut:
    creator = (
        session.get(User, collection.created_by_user_id)
        if collection.created_by_user_id is not None
        else None
    )
    page_count, entry_count = _collection_counts(session, collection.id)
    return ArchiveCollectionOut(
        id=collection.id,
        title=collection.title,
        description=collection.description,
        created_by=author_out(creator) if creator is not None else None,
        created_at=collection.created_at,
        updated_at=collection.updated_at,
        page_count=page_count,
        entry_count=entry_count,
    )


def _source_out(session: Session, source: ArchiveEntrySource) -> ArchiveEntrySourceOut:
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
    return ArchiveEntrySourceOut(
        id=source.id,
        ordinal=source.ordinal,
        archive_page_id=source.archive_page_id,
        archive_page_code=page.page_id if page is not None else "（页面已删除）",
        region_file_id=source.region_file_id,
        region_ordinal=region.ordinal if region is not None else None,
        proofread_revision_id=source.proofread_revision_id,
        proofread_version_no=revision.version_no if revision is not None else None,
    )


def archive_entry_out(session: Session, entry: ArchiveEntry) -> ArchiveEntryOut:
    refresh_expired_authorizations(session)
    collection = session.get(ArchiveCollection, entry.collection_id)
    creator = (
        session.get(User, entry.created_by_user_id)
        if entry.created_by_user_id is not None
        else None
    )
    sources = session.scalars(
        select(ArchiveEntrySource)
        .where(ArchiveEntrySource.entry_id == entry.id)
        .order_by(
            ArchiveEntrySource.ordinal,
            ArchiveEntrySource.created_at,
            ArchiveEntrySource.id,
        )
    ).all()
    return ArchiveEntryOut(
        id=entry.id,
        entry_code=entry.entry_code,
        collection_id=entry.collection_id,
        collection_title=collection.title
        if collection is not None
        else "（漂流本已删除）",
        entry_type=ArchiveEntryType(entry.entry_type),
        author_display_name=entry.author_display_name,
        author_user_id=entry.author_user_id,
        historical_date=ContentTimeOut(
            precision=TimePrecision(entry.historical_time_precision),
            year=entry.historical_year,
            month=entry.historical_month,
            day=entry.historical_day,
        ),
        raw_text=entry.raw_text,
        proofread_text=entry.proofread_text,
        notes=entry.notes,
        usage_scope=entry.usage_scope,
        review_status=entry.review_status,
        authorization_status=entry.authorization_status,
        sources=[_source_out(session, source) for source in sources],
        created_by=author_out(creator) if creator is not None else None,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
    )


def list_collections(
    session: Session, *, limit: int, offset: int
) -> ArchiveCollectionListOut:
    total = int(
        session.scalar(select(func.count()).select_from(ArchiveCollection)) or 0
    )
    rows = session.scalars(
        select(ArchiveCollection)
        .order_by(ArchiveCollection.updated_at.desc(), ArchiveCollection.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return ArchiveCollectionListOut(
        items=[_collection_out(session, row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def create_collection(
    session: Session,
    request: ArchiveCollectionCreateRequest,
    *,
    actor: User,
) -> ArchiveCollectionOut:
    collection = ArchiveCollection(
        title=request.title,
        description=request.description,
        created_by_user_id=actor.id,
    )
    session.add(collection)
    session.flush()
    log_audit(
        session,
        actor_user_id=actor.id,
        action="archive.collection_created",
        resource_type="archive_collection",
        resource_id=collection.id,
        details={"scope": "internal"},
    )
    session.commit()
    return _collection_out(session, collection)


def update_collection(
    session: Session,
    collection: ArchiveCollection,
    request: ArchiveCollectionUpdateRequest,
    *,
    actor: User,
) -> ArchiveCollectionOut:
    fields = request.model_fields_set
    if "title" in fields and request.title is not None:
        collection.title = request.title
    if "description" in fields:
        collection.description = request.description
    if fields:
        collection.updated_at = utc_now()
        log_audit(
            session,
            actor_user_id=actor.id,
            action="archive.collection_updated",
            resource_type="archive_collection",
            resource_id=collection.id,
            details={"scope": "internal"},
        )
        session.commit()
    return _collection_out(session, collection)


def _collection_pages(
    session: Session, collection_id: uuid.UUID
) -> list[ArchiveCollectionPageOut]:
    pages = session.scalars(
        select(ArchivePage)
        .join(
            ArchiveCollectionPage,
            ArchiveCollectionPage.archive_page_id == ArchivePage.id,
        )
        .where(ArchiveCollectionPage.collection_id == collection_id)
        .order_by(ArchivePage.page_id, ArchivePage.id)
    ).all()
    result: list[ArchiveCollectionPageOut] = []
    for page in pages:
        files = session.scalars(
            select(ArchiveFile)
            .where(ArchiveFile.archive_page_id == page.id)
            .order_by(ArchiveFile.ordinal, ArchiveFile.role)
        ).all()
        result.append(
            ArchiveCollectionPageOut(
                **_page_out(session, page).model_dump(),
                files=[_file_out(item) for item in files],
            )
        )
    return result


def collection_detail(
    session: Session, collection: ArchiveCollection
) -> ArchiveCollectionDetailOut:
    base = _collection_out(session, collection)
    entries = session.scalars(
        select(ArchiveEntry)
        .where(ArchiveEntry.collection_id == collection.id)
        .order_by(ArchiveEntry.created_at.desc(), ArchiveEntry.id)
    ).all()
    return ArchiveCollectionDetailOut(
        **base.model_dump(),
        pages=_collection_pages(session, collection.id),
        entries=[archive_entry_out(session, entry) for entry in entries],
    )


def assign_page(
    session: Session,
    collection: ArchiveCollection,
    page: ArchivePage,
    *,
    actor: User,
) -> ArchiveCollectionDetailOut:
    existing = session.scalar(
        select(ArchiveCollectionPage).where(
            ArchiveCollectionPage.archive_page_id == page.id
        )
    )
    if existing is not None:
        if existing.collection_id == collection.id:
            return collection_detail(session, collection)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="这页已归入另一本漂流本，请先从原漂流本移出。",
        )
    session.add(
        ArchiveCollectionPage(collection_id=collection.id, archive_page_id=page.id)
    )
    collection.updated_at = utc_now()
    log_audit(
        session,
        actor_user_id=actor.id,
        action="archive.collection_page_assigned",
        resource_type="archive_collection",
        resource_id=collection.id,
        details={"scope": "page"},
    )
    session.commit()
    return collection_detail(session, collection)


def remove_page(
    session: Session,
    collection: ArchiveCollection,
    page: ArchivePage,
    *,
    actor: User,
) -> ArchiveCollectionDetailOut:
    existing = session.scalar(
        select(ArchiveCollectionPage).where(
            ArchiveCollectionPage.archive_page_id == page.id,
            ArchiveCollectionPage.collection_id == collection.id,
        )
    )
    if existing is None:
        raise HTTPException(status_code=404, detail="这页没有归入这本漂流本。")
    used = int(
        session.scalar(
            select(func.count())
            .select_from(ArchiveEntrySource)
            .join(ArchiveEntry, ArchiveEntry.id == ArchiveEntrySource.entry_id)
            .where(
                ArchiveEntry.collection_id == collection.id,
                ArchiveEntrySource.archive_page_id == page.id,
            )
        )
        or 0
    )
    if used:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="这页仍是内容条目的来源，不能从漂流本移出；请先调整条目来源。",
        )
    session.delete(existing)
    collection.updated_at = utc_now()
    log_audit(
        session,
        actor_user_id=actor.id,
        action="archive.collection_page_removed",
        resource_type="archive_collection",
        resource_id=collection.id,
        details={"scope": "page"},
    )
    session.commit()
    return collection_detail(session, collection)


def list_entries(
    session: Session,
    *,
    collection_id: uuid.UUID | None,
    limit: int,
    offset: int,
) -> ArchiveEntryListOut:
    condition = (
        [ArchiveEntry.collection_id == collection_id]
        if collection_id is not None
        else []
    )
    total = int(
        session.scalar(select(func.count()).select_from(ArchiveEntry).where(*condition))
        or 0
    )
    rows = session.scalars(
        select(ArchiveEntry)
        .where(*condition)
        .order_by(ArchiveEntry.created_at.desc(), ArchiveEntry.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return ArchiveEntryListOut(
        items=[archive_entry_out(session, entry) for entry in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def _latest_submitted_revision(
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


def _resolve_sources(
    session: Session,
    collection: ArchiveCollection,
    sources: list[ArchiveEntrySourceIn],
) -> list[tuple[ArchivePage, ArchiveFile | None, ArchiveProofreadRevision | None]]:
    resolved: list[
        tuple[ArchivePage, ArchiveFile | None, ArchiveProofreadRevision | None]
    ] = []
    seen: set[tuple[uuid.UUID, uuid.UUID | None]] = set()
    for source in sources:
        page = session.get(ArchivePage, source.archive_page_id)
        if page is None:
            raise HTTPException(
                status_code=422, detail="来源页面不存在，请重新选择档案页。"
            )
        membership = session.scalar(
            select(ArchiveCollectionPage).where(
                ArchiveCollectionPage.archive_page_id == page.id
            )
        )
        if membership is None or membership.collection_id != collection.id:
            raise HTTPException(
                status_code=422,
                detail="来源页面不属于这本漂流本，请先把页面归入漂流本。",
            )
        region = None
        if source.region_file_id is not None:
            region = session.get(ArchiveFile, source.region_file_id)
            if (
                region is None
                or region.archive_page_id != page.id
                or region.role != ArchiveFileRole.REGION.value
            ):
                raise HTTPException(
                    status_code=422, detail="来源图片不是该页的分区图片。"
                )
        revision = None
        if source.proofread_revision_id is not None:
            revision = session.get(
                ArchiveProofreadRevision, source.proofread_revision_id
            )
            if (
                revision is None
                or revision.archive_page_id != page.id
                or revision.status != ArchiveProofreadRevisionStatus.SUBMITTED.value
            ):
                raise HTTPException(
                    status_code=422,
                    detail="来源校对版本不属于该页或尚未正式提交。",
                )
        else:
            revision = _latest_submitted_revision(session, page.id)
        key = (page.id, region.id if region is not None else None)
        if key in seen:
            raise HTTPException(status_code=422, detail="同一来源页/分区不能重复添加。")
        seen.add(key)
        resolved.append((page, region, revision))
    return resolved


def _resolve_author_user(session: Session, user_id: uuid.UUID | None) -> User | None:
    if user_id is None:
        return None
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=422,
            detail="所选作者账号不存在；如不确定作者身份，请不要关联现实账号。",
        )
    return user


def _auto_texts(
    session: Session,
    resolved: list[
        tuple[ArchivePage, ArchiveFile | None, ArchiveProofreadRevision | None]
    ],
) -> tuple[str, str]:
    raw_parts: list[str] = []
    proof_parts: list[str] = []
    seen_pages: set[uuid.UUID] = set()
    for page, _region, revision in resolved:
        if page.id in seen_pages:
            continue
        seen_pages.add(page.id)
        raw = session.scalar(
            select(ArchiveTextVersion).where(
                ArchiveTextVersion.archive_page_id == page.id,
                ArchiveTextVersion.kind == ArchiveTextKind.OCR_RAW.value,
            )
        )
        if raw is not None and raw.text:
            raw_parts.append(raw.text)
        if revision is not None and revision.text:
            proof_parts.append(revision.text)
        else:
            legacy = session.scalar(
                select(ArchiveTextVersion).where(
                    ArchiveTextVersion.archive_page_id == page.id,
                    ArchiveTextVersion.kind == ArchiveTextKind.MANUAL_PROOFREAD.value,
                )
            )
            if legacy is not None and legacy.text:
                proof_parts.append(legacy.text)
    return "\n\n".join(raw_parts), "\n\n".join(proof_parts)


def _new_entry_code() -> str:
    return f"ARC-{uuid.uuid4().hex[:10].upper()}"


def _add_entry_sources(
    session: Session,
    entry: ArchiveEntry,
    resolved: list[
        tuple[ArchivePage, ArchiveFile | None, ArchiveProofreadRevision | None]
    ],
) -> None:
    for ordinal, (page, region, revision) in enumerate(resolved, start=1):
        session.add(
            ArchiveEntrySource(
                entry_id=entry.id,
                ordinal=ordinal,
                archive_page_id=page.id,
                region_file_id=region.id if region is not None else None,
                proofread_revision_id=revision.id if revision is not None else None,
            )
        )


def create_entry(
    session: Session,
    request: ArchiveEntryCreateRequest,
    *,
    actor: User,
) -> ArchiveEntryOut:
    collection = get_collection_or_404(session, request.collection_id)
    _resolve_author_user(session, request.author_user_id)
    resolved = _resolve_sources(session, collection, request.sources)
    raw_auto, proof_auto = _auto_texts(session, resolved)
    entry = ArchiveEntry(
        entry_code=request.entry_code or _new_entry_code(),
        collection_id=collection.id,
        entry_type=request.entry_type.value,
        author_display_name=request.author_display_name,
        author_user_id=request.author_user_id,
        historical_time_precision=request.historical_date.precision.value,
        historical_year=request.historical_date.year,
        historical_month=request.historical_date.month,
        historical_day=request.historical_date.day,
        raw_text=request.raw_text if request.raw_text is not None else raw_auto,
        proofread_text=(
            request.proofread_text if request.proofread_text is not None else proof_auto
        ),
        notes=request.notes,
        usage_scope=request.usage_scope,
        review_status=ModerationStatus.PENDING.value,
        authorization_status=AuthorizationStatus.MISSING.value,
        created_by_user_id=actor.id,
    )
    try:
        session.add(entry)
        session.flush()
        _add_entry_sources(session, entry, resolved)
        log_audit(
            session,
            actor_user_id=actor.id,
            action="archive.entry_created",
            resource_type="archive_entry",
            resource_id=entry.id,
            details={"scope": "entry", "count": len(resolved)},
        )
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="条目编号已存在，请换一个编号。",
        ) from None
    except HTTPException:
        session.rollback()
        raise
    except Exception:
        session.rollback()
        raise
    return archive_entry_out(session, entry)


def update_entry(
    session: Session,
    entry: ArchiveEntry,
    request: ArchiveEntryUpdateRequest,
    *,
    actor: User,
) -> ArchiveEntryOut:
    collection = get_collection_or_404(session, entry.collection_id)
    _resolve_author_user(session, request.author_user_id)
    resolved = _resolve_sources(session, collection, request.sources)
    before_sources = tuple(
        sorted(
            (
                item.ordinal,
                item.archive_page_id,
                item.region_file_id,
                item.proofread_revision_id,
            )
            for item in session.scalars(
                select(ArchiveEntrySource).where(
                    ArchiveEntrySource.entry_id == entry.id
                )
            ).all()
        )
    )
    after_sources = tuple(
        sorted(
            (
                index,
                page.id,
                region.id if region is not None else None,
                revision.id if revision is not None else None,
            )
            for index, (page, region, revision) in enumerate(resolved, start=1)
        )
    )
    changed = (
        entry.entry_type != request.entry_type.value
        or entry.author_display_name != request.author_display_name
        or entry.author_user_id != request.author_user_id
        or entry.historical_time_precision != request.historical_date.precision.value
        or entry.historical_year != request.historical_date.year
        or entry.historical_month != request.historical_date.month
        or entry.historical_day != request.historical_date.day
        or entry.raw_text != request.raw_text
        or entry.proofread_text != request.proofread_text
        or entry.notes != request.notes
        or entry.usage_scope != request.usage_scope
        or before_sources != after_sources
    )
    entry.entry_type = request.entry_type.value
    entry.author_display_name = request.author_display_name
    entry.author_user_id = request.author_user_id
    entry.historical_time_precision = request.historical_date.precision.value
    entry.historical_year = request.historical_date.year
    entry.historical_month = request.historical_date.month
    entry.historical_day = request.historical_date.day
    entry.raw_text = request.raw_text
    entry.proofread_text = request.proofread_text
    entry.notes = request.notes
    entry.usage_scope = request.usage_scope
    if changed:
        entry.review_status = ModerationStatus.PENDING.value
    session.execute(
        delete(ArchiveEntrySource).where(ArchiveEntrySource.entry_id == entry.id)
    )
    _add_entry_sources(session, entry, resolved)
    entry.updated_at = utc_now()
    log_audit(
        session,
        actor_user_id=actor.id,
        action="archive.entry_updated",
        resource_type="archive_entry",
        resource_id=entry.id,
        details={"scope": "entry", "count": len(resolved)},
    )
    try:
        session.commit()
    except Exception:
        session.rollback()
        raise
    return archive_entry_out(session, entry)
