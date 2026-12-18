"""回声池、随机发现、历史上的今天、推荐规则与权重配置接口。"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    AuthContext,
    get_current_auth,
    get_db,
    get_optional_auth,
    require_csrf,
)
from app.core.discovery import (
    DEFAULT_POOL_LIMIT,
    MAX_POOL_LIMIT,
)
from app.core.rate_limit import WRITE_LIMIT, enforce_rate_limit
from app.db.models import User
from app.schemas.common import require_aware
from app.schemas.pool import (
    DiscoveryPoolOut,
    DiscoveryRulesOut,
    DiscoveryWeights,
    OriginViewRequest,
    TagListOut,
    TopicPreferencesOut,
    TopicPreferencesRequest,
)
from app.services.access import materialize_publications
from app.services.discovery import (
    clear_origin_views,
    discovery_rules,
    get_discovery_pool,
    get_user_topic_preferences,
    public_tags,
    record_origin_view,
    set_user_topic_preferences,
    update_discovery_weights,
)

router = APIRouter(prefix="/pool", tags=["回声池"])
admin_router = APIRouter(prefix="/admin/discovery", tags=["回声池配置"])


def _viewer(auth: AuthContext | None) -> User | None:
    return auth.user if auth is not None else None


def _materialize(session: Session) -> None:
    if materialize_publications(session):
        session.commit()


def _aware_filter(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    try:
        return require_aware(value)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None


@router.get(
    "", response_model=DiscoveryPoolOut, summary="回声池（推荐/随机/最新/最早）"
)
def list_pool(
    mode: Literal["recommended", "random", "latest", "oldest"] = "recommended",
    unanswered: bool | None = None,
    year: int | None = Query(default=None, ge=1, le=9999),
    tag: str | None = Query(default=None, max_length=30),
    published_after: datetime | None = None,
    published_before: datetime | None = None,
    exclude_ids: list[uuid.UUID] | None = Query(default=None),
    seed: str | None = Query(
        default=None,
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    ),
    limit: int = Query(default=DEFAULT_POOL_LIMIT, ge=1, le=MAX_POOL_LIMIT),
    offset: int = Query(default=0, ge=0),
    as_of: date | None = None,
    session: Session = Depends(get_db),
    auth: AuthContext | None = Depends(get_optional_auth),
) -> DiscoveryPoolOut:
    _materialize(session)
    return get_discovery_pool(
        session,
        _viewer(auth),
        mode=mode,
        unanswered=unanswered,
        year=year,
        tag=tag,
        published_after=_aware_filter(published_after),
        published_before=_aware_filter(published_before),
        as_of=as_of,
        exclude_ids=exclude_ids,
        seed=seed,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/on-this-day",
    response_model=DiscoveryPoolOut,
    summary="历史上的今天（只看精确到日且往年月日相同的公开原声）",
)
def on_this_day(
    year: int | None = Query(default=None, ge=1, le=9999),
    tag: str | None = Query(default=None, max_length=30),
    unanswered: bool | None = None,
    published_after: datetime | None = None,
    published_before: datetime | None = None,
    exclude_ids: list[uuid.UUID] | None = Query(default=None),
    seed: str | None = Query(
        default=None,
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    ),
    limit: int = Query(default=DEFAULT_POOL_LIMIT, ge=1, le=MAX_POOL_LIMIT),
    offset: int = Query(default=0, ge=0),
    as_of: date | None = None,
    session: Session = Depends(get_db),
    auth: AuthContext | None = Depends(get_optional_auth),
) -> DiscoveryPoolOut:
    _materialize(session)
    return get_discovery_pool(
        session,
        _viewer(auth),
        mode="recommended",
        unanswered=unanswered,
        year=year,
        tag=tag,
        published_after=_aware_filter(published_after),
        published_before=_aware_filter(published_before),
        on_this_day=True,
        as_of=as_of,
        exclude_ids=exclude_ids,
        seed=seed,
        limit=limit,
        offset=offset,
    )


@router.get("/tags", response_model=TagListOut, summary="公开原声使用中的主题标签")
def list_public_tags(session: Session = Depends(get_db)) -> TagListOut:
    _materialize(session)
    return public_tags(session)


@router.get("/rules", response_model=DiscoveryRulesOut, summary="推荐规则与当前权重")
def rules(session: Session = Depends(get_db)) -> DiscoveryRulesOut:
    return discovery_rules(session)


@router.get(
    "/preferences",
    response_model=TopicPreferencesOut,
    summary="当前用户选择的主题偏好",
)
def my_topic_preferences(
    auth: AuthContext = Depends(get_current_auth),
    session: Session = Depends(get_db),
) -> TopicPreferencesOut:
    return TopicPreferencesOut(tags=get_user_topic_preferences(session, auth.user.id))


@router.put(
    "/preferences",
    response_model=TopicPreferencesOut,
    summary="设置主题偏好（只影响公开候选的排序分数）",
)
def update_my_topic_preferences(
    data: TopicPreferencesRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> TopicPreferencesOut:
    enforce_rate_limit(request, "pool:preferences", str(auth.user.id), *WRITE_LIMIT)
    return set_user_topic_preferences(session, auth.user, data.tags)


@router.post(
    "/views",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="记录当前登录用户公开浏览的原声（用于近期浏览去重）",
)
def mark_origin_view(
    data: OriginViewRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> None:
    enforce_rate_limit(request, "pool:views", str(auth.user.id), *WRITE_LIMIT)
    record_origin_view(session, auth.user, data.origin_id)


@router.delete(
    "/views",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="清除当前登录用户的近期公开浏览记录",
)
def forget_origin_views(
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> None:
    enforce_rate_limit(request, "pool:views", str(auth.user.id), *WRITE_LIMIT)
    clear_origin_views(session, auth.user)


@admin_router.put(
    "/weights",
    response_model=DiscoveryRulesOut,
    summary="管理员配置推荐权重（六项之和必须为 100）",
)
def put_discovery_weights(
    data: DiscoveryWeights,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> DiscoveryRulesOut:
    enforce_rate_limit(request, "pool:weights", str(auth.user.id), *WRITE_LIMIT)
    return update_discovery_weights(session, auth.user, data)
