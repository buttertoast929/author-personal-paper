"""回声管理端点的真实 HTTP 回归：回复、编辑重审、重新提交与归档。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.api_helpers import (
    create_echo,
    create_origin,
    decide_echo,
    grant_public,
    moderate_origin,
    register_account,
)


def test_echo_reply_edit_review_resubmit_and_archive_flow(client: TestClient) -> None:
    admin = register_account(client, "Admin")
    owner = register_account(client, "Owner")
    writer = register_account(client, "Writer")
    origin = create_origin(
        owner, title="回声管理测试原声", body="虚构公开正文", visibility="public"
    )
    origin_id = origin["id"]
    grant_public(owner, origin_id)
    moderate_origin(admin, origin_id)

    root = create_echo(writer, origin_id, body="公开的根回声", visibility="public")
    decide_echo(admin, root["id"])
    assert client.get(f"/api/v1/echoes/{root['id']}").status_code == 200

    # 回复端点创建真实子回声，未审核前不出现在公开出口。
    replied = owner.post(
        f"/api/v1/echoes/{root['id']}/replies",
        json={"body": "通过回复接口写下的虚构子回声", "visibility": "public"},
    )
    assert replied.status_code == 201, replied.text
    reply = replied.json()
    assert reply["parent_echo_id"] == root["id"]
    assert reply["origin_id"] == origin_id
    assert reply["depth"] == 1
    assert reply["management"]["moderation_status"] == "pending"
    assert client.get(f"/api/v1/echoes/{reply['id']}").status_code == 404
    decide_echo(admin, reply["id"])
    assert client.get(f"/api/v1/echoes/{reply['id']}").status_code == 200

    # 其他普通用户即使能看到公开回声，也不能编辑或归档它。
    assert (
        writer.patch(
            f"/api/v1/echoes/{reply['id']}", json={"body": "越权修改"}
        ).status_code
        == 403
    )
    assert writer.post(f"/api/v1/echoes/{reply['id']}/archive").status_code == 403
    assert (
        owner.request(
            "PATCH",
            f"/api/v1/echoes/{reply['id']}",
            csrf=False,
            json={"body": "缺少安全校验"},
        ).status_code
        == 403
    )

    # 编辑正文使已公开回声立即退出公开出口并重新待审核。
    edited = owner.patch(
        f"/api/v1/echoes/{reply['id']}",
        json={"body": "编辑后的虚构子回声，需要重新审核。"},
    )
    assert edited.status_code == 200, edited.text
    edited_payload = edited.json()
    assert edited_payload["management"]["moderation_status"] == "pending"
    assert edited_payload["published_at"] is None
    assert client.get(f"/api/v1/echoes/{reply['id']}").status_code == 404
    assert reply["id"] not in [
        item["id"]
        for item in client.get(f"/api/v1/origins/{origin_id}/echoes").json()["items"]
    ]

    resubmitted = owner.post(f"/api/v1/echoes/{reply['id']}/submit")
    assert resubmitted.status_code == 200
    assert resubmitted.json()["management"]["moderation_status"] == "pending"
    decide_echo(admin, reply["id"])
    assert client.get(f"/api/v1/echoes/{reply['id']}").status_code == 200

    archived = owner.post(f"/api/v1/echoes/{reply['id']}/archive")
    assert archived.status_code == 200, archived.text
    assert archived.json()["management"]["lifecycle_status"] == "archived"
    assert archived.json()["published_at"] is None
    assert client.get(f"/api/v1/echoes/{reply['id']}").status_code == 404
    assert reply["id"] not in [
        item["id"]
        for item in client.get(f"/api/v1/origins/{origin_id}/echoes").json()["items"]
    ]
    mine = owner.get("/api/v1/echoes/mine").json()["items"]
    mine_reply = next(item for item in mine if item["id"] == reply["id"])
    assert mine_reply["management"]["lifecycle_status"] == "archived"

    # 归档后不能回复、编辑、重提或再次归档失败为 400/409；必须是稳定的拒绝状态。
    assert (
        writer.post(
            f"/api/v1/echoes/{reply['id']}/replies", json={"body": "不应可回复"}
        ).status_code
        == 404
    )
    assert owner.patch(
        f"/api/v1/echoes/{reply['id']}", json={"body": "归档后不可编辑"}
    ).status_code in {404, 409}
