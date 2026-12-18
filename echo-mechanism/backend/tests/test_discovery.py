"""阶段 3 回声池：权限先行、筛选、历史今天、去重、权重与推荐解释。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditLog, Origin, OriginView
from app.services.discovery import _random_value
from tests.api_helpers import (
    assert_csrf_rejected,
    create_echo,
    create_origin,
    decide_echo,
    grant_public,
    moderate_origin,
    register_account,
)

WEIGHT_KEYS = (
    "unanswered",
    "historical_distance",
    "topic_preference",
    "long_undiscovered",
    "anniversary",
    "random_exploration",
)
DEFAULT_WEIGHTS = {
    "unanswered": 30,
    "historical_distance": 20,
    "topic_preference": 15,
    "long_undiscovered": 15,
    "anniversary": 10,
    "random_exploration": 10,
}


def _weights(**overrides: int) -> dict[str, int]:
    result = {key: 0 for key in WEIGHT_KEYS}
    result.update(overrides)
    return result


def _publish(owner, admin, **extra):
    origin = create_origin(owner, visibility="public", **extra)
    grant_public(owner, origin["id"])
    return moderate_origin(admin, origin["id"])


def _set_all_weights(admin, **values: int) -> None:
    response = admin.put(
        "/api/v1/admin/discovery/weights",
        json=_weights(**values),
    )
    assert response.status_code == 200, response.text


def test_pool_permission_filter_rules_and_empty_state(client: TestClient) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    member = register_account(client, "Member")

    visible = _publish(owner, admin, title="唯一可见公开原声", tag_names=["公开标签"])
    pending = create_origin(
        owner, visibility="public", title="未审核原声标题", tag_names=["隐藏标签"]
    )
    grant_public(owner, pending["id"])
    no_auth = create_origin(owner, visibility="public", title="未授权原声标题")
    moderate_origin(admin, no_auth["id"])
    private = create_origin(owner, visibility="private", title="私有原声标题")
    grant_public(owner, private["id"])
    moderate_origin(admin, private["id"])
    future = create_origin(
        owner,
        visibility="public",
        title="未来时间胶囊原声",
        publish_at=(datetime.now(UTC) + timedelta(days=2)).isoformat(),
    )
    grant_public(owner, future["id"])
    moderate_origin(admin, future["id"])
    selected = create_origin(
        owner,
        visibility="selected",
        title="指定成员原声",
        member_identifiers=["user_member"],
    )
    moderate_origin(admin, selected["id"])
    archived = _publish(owner, admin, title="归档原声")
    assert owner.post(f"/api/v1/origins/{archived['id']}/archive").status_code == 200
    # 已通过审核但尚未到期的公开回声仍属于时间胶囊，对匿名访客不可见，
    # 也不能让原声失去“尚无公开回声”的推荐分量。
    future_echo = create_echo(
        owner,
        visible["id"],
        body="未来才公开的胶囊回声正文",
        visibility="public",
        publish_at=(datetime.now(UTC) + timedelta(days=3)).isoformat(),
    )
    decide_echo(admin, future_echo["id"])

    rules = client.get("/api/v1/pool/rules")
    assert rules.status_code == 200
    payload = rules.json()
    assert payload["weights"] == DEFAULT_WEIGHTS
    assert payload["default_weights"] == DEFAULT_WEIGHTS
    assert payload["recent_view_window_hours"] == 72
    assert len(payload["components"]) == 6
    assert payload["components"][0]["key"] == "unanswered"
    assert "权限过滤" in payload["steps"][0]
    assert any("AI" in note for note in payload["notes"])
    assert any("向量数据库" in note for note in payload["notes"])
    assert any("点赞" in note for note in payload["notes"])

    pool = client.get("/api/v1/pool", params={"as_of": "2026-12-18"})
    assert pool.status_code == 200
    payload = pool.json()
    assert payload["total"] == 1
    assert payload["filtered_total"] == 1
    assert payload["items"][0]["id"] == visible["id"]
    assert member.get("/api/v1/pool").json()["total"] == 1
    assert payload["items"][0]["tags"] == ["公开标签"]
    assert payload["items"][0]["echo_count"] == 0
    assert payload["items"][0]["recommendation"]["components"]["unanswered"] == 1.0
    assert "未来才公开的胶囊回声正文" not in pool.text
    assert payload["items"][0]["recommendation"] is not None
    for hidden in (pending, no_auth, private, future, selected, archived):
        assert hidden["id"] not in pool.text
    for hidden_title in (
        "未审核原声标题",
        "未授权原声标题",
        "私有原声标题",
        "未来时间胶囊原声",
        "指定成员原声",
    ):
        assert hidden_title not in pool.text

    tags = client.get("/api/v1/pool/tags")
    assert tags.status_code == 200
    assert tags.json() == {"items": [{"name": "公开标签", "count": 1}], "total": 1}

    # 撤回后没有候选：正常 200 空状态，不降低任何权限来填充。
    revoked = owner.post(
        f"/api/v1/origins/{visible['id']}/authorizations/revoke",
        json={"scope": "public_display"},
    )
    assert revoked.status_code == 200
    empty = client.get("/api/v1/pool", params={"unanswered": "true"})
    assert empty.status_code == 200
    assert empty.json()["items"] == []
    assert empty.json()["total"] == 0
    assert empty.json()["weights"] == DEFAULT_WEIGHTS
    assert client.get("/api/v1/pool/tags").json()["items"] == []


def test_pool_filters_by_tag_year_published_time_and_sort(
    client: TestClient, session: Session
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    first = _publish(
        owner,
        admin,
        title="一九九八年的旧信",
        body="一段虚构的旧信正文。",
        content_time_precision="day",
        content_created_year=1998,
        content_created_month=12,
        content_created_day=18,
        tag_names=["旧信", "记忆"],
    )
    second = _publish(
        owner,
        admin,
        title="二零一零年的记忆",
        content_time_precision="year",
        content_created_year=2010,
        tag_names=["记忆"],
    )
    third = _publish(
        owner,
        admin,
        title="二零二四年的新声",
        content_time_precision="year",
        content_created_year=2024,
        tag_names=["新声"],
    )
    for origin_data, when in (
        (first, datetime(2025, 1, 1, tzinfo=UTC)),
        (second, datetime(2025, 6, 1, tzinfo=UTC)),
        (third, datetime(2026, 1, 1, tzinfo=UTC)),
    ):
        row = session.get(Origin, uuid.UUID(origin_data["id"]))
        assert row is not None
        row.published_at = when
    session.commit()

    def ids(**params):
        response = client.get("/api/v1/pool", params=params)
        assert response.status_code == 200, response.text
        return [item["id"] for item in response.json()["items"]]

    assert ids(tag="旧信") == [first["id"]]
    assert ids(tag="#旧信") == [first["id"]]
    assert ids(year=2010) == [second["id"]]
    assert ids(tag="记忆", year=2010) == [second["id"]]
    assert set(ids(published_after="2025-05-01T00:00:00Z")) == {
        second["id"],
        third["id"],
    }
    assert ids(published_before="2025-02-01T00:00:00Z") == [first["id"]]
    assert ids(mode="latest") == [third["id"], second["id"], first["id"]]
    assert ids(mode="oldest") == [first["id"], second["id"], third["id"]]
    naive = client.get(
        "/api/v1/pool", params={"published_after": "2025-01-01T00:00:00"}
    )
    assert naive.status_code == 422

    seeded_one = client.get("/api/v1/pool", params={"mode": "random", "seed": "seed-a"})
    seeded_two = client.get("/api/v1/pool", params={"mode": "random", "seed": "seed-a"})
    assert seeded_one.status_code == 200
    assert [item["id"] for item in seeded_one.json()["items"]] == [
        item["id"] for item in seeded_two.json()["items"]
    ]
    assert seeded_one.json()["seed"] == "seed-a"
    assert all(item["recommendation"] is None for item in seeded_one.json()["items"])
    no_seed = client.get("/api/v1/pool", params={"mode": "random"})
    assert len(no_seed.json()["seed"]) == 16

    counts = client.get("/api/v1/pool/tags").json()["items"]
    by_name = {item["name"]: item["count"] for item in counts}
    assert by_name == {"记忆": 2, "新声": 1, "旧信": 1}


def test_on_this_day_requires_exact_day_and_past_year(client: TestClient) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    past = _publish(
        owner,
        admin,
        title="往年今日一",
        content_time_precision="day",
        content_created_year=2020,
        content_created_month=12,
        content_created_day=18,
    )
    recent_past = _publish(
        owner,
        admin,
        title="往年今日二",
        content_time_precision="day",
        content_created_year=2024,
        content_created_month=12,
        content_created_day=18,
    )
    tomorrow = _publish(
        owner,
        admin,
        title="往年明日",
        content_time_precision="day",
        content_created_year=2024,
        content_created_month=12,
        content_created_day=19,
    )
    year_only = _publish(
        owner,
        admin,
        title="只有年份",
        content_time_precision="year",
        content_created_year=2024,
    )
    month_only = _publish(
        owner,
        admin,
        title="只有年月",
        content_time_precision="month",
        content_created_year=2024,
        content_created_month=12,
    )
    this_year = _publish(
        owner,
        admin,
        title="今年今日不算历史",
        content_time_precision="day",
        content_created_year=2026,
        content_created_month=12,
        content_created_day=18,
    )
    hidden = create_origin(
        owner,
        visibility="public",
        title="未审核的今日原声",
        content_time_precision="day",
        content_created_year=2020,
        content_created_month=12,
        content_created_day=18,
    )

    result = client.get("/api/v1/pool/on-this-day", params={"as_of": "2026-12-18"})
    assert result.status_code == 200
    payload = result.json()
    assert {item["id"] for item in payload["items"]} == {
        past["id"],
        recent_past["id"],
    }
    assert all(item["is_anniversary"] for item in payload["items"])
    assert payload["reference_date"] == "2026-12-18"
    assert hidden["id"] not in result.text
    for excluded in (tomorrow, year_only, month_only, this_year):
        assert excluded["id"] not in result.text

    next_day = client.get("/api/v1/pool/on-this-day", params={"as_of": "2026-12-19"})
    assert next_day.status_code == 200
    assert {item["id"] for item in next_day.json()["items"]} == {tomorrow["id"]}
    assert (
        client.get(
            "/api/v1/pool/on-this-day", params={"as_of": "2026-02-30"}
        ).status_code
        == 422
    )


def test_recent_view_dedup_for_logged_in_and_explicit_exclude(
    client: TestClient, session: Session
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    viewer = register_account(client, "Viewer")
    first = _publish(owner, admin, title="近期浏览甲")
    second = _publish(owner, admin, title="近期浏览乙")
    private = create_origin(owner, visibility="private", title="不能记录浏览的私有原声")

    assert viewer.get("/api/v1/pool").json()["total"] == 2
    assert (
        viewer.post("/api/v1/pool/views", json={"origin_id": first["id"]}).status_code
        == 204
    )
    after_view = viewer.get("/api/v1/pool").json()
    assert after_view["total"] == 1
    assert after_view["filtered_total"] == 2
    assert after_view["excluded_recent"] == 1
    assert [item["id"] for item in after_view["items"]] == [second["id"]]

    # 显式排除（匿名访客从浏览器本地历史传入）也只影响已通过权限过滤的候选。
    excluded = client.get("/api/v1/pool", params=[("exclude_ids", second["id"])])
    assert excluded.status_code == 200
    assert excluded.json()["total"] == 1
    assert excluded.json()["items"][0]["id"] == first["id"]
    everything = client.get(
        "/api/v1/pool",
        params=[("exclude_ids", first["id"]), ("exclude_ids", second["id"])],
    )
    assert everything.status_code == 200
    assert everything.json()["items"] == []
    assert everything.json()["total"] == 0
    assert everything.json()["excluded_recent"] == 2

    assert (
        viewer.post("/api/v1/pool/views", json={"origin_id": private["id"]}).status_code
        == 404
    )
    assert (
        viewer.post(
            "/api/v1/pool/views", json={"origin_id": first["id"]}, csrf=False
        ).status_code
        == 403
    )

    # 清除服务端记录后恢复；把记录改到 72 小时之前也会自动失效。
    assert viewer.delete("/api/v1/pool/views").status_code == 204
    assert viewer.get("/api/v1/pool").json()["total"] == 2
    assert (
        viewer.post("/api/v1/pool/views", json={"origin_id": first["id"]}).status_code
        == 204
    )
    view = session.scalar(
        select(OriginView).where(OriginView.user_id == uuid.UUID(viewer.user["id"]))
    )
    assert view is not None
    view.viewed_at = datetime.now(UTC) - timedelta(hours=73)
    session.commit()
    assert viewer.get("/api/v1/pool").json()["total"] == 2

    assert client.get("/api/v1/pool/views").status_code == 405
    assert (
        client.post("/api/v1/pool/views", json={"origin_id": first["id"]}).status_code
        == 401
    )


def test_topic_preferences_only_rank_permission_filtered_candidates(
    client: TestClient,
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    viewer = register_account(client, "Viewer")
    first = _publish(owner, admin, title="主题偏好旧信", tag_names=["旧信"])
    second = _publish(owner, admin, title="主题偏好新声", tag_names=["新声"])

    assert viewer.get("/api/v1/pool/preferences").json()["tags"] == []
    assert_csrf_rejected(
        viewer,
        "PUT",
        "/api/v1/pool/preferences",
        json={"tags": ["旧信"]},
    )
    missing = viewer.put("/api/v1/pool/preferences", json={"tags": ["不存在的标签"]})
    assert missing.status_code == 422
    assert (
        "不存在" in missing.json()["detail"] or "还不存在" in missing.json()["detail"]
    )
    saved = viewer.put("/api/v1/pool/preferences", json={"tags": ["旧信"]})
    assert saved.status_code == 200
    assert saved.json()["tags"] == ["旧信"]
    assert viewer.get("/api/v1/pool/preferences").json()["tags"] == ["旧信"]

    _set_all_weights(admin, topic_preference=100)
    ranked = viewer.get("/api/v1/pool", params={"seed": "topic-test"}).json()
    assert [item["id"] for item in ranked["items"][:1]] == [first["id"]]
    first_rec = ranked["items"][0]["recommendation"]
    assert first_rec["components"]["topic_preference"] == 1
    assert first_rec["score"] == 100
    by_id = {item["id"]: item for item in ranked["items"]}
    assert by_id[second["id"]]["recommendation"]["components"]["topic_preference"] == 0
    assert by_id[second["id"]]["recommendation"]["score"] == 0
    # 设置偏好不会让私密/未公开内容出现在候选。
    assert len(ranked["items"]) == 2

    anonymous = client.get("/api/v1/pool", params={"seed": "topic-test"}).json()
    assert all(
        item["recommendation"]["components"]["topic_preference"] == 0
        for item in anonymous["items"]
    )
    cleared = viewer.put("/api/v1/pool/preferences", json={"tags": []})
    assert cleared.json()["tags"] == []


def test_admin_weights_are_configurable_and_change_order(
    client: TestClient, session: Session
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    no_echo = _publish(owner, admin, title="尚无公开回声")
    with_echo = _publish(owner, admin, title="已有公开回声")
    echo = create_echo(owner, with_echo["id"], body="一条公开回声", visibility="public")
    decide_echo(admin, echo["id"])

    initial = admin.get("/api/v1/pool/rules").json()
    assert initial["weights"] == DEFAULT_WEIGHTS
    invalid = _weights(unanswered=90)
    bad = admin.put("/api/v1/admin/discovery/weights", json=invalid)
    assert bad.status_code == 422
    assert "100" in bad.json()["detail"]
    assert (
        owner.put("/api/v1/admin/discovery/weights", json=DEFAULT_WEIGHTS).status_code
        == 403
    )
    assert_csrf_rejected(
        admin,
        "PUT",
        "/api/v1/admin/discovery/weights",
        json=DEFAULT_WEIGHTS,
    )

    _set_all_weights(admin, unanswered=100)
    ranked = admin.get("/api/v1/pool", params={"seed": "order-test"}).json()
    assert ranked["weights"]["unanswered"] == 100
    assert ranked["items"][0]["id"] == no_echo["id"]
    assert ranked["items"][0]["recommendation"]["score"] == 100
    assert ranked["items"][1]["recommendation"]["score"] == 0
    assert admin.get("/api/v1/pool/rules").json()["weights"]["unanswered"] == 100
    audit = session.scalar(
        select(AuditLog).where(AuditLog.action == "discovery.weights_updated")
    )
    assert audit is not None
    assert "unanswered=100" in str(audit.details)

    # 切换到纯随机探索权重，选择使“已有回声”原声随机分更高的 seed。
    _set_all_weights(admin, random_exploration=100)
    chosen = None
    for index in range(200):
        candidate_seed = f"seed-order-{index}"
        if _random_value(candidate_seed, uuid.UUID(with_echo["id"])) > _random_value(
            candidate_seed, uuid.UUID(no_echo["id"])
        ):
            chosen = candidate_seed
            break
    assert chosen is not None
    random_ranked = admin.get("/api/v1/pool", params={"seed": chosen}).json()
    assert random_ranked["items"][0]["id"] == with_echo["id"]
    assert random_ranked["weights"]["random_exploration"] == 100

    too_many = admin.put(
        "/api/v1/admin/discovery/weights",
        json={**DEFAULT_WEIGHTS, "random_exploration": 101, "anniversary": -1},
    )
    assert too_many.status_code == 422


def test_recommendation_breakdown_is_transparent(
    client: TestClient, session: Session
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    viewer = register_account(client, "Viewer")
    origin = _publish(
        owner,
        admin,
        title="完整的推荐解释样例",
        content_time_precision="day",
        content_created_year=1970,
        content_created_month=12,
        content_created_day=18,
        tag_names=["记忆"],
    )
    row = session.get(Origin, uuid.UUID(origin["id"]))
    assert row is not None
    row.published_at = datetime.now(UTC) - timedelta(days=91)
    session.commit()
    assert (
        viewer.put("/api/v1/pool/preferences", json={"tags": ["记忆"]}).status_code
        == 200
    )

    result = viewer.get(
        "/api/v1/pool", params={"seed": "fixed-seed", "as_of": "2026-12-18"}
    )
    assert result.status_code == 200, result.text
    payload = result.json()
    assert payload["total"] == 1
    item = payload["items"][0]
    assert item["id"] == origin["id"]
    assert item["is_anniversary"] is True
    rec = item["recommendation"]
    assert rec["components"]["unanswered"] == 1.0
    assert rec["components"]["historical_distance"] == 1.0
    assert rec["components"]["topic_preference"] == 1.0
    assert rec["components"]["long_undiscovered"] == 1.0
    assert rec["components"]["anniversary"] == 1.0
    assert rec["components"]["random_exploration"] == round(
        _random_value("fixed-seed", uuid.UUID(origin["id"])), 4
    )
    assert rec["weighted"]["unanswered"] == 30
    assert rec["weighted"]["historical_distance"] == 20
    assert rec["weighted"]["topic_preference"] == 15
    assert rec["weighted"]["long_undiscovered"] == 15
    assert rec["weighted"]["anniversary"] == 10
    assert rec["weighted"]["random_exploration"] == round(
        rec["components"]["random_exploration"] * 10, 2
    )
    assert rec["score"] == round(sum(rec["weighted"].values()), 2)
    assert any("尚未收到公开回声" in reason for reason in rec["reasons"])
    assert any("历史时间距今约 56 年" in reason for reason in rec["reasons"])
    assert len(rec["reasons"]) <= 3


def test_tag_edit_resets_moderation_and_tags_reappear_after_republish(
    client: TestClient,
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    origin = _publish(
        owner,
        admin,
        title="待编辑标签的原声",
        tag_names=[" 旧信 ", "#记忆", "旧信", "NEW"],
    )
    assert set(origin["tags"]) == {"旧信", "记忆", "new"}
    assert len(origin["tags"]) == 3

    edited = owner.patch(
        f"/api/v1/origins/{origin['id']}", json={"tag_names": ["旧信"]}
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["tags"] == ["旧信"]
    assert edited.json()["management"]["moderation_status"] == "pending"
    assert edited.json()["management"]["authorization_status"] == "revoked"
    assert client.get("/api/v1/pool").json()["total"] == 0
    assert client.get("/api/v1/pool/tags").json()["items"] == []

    grant_public(owner, origin["id"])
    moderate_origin(admin, origin["id"])
    filtered = client.get("/api/v1/pool", params={"tag": "旧信"}).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["tags"] == ["旧信"]
    assert client.get("/api/v1/pool", params={"tag": "记忆"}).json()["total"] == 0

    too_many = owner.patch(
        f"/api/v1/origins/{origin['id']}",
        json={"tag_names": [f"标签{i}" for i in range(9)]},
    )
    assert too_many.status_code == 422
