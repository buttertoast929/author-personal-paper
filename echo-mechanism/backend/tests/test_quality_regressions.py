"""质量审计回归：真实前端会发送的 PATCH 请求形态与成员校验边界。"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from tests.api_helpers import (
    add_selected_member,
    create_echo,
    create_origin,
    decide_echo,
    grant_public,
    moderate_origin,
    register_account,
)


def test_concurrent_first_registrations_create_exactly_one_bootstrap_admin(
    test_settings: Settings,
) -> None:
    """两个空库并发注册不能都因为看到 count==0 而成为管理员。"""

    barrier = Barrier(2)

    def register(label: str) -> tuple[int, dict[str, object]]:
        # 每个线程有自己的 app/engine/Session，只有 SQLite 数据库文件共享。
        with TestClient(create_app(test_settings)) as local_client:
            barrier.wait(timeout=10)
            response = local_client.post(
                "/api/v1/auth/register",
                json={
                    "email": f"concurrent-{label}@example.test",
                    "username": f"concurrent_{label}",
                    "display_name": f"并发虚构用户{label}",
                    "password": "FictionalPass123!",
                },
            )
            body = response.json()
            return response.status_code, body if isinstance(body, dict) else {}

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(register, label) for label in ("a", "b")]
        results = [future.result(timeout=30) for future in futures]

    assert all(status == 201 for status, _ in results), results
    roles = sorted(
        str(body["user"]["role"])  # type: ignore[index]
        for _, body in results
        if isinstance(body.get("user"), dict)
    )
    assert roles == ["admin", "user"], results


def test_origin_edit_accepts_empty_member_list_for_non_selected_visibility(
    client: TestClient,
) -> None:
    """旧前端编辑页会在非 selected 范围发送 member_identifiers=[]。

    空名单不构成“设置成员”，应被接受为无操作/清空旧名单；非空名单仍只允许 selected。
    """

    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    member = register_account(client, "Member")

    private_origin = create_origin(
        owner,
        title="编辑前的私有原声",
        body="虚构的原始正文。",
        visibility="private",
    )
    edited = owner.patch(
        f"/api/v1/origins/{private_origin['id']}",
        json={
            "title": "编辑后的私有原声",
            "body": "虚构的编辑后正文。",
            "source_type": "user_text",
            "visibility": "private",
            "is_anonymous": False,
            "content_time_precision": "unknown",
            "content_created_year": None,
            "content_created_month": None,
            "content_created_day": None,
            "publish_at": None,
            "member_identifiers": [],
            "tag_names": [],
        },
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["title"] == "编辑后的私有原声"
    assert edited.json()["management"]["visibility"] == "private"

    selected = create_origin(
        owner,
        title="指定成员原声",
        body="只给成员看的虚构文字。",
        visibility="selected",
    )
    add_selected_member(owner, member, "origin", selected["id"])
    selected_after_accept = owner.get(f"/api/v1/origins/{selected['id']}")
    assert selected_after_accept.status_code == 200
    assert [
        item["username"]
        for item in selected_after_accept.json()["management"]["members"]
    ] == ["user_member"]
    moderate_origin(admin, selected["id"])
    assert member.get(f"/api/v1/origins/{selected['id']}").status_code == 200
    back_to_private = owner.patch(
        f"/api/v1/origins/{selected['id']}",
        json={"visibility": "private", "member_identifiers": []},
    )
    assert back_to_private.status_code == 200, back_to_private.text
    assert back_to_private.json()["management"]["visibility"] == "private"
    assert back_to_private.json()["management"]["members"] == []
    assert member.get(f"/api/v1/origins/{selected['id']}").status_code == 404

    # 不能把非空成员名单带到 non-selected 范围，也不能借此放宽权限。
    forbidden = owner.patch(
        f"/api/v1/origins/{private_origin['id']}",
        json={"visibility": "private", "member_identifiers": ["member@example.test"]},
    )
    assert forbidden.status_code == 422

    public_origin = create_origin(
        owner,
        title="编辑可用性的公开原声",
        body="虚构的公开正文。",
        visibility="public",
    )
    grant_public(owner, public_origin["id"])
    moderate_origin(admin, public_origin["id"])
    public_edit = owner.patch(
        f"/api/v1/origins/{public_origin['id']}",
        json={"title": "编辑后的公开标题", "member_identifiers": []},
    )
    assert public_edit.status_code == 200, public_edit.text
    assert public_edit.json()["title"] == "编辑后的公开标题"
    assert public_edit.json()["management"]["moderation_status"] == "pending"
    assert public_edit.json()["management"]["authorization_status"] == "revoked"
    assert client.get(f"/api/v1/origins/{public_origin['id']}").status_code == 404

    # 回声编辑请求也使用同样的空名单宽容规则（仅 selected 可以设置非空成员）。
    echo = create_echo(
        owner, public_origin["id"], body="虚构回声正文", visibility="private"
    )
    edited_echo = owner.patch(
        f"/api/v1/echoes/{echo['id']}",
        json={
            "body": "编辑后的虚构回声正文",
            "visibility": "private",
            "member_identifiers": [],
        },
    )
    assert edited_echo.status_code == 200, edited_echo.text
    assert edited_echo.json()["management"]["moderation_status"] == "pending"
    decide_echo(admin, echo["id"])
    forbidden_echo = owner.patch(
        f"/api/v1/echoes/{echo['id']}",
        json={"visibility": "private", "member_identifiers": ["member@example.test"]},
    )
    assert forbidden_echo.status_code == 422


def test_private_tags_cannot_be_probed_through_topic_preferences(
    client: TestClient,
) -> None:
    """Tag 行在内容不再公开后仍保留；偏好接口只能接受当前公开标签。"""

    owner = register_account(client, "Owner")
    viewer = register_account(client, "Viewer")
    create_origin(
        owner,
        title="完全私有的原声",
        body="私有内容的正文。",
        visibility="private",
        tag_names=["私密标签"],
    )
    assert client.get("/api/v1/pool/tags").json()["items"] == []

    probed = viewer.put("/api/v1/pool/preferences", json={"tags": ["私密标签"]})
    assert probed.status_code == 422
    assert "还不存在" in probed.json()["detail"] or "不存在" in probed.json()["detail"]
    assert viewer.get("/api/v1/pool/preferences").json()["tags"] == []


def test_blank_or_hash_only_tag_filter_returns_422_not_500(
    client: TestClient,
) -> None:
    for endpoint in ("/api/v1/pool", "/api/v1/pool/on-this-day"):
        for bad_tag in ("   ", "#"):
            response = client.get(endpoint, params={"tag": bad_tag})
            assert response.status_code == 422, (endpoint, bad_tag, response.text)
            assert isinstance(response.json().get("detail"), str)
