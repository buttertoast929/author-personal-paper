"""私有、指定成员、审核/授权门槛、匿名、编辑撤回与管理员权限测试。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from tests.api_helpers import (
    add_selected_member,
    create_echo,
    create_origin,
    decide_echo,
    grant_public,
    moderate_origin,
    register_account,
)


def test_private_origin_is_only_for_owner_and_admin(client: TestClient) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    other = register_account(client, "Other")
    origin = create_origin(owner, title="私有原声", body="只给所有者看的虚构正文")
    origin_id = origin["id"]
    assert origin["management"]["visibility"] == "private"
    assert owner.get(f"/api/v1/origins/{origin_id}").status_code == 200
    assert other.get(f"/api/v1/origins/{origin_id}").status_code == 404
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 404
    assert admin.get(f"/api/v1/origins/{origin_id}").status_code == 200
    assert owner.get("/api/v1/origins").json()["total"] == 0
    assert (
        other.patch(f"/api/v1/origins/{origin_id}", json={"title": "越权"}).status_code
        == 404
    )
    assert other.post(f"/api/v1/origins/{origin_id}/submit").status_code == 404
    assert (
        other.post(
            f"/api/v1/origins/{origin_id}/authorizations",
            json={"scope": "public_display"},
        ).status_code
        == 404
    )
    assert (
        other.post(
            f"/api/v1/origins/{origin_id}/echoes", json={"body": "越权回声"}
        ).status_code
        == 404
    )


def test_selected_members_access_follows_moderation_and_membership(
    client: TestClient,
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    member = register_account(client, "Member")
    outsider = register_account(client, "Outsider")
    origin = create_origin(
        owner,
        title="指定成员原声",
        body="仅指定成员可见的虚构文字",
        visibility="selected",
    )
    origin_id = origin["id"]
    add_selected_member(owner, member, "origin", origin_id)
    refreshed = owner.get(f"/api/v1/origins/{origin_id}")
    assert refreshed.status_code == 200
    assert [item["username"] for item in refreshed.json()["management"]["members"]] == [
        "user_member"
    ]
    # 待审核的指定成员原声，连成员本人也不能查看。
    assert member.get(f"/api/v1/origins/{origin_id}").status_code == 404
    moderate_origin(admin, origin_id)
    visible = member.get(f"/api/v1/origins/{origin_id}")
    assert visible.status_code == 200
    assert visible.json()["body"] == "仅指定成员可见的虚构文字"
    assert visible.json()["management"] is None
    assert outsider.get(f"/api/v1/origins/{origin_id}").status_code == 404
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 404
    # 指定成员可见不属于公开列表。
    assert client.get("/api/v1/origins").json()["total"] == 0

    echo = create_echo(member, origin_id, body="成员的公开回声", visibility="public")
    decide_echo(admin, echo["id"])
    assert member.get(f"/api/v1/origins/{origin_id}/echoes").json()["total"] == 1
    assert owner.get(f"/api/v1/origins/{origin_id}/echoes").json()["total"] == 1
    assert outsider.get(f"/api/v1/origins/{origin_id}/echoes").status_code == 404
    assert client.get(f"/api/v1/origins/{origin_id}/echoes").status_code == 404

    # 改回私有后成员立即失去访问。
    changed = owner.patch(
        f"/api/v1/origins/{origin_id}", json={"visibility": "private"}
    )
    assert changed.status_code == 200
    assert member.get(f"/api/v1/origins/{origin_id}").status_code == 404
    assert member.get(f"/api/v1/origins/{origin_id}/echoes").status_code == 404
    assert owner.get(f"/api/v1/origins/{origin_id}").status_code == 200


def test_public_requires_authorization_and_is_hidden_before_publication_time(
    client: TestClient,
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    other = register_account(client, "Other")
    future = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    origin = create_origin(
        owner,
        title="未来公开的原声",
        body="尚未到时间的公开正文",
        visibility="public",
        publish_at=future,
    )
    origin_id = origin["id"]
    # 审核通过但尚未授权：不公开。
    approved_without_grant = moderate_origin(admin, origin_id)
    assert approved_without_grant["management"]["authorization_status"] == "missing"
    assert approved_without_grant["published_at"] is None
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 404

    # 授权后仍未到计划时间：仍不公开。
    grant_public(owner, origin_id)
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 404
    assert other.get(f"/api/v1/origins/{origin_id}").status_code == 404
    assert client.get("/api/v1/origins").json()["total"] == 0

    # 到达时间后由查询端后端放行并记录实际公开时间。
    moved = owner.patch(
        f"/api/v1/origins/{origin_id}",
        json={"publish_at": (datetime.now(UTC) - timedelta(seconds=1)).isoformat()},
    )
    assert moved.status_code == 200
    assert moved.json()["published_at"] is not None
    assert other.get(f"/api/v1/origins/{origin_id}").status_code == 200
    assert client.get("/api/v1/origins").json()["total"] == 1


def test_anonymous_hides_author_from_ordinary_users_only(client: TestClient) -> None:
    admin = register_account(client, "Admin")
    writer = register_account(client, "Writer", display_name="真实笔名甲乙")
    reader = register_account(client, "Reader")
    origin = create_origin(
        writer,
        title="匿名公开原声",
        body="匿名原声的虚构正文",
        visibility="public",
        is_anonymous=True,
    )
    grant_public(writer, origin["id"])
    moderate_origin(admin, origin["id"])

    public_response = client.get(f"/api/v1/origins/{origin['id']}")
    assert public_response.status_code == 200
    assert public_response.json()["author"] is None
    assert public_response.json()["is_anonymous"] is True
    for leaked in ("真实笔名甲乙", "user_writer", "writer@example.test"):
        assert leaked not in public_response.text
    # 作者本人和管理员仍能知道作者是谁；匿名不是对系统内部的绝对匿名。
    assert (
        writer.get(f"/api/v1/origins/{origin['id']}").json()["author"]["username"]
        == "user_writer"
    )
    assert (
        admin.get(f"/api/v1/origins/{origin['id']}").json()["author"]["username"]
        == "user_writer"
    )
    assert reader.get(f"/api/v1/origins/{origin['id']}").json()["author"] is None

    echo = create_echo(
        writer,
        origin["id"],
        body="匿名公开回声正文",
        visibility="public",
        is_anonymous=True,
    )
    decide_echo(admin, echo["id"])
    read = reader.get(f"/api/v1/echoes/{echo['id']}")
    assert read.status_code == 200
    assert read.json()["author"] is None
    assert "真实笔名甲乙" not in read.text
    assert "user_writer" not in read.text
    # 普通用户即使拥有原声，也不应绕过回声匿名。
    owner_view = reader.get(f"/api/v1/origins/{origin['id']}/echoes")
    assert owner_view.status_code == 200
    assert owner_view.json()["items"][0]["author"] is None
    assert (
        writer.get(f"/api/v1/echoes/{echo['id']}").json()["author"]["username"]
        == "user_writer"
    )
    assert (
        admin.get(f"/api/v1/echoes/{echo['id']}").json()["author"]["username"]
        == "user_writer"
    )


def test_edit_after_publication_resets_moderation_and_revokes_grant(
    client: TestClient,
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    origin = create_origin(
        owner, title="将被编辑的公开原声", body="原始虚构正文", visibility="public"
    )
    origin_id = origin["id"]
    grant_public(owner, origin_id)
    moderate_origin(admin, origin_id)
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 200

    edited = owner.patch(
        f"/api/v1/origins/{origin_id}", json={"body": "编辑后的虚构正文"}
    )
    assert edited.status_code == 200
    assert edited.json()["body"] == "编辑后的虚构正文"
    assert edited.json()["management"]["moderation_status"] == "pending"
    assert edited.json()["management"]["authorization_status"] == "revoked"
    assert edited.json()["published_at"] is None
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 404
    history = owner.get(f"/api/v1/origins/{origin_id}").json()
    assert history["management"]["authorization_status"] == "revoked"

    # 重新授权并审核通过后可以再次公开新正文。
    grant_public(owner, origin_id)
    moderate_origin(admin, origin_id)
    assert (
        client.get(f"/api/v1/origins/{origin_id}").json()["body"] == "编辑后的虚构正文"
    )


def test_non_admin_cannot_access_admin_and_csrf_is_required(client: TestClient) -> None:
    admin = register_account(client, "Admin")
    user = register_account(client, "User")
    origin = create_origin(user, title="待审原声", body="虚构待审正文")
    origin_id = origin["id"]
    assert user.get("/api/v1/admin/overview").status_code == 403
    assert (
        user.post(
            f"/api/v1/admin/origins/{origin_id}/moderation",
            json={"decision": "approved"},
        ).status_code
        == 403
    )
    missing_csrf = admin.request(
        "POST",
        f"/api/v1/admin/origins/{origin_id}/moderation",
        csrf=False,
        json={"decision": "approved"},
    )
    assert missing_csrf.status_code == 403
    overview = admin.get("/api/v1/admin/overview")
    assert overview.status_code == 200
    assert [item["id"] for item in overview.json()["pending_origins"]] == [origin_id]
    assert overview.json()["total_users"] == 2
    invalid = admin.post(
        f"/api/v1/admin/origins/{origin_id}/moderation",
        json={"decision": "maybe", "reason": "x"},
    )
    assert invalid.status_code == 422
    assert admin.get("/api/v1/origins/mine").status_code == 200
    assert user.get("/api/v1/origins/mine").json()["total"] == 1
