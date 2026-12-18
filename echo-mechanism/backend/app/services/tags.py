"""原声主题标签：规范化、替换与聚合读取。"""

from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.discovery import MAX_ORIGIN_TAGS, MAX_TAG_LENGTH
from app.db.models import OriginTag, Tag


def normalize_tag_name(raw: str) -> str:
    name = " ".join(raw.strip().lstrip("#").strip().split()).casefold()
    if not name:
        raise ValueError("标签不能为空")
    if len(name) > MAX_TAG_LENGTH:
        raise ValueError(f"单个标签不能超过 {MAX_TAG_LENGTH} 个字符")
    if any(ord(char) < 32 for char in name):
        raise ValueError("标签不能包含控制字符")
    return name


def normalize_tag_names(
    values: list[str], *, max_count: int = MAX_ORIGIN_TAGS
) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for raw in values:
        try:
            name = normalize_tag_name(raw)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from None
        if name not in seen:
            seen.add(name)
            names.append(name)
    if len(names) > max_count:
        raise HTTPException(
            status_code=422, detail=f"最多设置 {max_count} 个主题标签。"
        )
    return names


def replace_origin_tags(
    session: Session, origin_id: uuid.UUID, tag_names: list[str]
) -> bool:
    """替换一个原声的标签；返回标签集合是否真实变化。"""

    wanted = normalize_tag_names(tag_names)
    current = set(origin_tag_names(session, origin_id))
    if current == set(wanted):
        return False

    current_rows = session.execute(
        select(OriginTag.tag_id, Tag.name)
        .join(Tag, Tag.id == OriginTag.tag_id)
        .where(OriginTag.origin_id == origin_id)
    ).all()
    for tag_id, name in current_rows:
        if name not in wanted:
            session.execute(
                delete(OriginTag).where(
                    OriginTag.origin_id == origin_id,
                    OriginTag.tag_id == tag_id,
                )
            )

    for name in wanted:
        if name in current:
            continue
        tag = session.scalar(select(Tag).where(Tag.name == name))
        if tag is None:
            tag = Tag(name=name)
            session.add(tag)
            session.flush()
        session.add(OriginTag(origin_id=origin_id, tag_id=tag.id))
    session.flush()
    return True


def origin_tag_names(session: Session, origin_id: uuid.UUID) -> list[str]:
    rows = session.execute(
        select(Tag.name)
        .join(OriginTag, OriginTag.tag_id == Tag.id)
        .where(OriginTag.origin_id == origin_id)
        .order_by(Tag.name)
    ).scalars()
    return list(rows)


def origin_tags_map(
    session: Session, origin_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[str]]:
    result: dict[uuid.UUID, list[str]] = {origin_id: [] for origin_id in origin_ids}
    if not origin_ids:
        return result
    rows = session.execute(
        select(OriginTag.origin_id, Tag.name)
        .join(Tag, Tag.id == OriginTag.tag_id)
        .where(OriginTag.origin_id.in_(origin_ids))
        .order_by(Tag.name)
    ).all()
    for origin_id, name in rows:
        result.setdefault(origin_id, []).append(name)
    return result


def public_tag_counts(
    session: Session, origin_ids: list[uuid.UUID]
) -> list[tuple[str, int]]:
    if not origin_ids:
        return []
    rows = session.execute(
        select(Tag.name, func.count(OriginTag.origin_id))
        .join(OriginTag, OriginTag.tag_id == Tag.id)
        .where(OriginTag.origin_id.in_(origin_ids))
        .group_by(Tag.id, Tag.name)
        .order_by(func.count(OriginTag.origin_id).desc(), Tag.name.asc())
    ).all()
    return [(name, int(count)) for name, count in rows]
