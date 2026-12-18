"""回声深度、循环、时间精度与归档规则测试。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.echoes import ensure_no_cycle
from tests.api_helpers import (
    create_echo,
    create_origin,
    decide_echo,
    grant_public,
    moderate_origin,
    register_account,
)


def test_nested_echo_depth_is_limited_and_cycle_guard_rejects_ancestor(
    client: TestClient, session: Session
) -> None:
    admin = register_account(client, "Admin")
    origin = create_origin(admin, title="嵌套测试原声", body="虚构的嵌套正文")
    origin_id = origin["id"]

    root = create_echo(admin, origin_id, body="第 0 层")
    assert root["depth"] == 0
    parent_id = root["id"]
    child_id = ""
    for depth in range(1, 21):
        child = create_echo(
            admin, origin_id, body=f"第 {depth} 层", parent_echo_id=parent_id
        )
        assert child["depth"] == depth
        parent_id = child["id"]
        if depth == 1:
            child_id = child["id"]

    too_deep = admin.post(
        f"/api/v1/origins/{origin_id}/echoes",
        json={"body": "第 21 层", "parent_echo_id": parent_id},
    )
    assert too_deep.status_code == 422
    assert "20" in too_deep.json()["detail"]

    # API 不允许传 parent 以外的方式改父节点；额外验证服务层环检测会拦住把祖先挂到后代。
    with pytest.raises(HTTPException) as error:
        ensure_no_cycle(
            session,
            origin_id=uuid.UUID(origin_id),
            echo_id=uuid.UUID(root["id"]),
            parent_echo_id=uuid.UUID(child_id),
        )
    assert error.value.status_code == 422
    assert "循环" in error.value.detail


def test_historical_time_and_timezone_validation(client: TestClient) -> None:
    owner = register_account(client, "Owner")
    invalid_cases = [
        {
            "title": "不存在的日期",
            "body": "虚构正文",
            "content_time_precision": "day",
            "content_created_year": 2024,
            "content_created_month": 2,
            "content_created_day": 30,
        },
        {
            "title": "缺少年份",
            "body": "虚构正文",
            "content_time_precision": "year",
        },
        {
            "title": "未知却填年份",
            "body": "虚构正文",
            "content_time_precision": "unknown",
            "content_created_year": 1998,
        },
        {
            "title": "缺少时区的公开时间",
            "body": "虚构正文",
            "visibility": "public",
            "publish_at": "2026-12-20T08:00:00",
        },
        {"title": " ", "body": "虚构正文"},
    ]
    for payload in invalid_cases:
        response = owner.post("/api/v1/origins", json=payload)
        assert response.status_code == 422, payload
        assert isinstance(response.json()["detail"], str)

    valid = owner.post(
        "/api/v1/origins",
        json={
            "title": "仅知年份的旧信",
            "body": "只记得写于 1998 年的虚构旧信。",
            "source_type": "historical_message",
            "content_time_precision": "year",
            "content_created_year": 1998,
            "digitized_at": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
        },
    )
    assert valid.status_code == 201, valid.text
    assert valid.json()["content_time"] == {
        "precision": "year",
        "year": 1998,
        "month": None,
        "day": None,
    }


def test_archive_stops_public_visibility_and_clears_echo_publication(
    client: TestClient,
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    reader = register_account(client, "Reader")
    origin = create_origin(
        owner, title="将被归档的公开原声", body="虚构公开正文", visibility="public"
    )
    origin_id = origin["id"]
    grant_public(owner, origin_id)
    moderate_origin(admin, origin_id)
    echo = create_echo(
        reader, origin_id, body="归档前留下公开回声", visibility="public"
    )
    decide_echo(admin, echo["id"])
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 200
    assert client.get(f"/api/v1/echoes/{echo['id']}").json()["published_at"] is not None

    archived = owner.post(f"/api/v1/origins/{origin_id}/archive")
    assert archived.status_code == 200, archived.text
    assert archived.json()["management"]["lifecycle_status"] == "archived"
    assert archived.json()["management"]["authorization_status"] == "revoked"
    assert archived.json()["published_at"] is None
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 404
    assert client.get(f"/api/v1/echoes/{echo['id']}").status_code == 404
    assert client.get(f"/api/v1/origins/{origin_id}/echoes").status_code == 404
    assert owner.get(f"/api/v1/origins/{origin_id}").status_code == 200
    assert owner.get(f"/api/v1/echoes/{echo['id']}").json()["published_at"] is None
    locked = owner.patch(f"/api/v1/origins/{origin_id}", json={"title": "归档后修改"})
    assert locked.status_code == 409
    attempt = owner.post(
        f"/api/v1/origins/{origin_id}/echoes",
        json={"body": "归档后不应能回声", "visibility": "public"},
    )
    assert attempt.status_code == 404


def test_private_and_future_echoes_hidden_from_other_users(client: TestClient) -> None:
    admin = register_account(client, "Admin")
    writer = register_account(client, "Writer")
    reader = register_account(client, "Reader")
    origin = create_origin(
        writer, title="公开原声", body="公开虚构正文", visibility="public"
    )
    grant_public(writer, origin["id"])
    moderate_origin(admin, origin["id"])
    private_echo = create_echo(
        writer, origin["id"], body="私有回声正文", visibility="private"
    )
    decide_echo(admin, private_echo["id"])
    assert writer.get(f"/api/v1/echoes/{private_echo['id']}").status_code == 200
    assert reader.get(f"/api/v1/echoes/{private_echo['id']}").status_code == 404
    assert reader.get(f"/api/v1/origins/{origin['id']}/echoes").json()["total"] == 0
    assert client.get("/api/v1/echoes/mine").status_code == 401
