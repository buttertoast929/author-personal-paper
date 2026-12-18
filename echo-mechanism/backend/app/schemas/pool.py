"""回声池、推荐解释、标签筛选与主题偏好模型。"""

from __future__ import annotations

import uuid
from datetime import date

from pydantic import Field, model_validator

from app.core.discovery import WEIGHT_FIELDS
from app.schemas.common import ApiModel, UtcDatetime
from app.schemas.origin import OriginSummaryOut


class DiscoveryWeights(ApiModel):
    unanswered: int = Field(ge=0, le=100)
    historical_distance: int = Field(ge=0, le=100)
    topic_preference: int = Field(ge=0, le=100)
    long_undiscovered: int = Field(ge=0, le=100)
    anniversary: int = Field(ge=0, le=100)
    random_exploration: int = Field(ge=0, le=100)

    @model_validator(mode="after")
    def weights_sum_to_100(self) -> DiscoveryWeights:
        total = sum(getattr(self, field) for field in WEIGHT_FIELDS)
        if total != 100:
            raise ValueError("六项推荐权重之和必须为 100。")
        return self

    def as_dict(self) -> dict[str, int]:
        return {field: int(getattr(self, field)) for field in WEIGHT_FIELDS}


class WeightRuleOut(ApiModel):
    key: str
    label: str
    weight: int
    default_weight: int
    description: str


class DiscoveryRulesOut(ApiModel):
    version: str
    weights: DiscoveryWeights
    default_weights: DiscoveryWeights
    recent_view_window_hours: int
    long_undiscovered_days: int
    history_distance_years: int
    max_topic_preferences: int
    components: list[WeightRuleOut]
    steps: list[str]
    notes: list[str]


class PoolRecommendationOut(ApiModel):
    score: float
    components: dict[str, float]
    weighted: dict[str, float]
    reasons: list[str]


class PoolOriginOut(OriginSummaryOut):
    is_anniversary: bool = False
    recommendation: PoolRecommendationOut | None = None


class DiscoveryPoolOut(ApiModel):
    items: list[PoolOriginOut]
    total: int
    limit: int
    offset: int
    mode: str
    seed: str
    generated_at: UtcDatetime
    reference_date: date
    weights: DiscoveryWeights
    filtered_total: int
    excluded_recent: int


class TagCountOut(ApiModel):
    name: str
    count: int


class TagListOut(ApiModel):
    items: list[TagCountOut]
    total: int


class TopicPreferencesRequest(ApiModel):
    tags: list[str] = Field(default_factory=list)


class TopicPreferencesOut(ApiModel):
    tags: list[str]


class OriginViewRequest(ApiModel):
    origin_id: uuid.UUID
