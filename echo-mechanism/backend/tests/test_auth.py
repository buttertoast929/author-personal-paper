"""注册、登录、会话、CSRF 与个人资料测试。"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import User, UserSession
from tests.api_helpers import (
    PASSWORD,
    assert_csrf_rejected,
    login_account,
    register_account,
)


def test_register_login_logout_and_password_hashes(
    client: TestClient, session: Session
) -> None:
    first = register_account(client, "Admin")
    assert first.user["role"] == "admin"
    assert first.user["email"] == "admin@example.test"
    assert len(first.csrf) >= 32
    assert first.cookie not in {first.csrf}
    assert first.user["created_at"].endswith("Z")

    stored = session.get(User, uuid.UUID(first.user["id"]))
    assert stored is not None
    assert stored.password_hash.startswith("$argon2id$")
    assert PASSWORD not in stored.password_hash
    session_record = session.scalar(
        select(UserSession).where(UserSession.user_id == stored.id)
    )
    assert session_record is not None
    assert session_record.token_hash != first.cookie
    assert len(session_record.token_hash) == 64

    second = register_account(client, "Reader")
    assert second.user["role"] == "user"
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "ADMIN@example.test", "password": PASSWORD},
    )
    assert login.status_code == 200
    cookie_header = login.headers["set-cookie"].lower()
    assert "httponly" in cookie_header
    assert "samesite=lax" in cookie_header
    client.cookies.clear()

    logged = login_account(client, "admin@example.test")
    assert logged.user["id"] == first.user["id"]
    me = logged.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["username"] == "user_admin"

    assert logged.post("/api/v1/auth/logout").status_code == 204
    replay = logged.get("/api/v1/auth/me")
    assert replay.status_code == 401


def test_wrong_password_and_unknown_account_return_same_error(
    client: TestClient,
) -> None:
    register_account(client, "Owner")
    for payload in (
        {"email": "owner@example.test", "password": "WrongPassword123"},
        {"email": "nobody@example.test", "password": PASSWORD},
    ):
        response = client.post("/api/v1/auth/login", json=payload)
        assert response.status_code == 401
        assert response.json()["detail"] == "邮箱或密码不正确。"
        assert response.cookies.get("echo_session") is None
        client.cookies.clear()


def test_duplicate_registration_and_weak_password_are_rejected(
    client: TestClient,
) -> None:
    user = register_account(client, "Unique")
    duplicate = client.post(
        "/api/v1/auth/register",
        json={
            "email": "unique@example.test",
            "username": "another_name",
            "display_name": "重复邮箱",
            "password": PASSWORD,
        },
    )
    assert duplicate.status_code == 409
    weak = client.post(
        "/api/v1/auth/register",
        json={
            "email": "weak@example.test",
            "username": "weak_user",
            "display_name": "弱密码",
            "password": "12345678",
        },
    )
    assert weak.status_code == 422
    assert user.user["email"] == "unique@example.test"


def test_profile_requires_csrf_and_updates_only_self(client: TestClient) -> None:
    user = register_account(client, "Profile")
    assert_csrf_rejected(
        user,
        "PATCH",
        "/api/v1/users/me",
        json={"display_name": "不应生效"},
    )
    updated = user.patch(
        "/api/v1/users/me",
        json={
            "display_name": "新的虚构名字",
            "bio": "虚构简介",
            "timezone": "Asia/Tokyo",
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["display_name"] == "新的虚构名字"
    assert updated.json()["timezone"] == "Asia/Tokyo"
    invalid = user.patch("/api/v1/users/me", json={"timezone": "Not/AZone"})
    assert invalid.status_code == 422


def test_login_rate_limit_returns_429(client: TestClient) -> None:
    register_account(client, "Limited")
    statuses = []
    for _ in range(9):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "limited@example.test", "password": "WrongPassword123"},
        )
        statuses.append(response.status_code)
        client.cookies.clear()
    assert statuses[:8] == [401] * 8
    assert statuses[8] == 429


def test_registration_rate_limit_returns_429(client: TestClient) -> None:
    for index in range(5):
        register_account(client, f"Limited{index}")
    blocked = client.post(
        "/api/v1/auth/register",
        json={
            "email": "blocked@example.test",
            "username": "blocked_user",
            "display_name": "太频繁",
            "password": PASSWORD,
        },
    )
    assert blocked.status_code == 429
