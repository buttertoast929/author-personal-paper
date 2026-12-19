"""通过真实 HTTP 接口驱动测试的虚构用户辅助工具。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi.testclient import TestClient

PASSWORD = "FictionalPass123!"


@dataclass
class ApiUser:
    client: TestClient
    user: dict[str, Any]
    cookie: str
    csrf: str

    def request(self, method: str, path: str, *, csrf: bool = True, **kwargs: Any):
        headers = dict(kwargs.pop("headers", {}))
        headers["Cookie"] = f"echo_session={self.cookie}"
        if csrf and method.upper() not in {"GET", "HEAD", "OPTIONS"}:
            headers.setdefault("X-CSRF-Token", self.csrf)
        return self.client.request(method, path, headers=headers, **kwargs)

    def get(self, path: str, **kwargs: Any):
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any):
        return self.request("POST", path, **kwargs)

    def patch(self, path: str, **kwargs: Any):
        return self.request("PATCH", path, **kwargs)

    def put(self, path: str, **kwargs: Any):
        return self.request("PUT", path, **kwargs)

    def delete(self, path: str, **kwargs: Any):
        return self.request("DELETE", path, **kwargs)


def register_account(
    client: TestClient,
    label: str,
    *,
    password: str = PASSWORD,
    display_name: str | None = None,
) -> ApiUser:
    email = f"{label.lower()}@example.test"
    username = f"user_{label.lower()}"
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "username": username,
            "display_name": display_name or f"虚构用户{label}",
            "password": password,
        },
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    cookie = response.cookies.get("echo_session")
    assert cookie
    client.cookies.clear()
    return ApiUser(
        client=client, user=payload["user"], cookie=cookie, csrf=payload["csrf_token"]
    )


def login_account(
    client: TestClient,
    email: str,
    password: str = PASSWORD,
) -> ApiUser:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    cookie = response.cookies.get("echo_session")
    assert cookie
    client.cookies.clear()
    return ApiUser(
        client=client, user=payload["user"], cookie=cookie, csrf=payload["csrf_token"]
    )


def create_origin(
    owner: ApiUser,
    *,
    title: str = "一段虚构的测试原声",
    body: str = "这是一段仅用于自动化测试的虚构文字，不来自真实人物。",
    visibility: str = "private",
    **extra: Any,
) -> dict[str, Any]:
    response = owner.post(
        "/api/v1/origins",
        json={
            "title": title,
            "body": body,
            "visibility": visibility,
            **extra,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def moderate_origin(
    admin: ApiUser, origin_id: str, decision: str = "approved"
) -> dict[str, Any]:
    response = admin.post(
        f"/api/v1/admin/origins/{origin_id}/moderation",
        json={"decision": decision, "reason": "虚构审核说明"},
    )
    assert response.status_code == 200, response.text
    return response.json()


def grant_public(owner: ApiUser, origin_id: str) -> dict[str, Any]:
    response = owner.post(
        f"/api/v1/origins/{origin_id}/authorizations",
        json={"scope": "public_display", "evidence_ref": "fictional-consent-001"},
    )
    assert response.status_code == 200, response.text
    return response.json()


def publish_origin(
    owner: ApiUser, admin: ApiUser, origin_id: str, *, grant_first: bool = True
) -> dict[str, Any]:
    if grant_first:
        grant_public(owner, origin_id)
    return moderate_origin(admin, origin_id, "approved")


def create_echo(
    author: ApiUser,
    origin_id: str,
    *,
    body: str = "这是一条虚构的测试回声。",
    visibility: str = "private",
    publish_at: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"body": body, "visibility": visibility, **extra}
    if publish_at is not None:
        payload["publish_at"] = publish_at
    response = author.post(f"/api/v1/origins/{origin_id}/echoes", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def decide_echo(
    admin: ApiUser, echo_id: str, decision: str = "approved"
) -> dict[str, Any]:
    response = admin.post(
        f"/api/v1/admin/echoes/{echo_id}/moderation",
        json={"decision": decision, "reason": "虚构审核说明"},
    )
    assert response.status_code == 200, response.text
    return response.json()


def create_invitation(
    owner: ApiUser, resource_type: str, resource_id: str
) -> dict[str, Any]:
    response = owner.post(
        "/api/v1/invitations",
        json={"resource_type": resource_type, "resource_id": resource_id},
    )
    assert response.status_code == 201, response.text
    return response.json()


def accept_invitation(user: ApiUser, code: str) -> dict[str, Any]:
    response = user.post("/api/v1/invitations/accept", json={"code": code})
    assert response.status_code == 200, response.text
    return response.json()


def add_selected_member(
    owner: ApiUser,
    member: ApiUser,
    resource_type: str,
    resource_id: str,
) -> dict[str, Any]:
    invitation = create_invitation(owner, resource_type, resource_id)
    accept_invitation(member, invitation["invite_code"])
    return invitation


def assert_csrf_rejected(user: ApiUser, method: str, path: str, **kwargs: Any) -> None:
    assert user.request(method, path, csrf=False, **kwargs).status_code == 403
    assert (
        user.request(
            method, path, headers={"X-CSRF-Token": "wrong"}, **kwargs
        ).status_code
        == 403
    )
