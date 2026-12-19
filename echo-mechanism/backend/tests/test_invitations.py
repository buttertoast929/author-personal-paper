"""成员邀请：一次性高熵凭证、主动接受/拒绝、撤销、过期、最小权限与旧成员兼容。"""

from __future__ import annotations

import hashlib
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import ContentPermission, MemberInvitation, utc_now
from app.main import create_app
from tests.api_helpers import (
    accept_invitation,
    create_echo,
    create_invitation,
    create_origin,
    decide_echo,
    grant_public,
    login_account,
    moderate_origin,
    register_account,
)


def _invitation(client: TestClient, invitation_id: str) -> dict:
    response = client.get("/api/v1/invitations/mine")
    assert response.status_code == 200
    return next(
        item for item in response.json()["items"] if item["id"] == invitation_id
    )


def test_invitation_create_hashes_secret_limits_owner_and_does_not_lookup_users(
    client: TestClient, session: Session
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    other = register_account(client, "Other")
    private = create_origin(owner, visibility="private", title="私有原声")
    public = create_origin(owner, visibility="public", title="公开原声")
    selected = create_origin(owner, visibility="selected", title="指定成员原声")

    for resource in (private, public):
        response = owner.post(
            "/api/v1/invitations",
            json={"resource_type": "origin", "resource_id": resource["id"]},
        )
        assert response.status_code == 409
    for actor in (other, admin):
        response = actor.post(
            "/api/v1/invitations",
            json={"resource_type": "origin", "resource_id": selected["id"]},
        )
        assert response.status_code == 403
    assert client.get("/api/v1/invitations/mine").status_code == 401

    response = owner.post(
        "/api/v1/invitations",
        json={"resource_type": "origin", "resource_id": selected["id"]},
    )
    assert response.status_code == 201, response.text
    created = response.json()
    assert created["status"] == "pending"
    assert created["resource_type"] == "origin"
    assert created["resource_id"] == selected["id"]
    assert created["origin_id"] == selected["id"]
    assert created["echo_id"] is None
    assert created["permission"] == "view"
    assert created["max_uses"] == 1
    assert created["accepted_count"] == 0
    assert created["accepted_at"] is None
    assert created["revoked_at"] is None
    # 创建响应只应包含资源标题与邀请元数据，不包含用户邮箱/用户名或角色。
    for forbidden in (
        "email",
        "username",
        "role",
        "inviter_email",
        "accepted_by_user_id",
    ):
        assert forbidden not in response.text
    assert "other@example.test" not in response.text
    assert "user_other" not in response.text

    code = created["invite_code"]
    assert len(code) >= 40
    assert created["invite_path"] == f"/invitations/accept#code={code}"
    # 明文只在创建响应临时返回；数据库只保存 SHA-256 摘要。
    stored = session.get(MemberInvitation, uuid.UUID(created["id"]))
    assert stored is not None
    assert stored.token_hash == hashlib.sha256(code.encode("utf-8")).hexdigest()
    assert stored.token_hash != code
    assert len(stored.token_hash) == 64
    columns = MemberInvitation.__table__.columns.keys()
    assert "invite_code" not in columns and "code" not in columns
    assert stored.max_uses == 1
    expires_delta = stored.expires_at.replace(tzinfo=None) - stored.created_at.replace(
        tzinfo=None
    )
    assert abs(expires_delta - timedelta(hours=72)) <= timedelta(seconds=2)

    listed = owner.get("/api/v1/invitations/mine")
    assert listed.status_code == 200
    payload = listed.json()
    assert payload["total"] == 1
    item = payload["items"][0]
    for secret_key in (
        "invite_code",
        "invite_path",
        "token_hash",
        "accepted_by_user_id",
        "inviter_user_id",
    ):
        assert secret_key not in item
    assert code not in listed.text
    assert "user_owner" not in listed.text and "owner@example.test" not in listed.text
    assert other.get("/api/v1/invitations/mine").json()["total"] == 0
    assert admin.get("/api/v1/invitations/mine").json()["total"] == 0

    # 旧字段不再作为账号存在性查询：已知/未知标识符都返回相同且不含标识符的通用错误。
    responses = []
    for identifier in ("other@example.test", "does-not-exist@example.test"):
        old = owner.patch(
            f"/api/v1/origins/{selected['id']}",
            json={"member_identifiers": [identifier]},
        )
        assert old.status_code == 422
        assert identifier not in old.text and "user_other" not in old.text
        responses.append(old.json()["detail"])
    assert responses == [
        "已停用按邮箱或用户名添加成员，请保存后使用成员邀请。",
        "已停用按邮箱或用户名添加成员，请保存后使用成员邀请。",
    ]
    assert session.scalar(select(func.count()).select_from(ContentPermission)) == 0


def test_accept_is_voluntary_one_time_membership_and_never_admin(
    client: TestClient, session: Session
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    reader = register_account(client, "Reader")
    stranger = register_account(client, "Stranger")
    selected = create_origin(owner, visibility="selected", title="成员邀请验收原声")
    created = create_invitation(owner, "origin", selected["id"])
    code = created["invite_code"]

    # 接受前看不到内容；邀请者的成员列表也没有被猜测/改动。
    assert reader.get(f"/api/v1/origins/{selected['id']}").status_code == 404
    assert (
        owner.get(f"/api/v1/origins/{selected['id']}").json()["management"]["members"]
        == []
    )
    accepted = accept_invitation(reader, code)
    assert accepted["status"] == "accepted"
    assert accepted["resource_type"] == "origin"
    assert accepted["resource_id"] == selected["id"]
    assert accepted["origin_id"] == selected["id"]
    assert accepted["echo_id"] is None
    assert "user_reader" not in str(accepted) and "reader@example.test" not in str(
        accepted
    )
    # 邀请只给 view 成员关系，不改账号角色；待审核时仍看不到。
    me = reader.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["role"] == "user"
    assert reader.get(f"/api/v1/origins/{selected['id']}").status_code == 404
    moderate_origin(admin, selected["id"])
    assert reader.get(f"/api/v1/origins/{selected['id']}").status_code == 200
    assert [
        m["username"]
        for m in owner.get(f"/api/v1/origins/{selected['id']}").json()["management"][
            "members"
        ]
    ] == ["user_reader"]

    # 同一邀请码不能再次使用；即使另一个用户拿到了也不再生效。
    repeat = reader.post("/api/v1/invitations/accept", json={"code": code})
    assert repeat.status_code == 410
    assert (
        stranger.post("/api/v1/invitations/accept", json={"code": code}).status_code
        == 410
    )
    stored = session.get(MemberInvitation, uuid.UUID(created["id"]))
    assert stored is not None and stored.accepted_count == 1
    assert session.scalar(select(func.count()).select_from(ContentPermission)) == 1
    listed = _invitation(owner, created["id"])
    assert listed["status"] == "accepted"
    assert listed["accepted_count"] == 1
    assert listed["accepted_at"] is not None
    for forbidden in ("user_reader", "reader@example.test", "accepted_by_user_id"):
        assert forbidden not in owner.get("/api/v1/invitations/mine").text

    # 已是成员时接受另一份邀请得到 409，新邀请不被白白消耗，且没有重复授权行。
    second = create_invitation(owner, "origin", selected["id"])
    already = reader.post(
        "/api/v1/invitations/accept", json={"code": second["invite_code"]}
    )
    assert already.status_code == 409
    second_row = session.get(MemberInvitation, uuid.UUID(second["id"]))
    session.refresh(second_row)
    assert (
        second_row is not None
        and second_row.accepted_count == 0
        and second_row.accepted_at is None
    )
    assert _invitation(owner, second["id"])["status"] == "pending"
    assert session.scalar(select(func.count()).select_from(ContentPermission)) == 1


def test_expired_invitation_cannot_be_accepted_and_shows_expired(
    client: TestClient, session: Session
) -> None:
    owner = register_account(client, "Owner")
    reader = register_account(client, "Reader")
    selected = create_origin(owner, visibility="selected", title="过期邀请原声")
    created = create_invitation(owner, "origin", selected["id"])
    stored = session.get(MemberInvitation, uuid.UUID(created["id"]))
    assert stored is not None
    stored.expires_at = utc_now() - timedelta(seconds=1)
    session.commit()
    response = reader.post(
        "/api/v1/invitations/accept", json={"code": created["invite_code"]}
    )
    assert response.status_code == 410
    assert "失效" in response.json()["detail"]
    assert _invitation(owner, created["id"])["status"] == "expired"
    assert session.scalar(select(func.count()).select_from(ContentPermission)) == 0


def test_revoke_decline_and_accepted_invitation_immutability(
    client: TestClient, session: Session
) -> None:
    owner = register_account(client, "Owner")
    reader = register_account(client, "Reader")
    other = register_account(client, "Other")
    selected = create_origin(owner, visibility="selected", title="撤销与拒绝原声")

    revoked = create_invitation(owner, "origin", selected["id"])
    response = owner.post(f"/api/v1/invitations/{revoked['id']}/revoke")
    assert response.status_code == 200
    assert response.json()["status"] == "revoked"
    assert response.json()["revoked_at"] is not None
    assert (
        reader.post(
            "/api/v1/invitations/accept", json={"code": revoked["invite_code"]}
        ).status_code
        == 410
    )
    assert other.post(f"/api/v1/invitations/{revoked['id']}/revoke").status_code == 404
    assert _invitation(owner, revoked["id"])["status"] == "revoked"

    declined = create_invitation(owner, "origin", selected["id"])
    # 无 CSRF 的请求不消耗邀请；登录用户主动拒绝后才失效。
    no_csrf = reader.request(
        "POST",
        "/api/v1/invitations/decline",
        csrf=False,
        json={"code": declined["invite_code"]},
    )
    assert no_csrf.status_code == 403
    refused = reader.post(
        "/api/v1/invitations/decline", json={"code": declined["invite_code"]}
    )
    assert refused.status_code == 200
    assert refused.json()["status"] == "revoked"
    assert (
        other.post(
            "/api/v1/invitations/accept", json={"code": declined["invite_code"]}
        ).status_code
        == 410
    )
    assert _invitation(owner, declined["id"])["status"] == "revoked"
    assert session.scalar(select(func.count()).select_from(ContentPermission)) == 0

    accepted = create_invitation(owner, "origin", selected["id"])
    accept_invitation(reader, accepted["invite_code"])
    cannot_revoke = owner.post(f"/api/v1/invitations/{accepted['id']}/revoke")
    assert cannot_revoke.status_code == 409
    assert _invitation(owner, accepted["id"])["status"] == "accepted"
    assert (
        reader.get(f"/api/v1/origins/{selected['id']}").status_code == 404
    )  # 尚未审核，不因接受邀请绕开审核


def test_echo_invitation_is_scoped_and_keeps_origin_and_echo_permissions_separate(
    client: TestClient, session: Session
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    writer = register_account(client, "Writer")
    reader = register_account(client, "Reader")
    origin = create_origin(owner, visibility="public", title="公开原声的指定回声")
    grant_public(owner, origin["id"])
    moderate_origin(admin, origin["id"])
    public_echo_wrong = create_echo(
        writer, origin["id"], visibility="private", body="非公开回声"
    )
    assert (
        writer.post(
            "/api/v1/invitations",
            json={"resource_type": "echo", "resource_id": public_echo_wrong["id"]},
        ).status_code
        == 409
    )
    echo = create_echo(
        writer, origin["id"], visibility="selected", body="只给被邀请成员的回声正文"
    )
    wrong_author = owner.post(
        "/api/v1/invitations", json={"resource_type": "echo", "resource_id": echo["id"]}
    )
    assert wrong_author.status_code == 403
    wrong_type = owner.post(
        "/api/v1/invitations",
        json={"resource_type": "origin", "resource_id": echo["id"]},
    )
    assert wrong_type.status_code in (404, 409)
    invite = create_invitation(writer, "echo", echo["id"])
    assert invite["echo_id"] == echo["id"] and invite["origin_id"] == origin["id"]
    assert invite["resource_id"] == echo["id"]
    accept_invitation(reader, invite["invite_code"])
    # 未审核的回声仍不可见；原声是公开的，但不代表已获授权看到指定回声。
    assert reader.get(f"/api/v1/echoes/{echo['id']}").status_code == 404
    decide_echo(admin, echo["id"])
    seen = reader.get(f"/api/v1/echoes/{echo['id']}")
    assert seen.status_code == 200
    assert seen.json()["body"] == "只给被邀请成员的回声正文"
    stranger = register_account(client, "Stranger")
    assert stranger.get(f"/api/v1/echoes/{echo['id']}").status_code == 404
    # 这次回声邀请只写入 echo 的成员关系，没有创建任何原声级权限。
    origin_permissions = session.scalars(
        select(ContentPermission).where(
            ContentPermission.origin_id == uuid.UUID(origin["id"])
        )
    ).all()
    echo_permissions = session.scalars(
        select(ContentPermission).where(
            ContentPermission.echo_id == uuid.UUID(echo["id"])
        )
    ).all()
    assert origin_permissions == [] and len(echo_permissions) == 1
    assert echo_permissions[0].user_id == uuid.UUID(reader.user["id"])


def test_legacy_content_permissions_survive_and_new_invitation_only_adds(
    client: TestClient, session: Session
) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    legacy = register_account(client, "Legacy")
    newcomer = register_account(client, "Newcomer")
    selected = create_origin(owner, visibility="selected", title="旧成员兼容原声")
    permission = ContentPermission(
        origin_id=uuid.UUID(selected["id"]),
        user_id=uuid.UUID(legacy.user["id"]),
        granted_by_user_id=uuid.UUID(owner.user["id"]),
        permission="view",
    )
    session.add(permission)
    session.commit()
    moderate_origin(admin, selected["id"])
    assert legacy.get(f"/api/v1/origins/{selected['id']}").status_code == 200

    invite = create_invitation(owner, "origin", selected["id"])
    accept_invitation(newcomer, invite["invite_code"])
    assert legacy.get(f"/api/v1/origins/{selected['id']}").status_code == 200
    assert newcomer.get(f"/api/v1/origins/{selected['id']}").status_code == 200
    member_usernames = {
        item["username"]
        for item in owner.get(f"/api/v1/origins/{selected['id']}").json()["management"][
            "members"
        ]
    }
    assert member_usernames == {"user_legacy", "user_newcomer"}
    session.expire_all()
    assert session.scalar(select(func.count()).select_from(ContentPermission)) == 2


def test_concurrent_accept_of_same_one_time_invite_creates_exactly_one_member(
    test_settings: Settings, session: Session
) -> None:
    """两个账号同时抢同一个邀请码：一次成功，另一请求收到失效/冲突，不出现双成员。"""

    barrier = Barrier(2)
    with TestClient(create_app(test_settings)) as setup_client:
        owner = register_account(setup_client, "Owner")
        first = register_account(setup_client, "First")
        second = register_account(setup_client, "Second")
        selected = create_origin(owner, visibility="selected", title="并发邀请原声")
        invite = create_invitation(owner, "origin", selected["id"])
        emails = [first.user["email"], second.user["email"]]
        code = invite["invite_code"]

    def accept(email: str, label: str) -> int:
        # 每个线程独立 app/engine/客户端，与真实并发用户一致。
        with TestClient(create_app(test_settings)) as local_client:
            racer = login_account(local_client, email)
            barrier.wait(timeout=10)
            response = racer.post("/api/v1/invitations/accept", json={"code": code})
            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(accept, email, label)
            for email, label in zip(emails, ("one", "two"))
        ]
        statuses = sorted(future.result(timeout=30) for future in futures)

    assert statuses == [200, 410], statuses
    with TestClient(create_app(test_settings)) as verify_client:
        owner_login = login_account(verify_client, owner.user["email"])
        listed = owner_login.get("/api/v1/invitations/mine").json()["items"]
        assert listed[0]["status"] == "accepted"
        assert listed[0]["accepted_count"] == 1
        detail = owner_login.get(f"/api/v1/origins/{selected['id']}").json()
        assert len(detail["management"]["members"]) == 1
        selected_id = uuid.UUID(selected["id"])
    # 通过 owner 响应已确认只有 1 个成员；再独立查库确认只有一条权限。
    session.expire_all()
    count = session.scalar(
        select(func.count())
        .select_from(ContentPermission)
        .where(ContentPermission.origin_id == selected_id)
    )
    assert count == 1
