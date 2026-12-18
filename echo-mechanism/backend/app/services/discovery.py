"""回声池：先做统一权限过滤，再筛选、去重和计算透明推荐分数。"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.discovery import (
    DEFAULT_DISCOVERY_WEIGHTS,
    DISCOVERY_ALGORITHM_VERSION,
    HISTORY_DISTANCE_YEARS,
    LONG_UNDISCOVERED_DAYS,
    MAX_EXCLUDE_IDS,
    MAX_POOL_LIMIT,
    MAX_TOPIC_PREFERENCES,
    RECENT_VIEW_WINDOW_HOURS,
    WEIGHT_DESCRIPTIONS,
    WEIGHT_FIELDS,
    WEIGHT_LABELS,
)
from app.db.enums import (
    AuthorizationStatus,
    LifecycleStatus,
    ModerationStatus,
    Visibility,
)
from app.db.models import (
    DiscoverySettings,
    Origin,
    OriginView,
    Tag,
    User,
    UserTopicPreference,
    utc_now,
)
from app.schemas.pool import (
    DiscoveryPoolOut,
    DiscoveryRulesOut,
    DiscoveryWeights,
    PoolOriginOut,
    PoolRecommendationOut,
    TagCountOut,
    TagListOut,
    TopicPreferencesOut,
    WeightRuleOut,
)
from app.services.access import (
    ensure_utc,
    publicly_visible_origin,
    visible_echoes_for_origin,
)
from app.services.audit import log_audit
from app.services.moderation import ensure_admin
from app.services.presenters import origin_summary
from app.services.tags import (
    normalize_tag_name,
    normalize_tag_names,
    origin_tags_map,
    public_tag_counts,
)


@dataclass
class _Candidate:
    origin: Origin
    tags: list[str]
    public_echo_count: int
    anniversary: bool
    recommendation: PoolRecommendationOut | None = None


def _weight_values(weights: DiscoveryWeights) -> dict[str, int]:
    return weights.as_dict()


def get_discovery_weights(session: Session) -> DiscoveryWeights:
    row = session.get(DiscoverySettings, 1)
    if row is None:
        return DiscoveryWeights(**DEFAULT_DISCOVERY_WEIGHTS)
    return DiscoveryWeights(
        **{field: int(getattr(row, field)) for field in WEIGHT_FIELDS}
    )


def _get_or_create_settings(session: Session) -> DiscoverySettings:
    row = session.get(DiscoverySettings, 1)
    if row is None:
        row = DiscoverySettings(id=1, **DEFAULT_DISCOVERY_WEIGHTS)
        session.add(row)
        session.flush()
    return row


def update_discovery_weights(
    session: Session, admin: User, weights: DiscoveryWeights
) -> DiscoveryRulesOut:
    ensure_admin(admin)
    row = _get_or_create_settings(session)
    old = {field: int(getattr(row, field)) for field in WEIGHT_FIELDS}
    new = _weight_values(weights)
    if old != new:
        for field, value in new.items():
            setattr(row, field, value)
        row.updated_at = utc_now()
        row.updated_by_user_id = admin.id
        log_audit(
            session,
            actor_user_id=admin.id,
            action="discovery.weights_updated",
            resource_type="discovery_settings",
            details={
                "from": ",".join(f"{key}={old[key]}" for key in WEIGHT_FIELDS),
                "to": ",".join(f"{key}={new[key]}" for key in WEIGHT_FIELDS),
            },
        )
        session.commit()
    return discovery_rules(session)


def discovery_rules(session: Session) -> DiscoveryRulesOut:
    weights = get_discovery_weights(session)
    default = DiscoveryWeights(**DEFAULT_DISCOVERY_WEIGHTS)
    return DiscoveryRulesOut(
        version=DISCOVERY_ALGORITHM_VERSION,
        weights=weights,
        default_weights=default,
        recent_view_window_hours=RECENT_VIEW_WINDOW_HOURS,
        long_undiscovered_days=LONG_UNDISCOVERED_DAYS,
        history_distance_years=HISTORY_DISTANCE_YEARS,
        max_topic_preferences=MAX_TOPIC_PREFERENCES,
        components=[
            WeightRuleOut(
                key=field,
                label=WEIGHT_LABELS[field],
                weight=getattr(weights, field),
                default_weight=DEFAULT_DISCOVERY_WEIGHTS[field],
                description=WEIGHT_DESCRIPTIONS[field],
            )
            for field in WEIGHT_FIELDS
        ],
        steps=[
            (
                "第一步 · 权限过滤：只保留 active、public、审核通过、存在有效公开授权且已到计划公开时间、"
                "实际授权未过期的原声。私有、指定成员、未授权、未审核、未到期、已撤回或归档的内容"
                "在计算任何分数之前就被排除。"
            ),
            "第二步 · 筛选：在权限过滤后的集合中，再按是否尚无公开回声、历史年份、标签、实际公开时间范围或历史上的今天筛选。",
            "第三步 · 近期浏览去重：排除调用者传入的 recent id，以及登录用户最近 72 小时的服务端浏览记录；匿名访客的近期浏览保存在浏览器本地。",
            "第四步 · 打分：六个 0–1 分量分别乘以当前权重，得到 0–100 的透明分数；权重之和必须为 100。",
            "第五步 · 排序分页：推荐按分数降序、同分用带日期的 seed 稳定伪随机顺序；随机发现用 seed 直接伪随机；最新/最早公开按实际公开时间。",
        ],
        notes=[
            "不使用外部 AI 服务，不依赖向量数据库、大模型或第三方推荐服务。",
            "不使用点赞数、收藏数、评论数或人气排行；尚无公开回声只表示没有当前公开可见回声，不代表内容价值更高。",
            "“长时间未被发现”在本阶段按实际公开以来的天数计分，没有独立曝光/点击埋点，也不使用浏览总量。",
            "参照日期按登录用户时区（未登录默认 Asia/Shanghai）确定；接口可用 as_of 指定日期以便复现。",
            "只有历史时间精确到日、月日与参照日期相同且年份早于参照年份的原声才属于“历史上的今天”并得纪念分。",
            "候选为空时返回空列表和正常 200，绝不降低权限、审核或时间条件来填充结果。",
            "匿名访客的近期浏览去重依赖浏览器本地记录；登录用户另有服务端 72 小时记录，可主动清除。",
        ],
    )


def public_candidate_origins(
    session: Session, now: datetime | None = None
) -> list[Origin]:
    """唯一的候选入口：先执行统一权限判断，之后才允许任何筛选或打分。"""

    now = now or utc_now()
    rows = session.scalars(
        select(Origin).where(
            Origin.lifecycle_status == LifecycleStatus.ACTIVE.value,
            Origin.visibility == Visibility.PUBLIC.value,
            Origin.moderation_status == ModerationStatus.APPROVED.value,
            Origin.authorization_status == AuthorizationStatus.GRANTED.value,
        )
    ).all()
    return [origin for origin in rows if publicly_visible_origin(session, origin, now)]


def _is_anniversary(origin: Origin, reference_date: date) -> bool:
    return (
        origin.content_time_precision == "day"
        and origin.content_created_year is not None
        and origin.content_created_year < reference_date.year
        and origin.content_created_month == reference_date.month
        and origin.content_created_day == reference_date.day
    )


def _reference_date(viewer: User | None, as_of: date | None, now: datetime) -> date:
    if as_of is not None:
        return as_of
    timezone_name = viewer.timezone if viewer is not None else "Asia/Shanghai"
    try:
        return now.astimezone(ZoneInfo(timezone_name)).date()
    except (ZoneInfoNotFoundError, ValueError):
        return now.astimezone(ZoneInfo("Asia/Shanghai")).date()


def _random_value(seed: str, origin_id: uuid.UUID) -> float:
    digest = hashlib.sha256(f"{seed}:{origin_id}".encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64


def _published_at(origin: Origin) -> datetime:
    return ensure_utc(origin.published_at or origin.publish_at or origin.created_at)


def get_user_topic_preferences(session: Session, user_id: uuid.UUID) -> list[str]:
    return list(
        session.scalars(
            select(Tag.name)
            .join(UserTopicPreference, UserTopicPreference.tag_id == Tag.id)
            .where(UserTopicPreference.user_id == user_id)
            .order_by(Tag.name)
        )
    )


def set_user_topic_preferences(
    session: Session, user: User, tag_names: list[str]
) -> TopicPreferencesOut:
    names = normalize_tag_names(tag_names, max_count=MAX_TOPIC_PREFERENCES)
    if names:
        # 只能选择当前公开候选使用的标签。仅检查 Tag 表会泄露私有/未来/已撤权内容
        # 曾经或正在使用的标签（Tag 行在内容不再公开后仍保留）。
        public_names = {item.name for item in public_tags(session).items}
        missing = [name for name in names if name not in public_names]
        if missing:
            raise HTTPException(
                status_code=422,
                detail=f"这些标签还不存在：{'、'.join(missing)}（只能选择已公开原声使用的标签）。",
            )
    session.execute(
        delete(UserTopicPreference).where(UserTopicPreference.user_id == user.id)
    )
    for name in names:
        tag = session.scalar(select(Tag).where(Tag.name == name))
        if tag is not None:
            session.add(UserTopicPreference(user_id=user.id, tag_id=tag.id))
    session.flush()
    log_audit(
        session,
        actor_user_id=user.id,
        action="discovery.preferences_updated",
        resource_type="user",
        resource_id=user.id,
        details={"count": len(names)},
    )
    session.commit()
    return TopicPreferencesOut(tags=sorted(names))


def public_tags(session: Session, now: datetime | None = None) -> TagListOut:
    now = now or utc_now()
    origins = public_candidate_origins(session, now)
    counts = public_tag_counts(session, [origin.id for origin in origins])
    items = [TagCountOut(name=name, count=count) for name, count in counts]
    return TagListOut(items=items, total=len(items))


def recent_viewed_origin_ids(
    session: Session, user_id: uuid.UUID, now: datetime
) -> set[uuid.UUID]:
    cutoff = now - timedelta(hours=RECENT_VIEW_WINDOW_HOURS)
    rows = session.scalars(
        select(OriginView).where(OriginView.user_id == user_id)
    ).all()
    return {row.origin_id for row in rows if ensure_utc(row.viewed_at) > cutoff}


def record_origin_view(session: Session, user: User, origin_id: uuid.UUID) -> None:
    now = utc_now()
    origin = session.get(Origin, origin_id)
    if origin is None or not publicly_visible_origin(session, origin, now):
        raise HTTPException(status_code=404, detail="没有找到这段公开原声。")
    row = session.get(OriginView, (user.id, origin_id))
    if row is None:
        session.add(OriginView(user_id=user.id, origin_id=origin_id, viewed_at=now))
    else:
        row.viewed_at = now
    session.commit()


def clear_origin_views(session: Session, user: User) -> None:
    session.execute(delete(OriginView).where(OriginView.user_id == user.id))
    session.commit()


def _compute_recommendation(
    candidate: _Candidate,
    weights: DiscoveryWeights,
    *,
    reference_date: date,
    now: datetime,
    seed: str,
    preferred_tags: set[str],
) -> PoolRecommendationOut:
    origin = candidate.origin
    weight_values = _weight_values(weights)

    historical = 0.0
    historical_years = 0
    if (
        origin.content_created_year is not None
        and origin.content_created_year < reference_date.year
    ):
        historical_years = reference_date.year - origin.content_created_year
        historical = min(historical_years / HISTORY_DISTANCE_YEARS, 1.0)

    matched_topics = len(set(candidate.tags) & preferred_tags)
    topic = 0.0
    if preferred_tags and matched_topics:
        topic = min(matched_topics / min(len(preferred_tags), 3), 1.0)

    published_days = max(
        0.0,
        (now - _published_at(origin)).total_seconds() / 86400.0,
    )
    long_undiscovered = min(published_days / LONG_UNDISCOVERED_DAYS, 1.0)

    components = {
        "unanswered": 1.0 if candidate.public_echo_count == 0 else 0.0,
        "historical_distance": round(historical, 4),
        "topic_preference": round(topic, 4),
        "long_undiscovered": round(long_undiscovered, 4),
        "anniversary": 1.0 if candidate.anniversary else 0.0,
        "random_exploration": round(_random_value(seed, origin.id), 4),
    }
    weighted = {
        field: round(components[field] * weight_values[field], 2)
        for field in WEIGHT_FIELDS
    }
    score = round(sum(weighted.values()), 2)

    reason_candidates: list[tuple[float, str]] = []
    if components["unanswered"]:
        reason_candidates.append((weighted["unanswered"], "尚未收到公开回声"))
    if components["historical_distance"]:
        reason_candidates.append(
            (weighted["historical_distance"], f"历史时间距今约 {historical_years} 年")
        )
    if components["topic_preference"]:
        reason_candidates.append(
            (weighted["topic_preference"], f"命中 {matched_topics} 个主题偏好标签")
        )
    if components["long_undiscovered"]:
        reason_candidates.append(
            (
                weighted["long_undiscovered"],
                f"已公开约 {int(published_days)} 天，仍待被发现",
            )
        )
    if components["anniversary"]:
        reason_candidates.append((weighted["anniversary"], "今天是历史日期的纪念日"))
    if not reason_candidates:
        reason_candidates.append((weighted["random_exploration"], "随机探索"))
    reasons = [text for _points, text in sorted(reason_candidates, reverse=True)[:3]]
    return PoolRecommendationOut(
        score=score,
        components=components,
        weighted=weighted,
        reasons=reasons,
    )


def get_discovery_pool(
    session: Session,
    viewer: User | None,
    *,
    mode: str = "recommended",
    unanswered: bool | None = None,
    year: int | None = None,
    tag: str | None = None,
    published_after: datetime | None = None,
    published_before: datetime | None = None,
    on_this_day: bool = False,
    as_of: date | None = None,
    exclude_ids: list[uuid.UUID] | None = None,
    seed: str | None = None,
    limit: int = 9,
    offset: int = 0,
) -> DiscoveryPoolOut:
    if mode not in {"recommended", "random", "latest", "oldest"}:
        raise HTTPException(status_code=422, detail="发现方式不合法。")
    if limit < 1 or limit > MAX_POOL_LIMIT:
        raise HTTPException(status_code=422, detail="每页数量不合法。")
    offset = max(0, offset)
    exclude_requested = set(exclude_ids or [])
    if len(exclude_requested) > MAX_EXCLUDE_IDS:
        raise HTTPException(status_code=422, detail="排除的原声数量过多。")
    after = ensure_utc(published_after) if published_after is not None else None
    before = ensure_utc(published_before) if published_before is not None else None
    now = utc_now()
    reference_date = _reference_date(viewer, as_of, now)
    if tag is not None:
        try:
            query_tag = normalize_tag_name(tag)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from None
    else:
        query_tag = None
    weights = get_discovery_weights(session)
    preferred_tags = (
        set(get_user_topic_preferences(session, viewer.id))
        if viewer is not None
        else set()
    )

    # 权限过滤必须最先发生；其后所有数量与候选都只来自这个已授权集合。
    origins = public_candidate_origins(session, now)
    tags_by_origin = origin_tags_map(session, [origin.id for origin in origins])
    candidates: list[_Candidate] = []
    for origin in origins:
        visible_echoes = visible_echoes_for_origin(session, origin, None, now)
        candidate = _Candidate(
            origin=origin,
            tags=tags_by_origin.get(origin.id, []),
            public_echo_count=len(visible_echoes),
            anniversary=_is_anniversary(origin, reference_date),
        )
        if unanswered is not None and (candidate.public_echo_count == 0) != unanswered:
            continue
        if year is not None and origin.content_created_year != year:
            continue
        if query_tag is not None and query_tag not in candidate.tags:
            continue
        published = ensure_utc(origin.published_at) if origin.published_at else None
        if after is not None and (published is None or published < after):
            continue
        if before is not None and (published is None or published > before):
            continue
        if on_this_day and not candidate.anniversary:
            continue
        candidates.append(candidate)

    filtered_total = len(candidates)
    excluded = set(exclude_requested)
    if viewer is not None:
        excluded |= recent_viewed_origin_ids(session, viewer.id, now)
    before_dedup = len(candidates)
    candidates = [
        candidate for candidate in candidates if candidate.origin.id not in excluded
    ]
    excluded_recent = before_dedup - len(candidates)

    if not seed or not seed.strip():
        if mode == "random":
            seed = secrets.token_hex(8)
        else:
            viewer_key = str(viewer.id) if viewer is not None else "guest"
            seed = hashlib.sha256(
                f"{reference_date.isoformat()}:{viewer_key}:{mode}".encode()
            ).hexdigest()[:16]

    if mode == "recommended":
        for candidate in candidates:
            candidate.recommendation = _compute_recommendation(
                candidate,
                weights,
                reference_date=reference_date,
                now=now,
                seed=seed,
                preferred_tags=preferred_tags,
            )
        candidates.sort(
            key=lambda candidate: (
                -candidate.recommendation.score
                if candidate.recommendation is not None
                else 0.0,
                -_random_value(seed, candidate.origin.id),
                str(candidate.origin.id),
            )
        )
    elif mode == "random":
        candidates.sort(
            key=lambda candidate: (
                -_random_value(seed, candidate.origin.id),
                str(candidate.origin.id),
            )
        )
    elif mode == "latest":
        candidates.sort(
            key=lambda candidate: (
                _published_at(candidate.origin),
                str(candidate.origin.id),
            ),
            reverse=True,
        )
    else:
        candidates.sort(
            key=lambda candidate: (
                _published_at(candidate.origin),
                str(candidate.origin.id),
            )
        )

    page = candidates[offset : offset + limit]
    items: list[PoolOriginOut] = []
    for candidate in page:
        summary = origin_summary(session, candidate.origin, viewer, now=now)
        items.append(
            PoolOriginOut(
                **summary.model_dump(),
                is_anniversary=candidate.anniversary,
                recommendation=(
                    candidate.recommendation if mode == "recommended" else None
                ),
            )
        )
    return DiscoveryPoolOut(
        items=items,
        total=len(candidates),
        limit=limit,
        offset=offset,
        mode=mode,
        seed=seed,
        generated_at=now,
        reference_date=reference_date,
        weights=weights,
        filtered_total=filtered_total,
        excluded_recent=excluded_recent,
    )
