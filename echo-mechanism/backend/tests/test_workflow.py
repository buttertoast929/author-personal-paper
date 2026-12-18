"""阶段 2 核心业务闭环：原声、审核、授权、公开、回声、回复、时间胶囊。"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AuditLog, Echo, ModerationRecord
from tests.api_helpers import (
    PASSWORD,
    create_echo,
    create_origin,
    decide_echo,
    grant_public,
    moderate_origin,
    register_account,
)


def _all_text(tree: dict) -> str:
    return json.dumps(tree, ensure_ascii=False)


def test_public_workflow_reply_tree_capsule_and_revocation(
    client: TestClient, session: Session
) -> None:
    admin = register_account(client, "Admin")
    author = register_account(client, "Author")
    reader = register_account(client, "Reader")

    secret_body = "这一段是完全虚构的公开原声正文，用于验证完整业务流程。"
    origin = create_origin(
        author,
        title="一封虚构的公开信",
        body=secret_body,
        visibility="public",
    )
    origin_id = origin["id"]
    assert origin["management"]["moderation_status"] == "pending"
    assert origin["management"]["authorization_status"] == "missing"
    assert origin["management"]["visibility"] == "public"
    assert origin["published_at"] is None
    assert origin["created_at"].endswith("Z")
    assert origin["publish_at"].endswith("Z")

    # 未审核、未授权：不仅列表不可见，知道 ID 也不可读。
    assert client.get("/api/v1/origins").json()["total"] == 0
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 404
    assert reader.get(f"/api/v1/origins/{origin_id}").status_code == 404
    assert (
        reader.patch(
            f"/api/v1/origins/{origin_id}", json={"title": "越权修改"}
        ).status_code
        == 404
    )
    assert author.get(f"/api/v1/origins/{origin_id}").json()["body"] == secret_body

    submitted = author.post(f"/api/v1/origins/{origin_id}/submit")
    assert submitted.status_code == 200
    assert submitted.json()["management"]["moderation_status"] == "pending"

    granted = grant_public(author, origin_id)
    assert granted["status"] == "granted"
    assert granted["granted_at"].endswith("Z")
    # 授权了但还没审核通过，依旧不能公开。
    assert author.get(f"/api/v1/origins/{origin_id}").json()["published_at"] is None
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 404

    approved = moderate_origin(admin, origin_id)
    assert approved["management"]["moderation_status"] == "approved"
    assert approved["management"]["authorization_status"] == "granted"
    assert approved["published_at"] is not None

    public_list = client.get("/api/v1/origins").json()
    assert public_list["total"] == 1
    assert public_list["items"][0]["id"] == origin_id
    assert public_list["items"][0]["title"] == "一封虚构的公开信"
    assert "management" not in public_list["items"][0]
    assert client.get(f"/api/v1/origins/{origin_id}").json()["body"] == secret_body
    assert reader.get(f"/api/v1/origins/{origin_id}").status_code == 200
    # 对已公开的内容，另一位普通用户看得到，但仍不能编辑、重提或代为授权。
    assert (
        reader.patch(
            f"/api/v1/origins/{origin_id}", json={"title": "越权修改"}
        ).status_code
        == 403
    )
    assert reader.post(f"/api/v1/origins/{origin_id}/submit").status_code == 403
    assert (
        reader.post(
            f"/api/v1/origins/{origin_id}/authorizations",
            json={"scope": "public_display"},
        ).status_code
        == 403
    )

    root = create_echo(
        reader,
        origin_id,
        body="虚构读者的公开回声",
        visibility="public",
    )
    root_id = root["id"]
    assert root["management"]["moderation_status"] == "pending"
    assert root["depth"] == 0
    assert root["created_at"].endswith("Z")
    assert root["publish_at"].endswith("Z")
    assert client.get(f"/api/v1/echoes/{root_id}").status_code == 404
    assert author.get(f"/api/v1/echoes/{root_id}").status_code == 404

    reviewed_root = decide_echo(admin, root_id)
    assert reviewed_root["management"]["moderation_status"] == "approved"
    assert reviewed_root["published_at"] is not None
    tree = client.get(f"/api/v1/origins/{origin_id}/echoes").json()
    assert tree["total"] == 1
    assert tree["items"][0]["body"] == "虚构读者的公开回声"

    reply = create_echo(
        author,
        origin_id,
        body="作者回复虚构读者",
        visibility="public",
        parent_echo_id=root_id,
    )
    reply_id = reply["id"]
    assert reply["depth"] == 1
    assert reply["parent_echo_id"] == root_id
    # 回复未审核前，公开关系树里没有它。
    assert client.get(f"/api/v1/origins/{origin_id}/echoes").json()["total"] == 1
    decide_echo(admin, reply_id)

    nested = create_echo(
        reader,
        origin_id,
        body="第二层虚构回复",
        visibility="public",
        parent_echo_id=reply_id,
    )
    decide_echo(admin, nested["id"])
    tree = client.get(f"/api/v1/origins/{origin_id}/echoes").json()
    assert tree["total"] == 3
    assert tree["root_total"] == 1
    assert tree["items"][0]["id"] == root_id
    assert tree["items"][0]["children"][0]["id"] == reply_id
    assert tree["items"][0]["children"][0]["children"][0]["body"] == "第二层虚构回复"
    assert tree["items"][0]["children"][0]["children"][0]["depth"] == 2

    # 跨原声挂父回声必须被拒绝。
    other = create_origin(
        admin, title="另一段公开原声", body="另一段虚构正文", visibility="public"
    )
    cross = admin.post(
        f"/api/v1/origins/{other['id']}/echoes",
        json={
            "body": "错误的跨原声回复",
            "visibility": "public",
            "parent_echo_id": root_id,
        },
    )
    assert cross.status_code == 422
    assert "父回声" in cross.json()["detail"]

    # 延迟公开的回声：审核通过但未到时间。
    future = (datetime.now(UTC) + timedelta(days=2)).isoformat()
    capsule_body = "这是未来才会公开的虚构时间胶囊正文"
    capsule = create_echo(
        reader,
        origin_id,
        body=capsule_body,
        visibility="public",
        publish_at=future,
    )
    approved_capsule = decide_echo(admin, capsule["id"])
    assert approved_capsule["published_at"] is None
    assert client.get(f"/api/v1/echoes/{capsule['id']}").status_code == 404
    assert author.get(f"/api/v1/echoes/{capsule['id']}").status_code == 404
    tree_before = client.get(f"/api/v1/origins/{origin_id}/echoes").json()
    assert tree_before["total"] == 3
    assert capsule_body not in _all_text(tree_before)
    assert capsule["id"] in [
        item["id"] for item in reader.get("/api/v1/echoes/mine").json()["items"]
    ]
    assert admin.get(f"/api/v1/echoes/{capsule['id']}").status_code == 200

    # 模拟时间到达：仅更新计划公开时间，查询时后端负责物化实际公开时间。
    capsule_row = session.get(Echo, uuid.UUID(capsule["id"]))
    assert capsule_row is not None
    capsule_row.publish_at = datetime.now(UTC) - timedelta(seconds=1)
    session.commit()

    due = client.get(f"/api/v1/echoes/{capsule['id']}")
    assert due.status_code == 200
    assert due.json()["body"] == capsule_body
    assert due.json()["published_at"] is not None
    first_published_at = due.json()["published_at"]
    again = client.get(f"/api/v1/echoes/{capsule['id']}").json()
    assert again["published_at"] == first_published_at
    tree_after = client.get(f"/api/v1/origins/{origin_id}/echoes").json()
    assert tree_after["total"] == 4
    assert capsule_body in _all_text(tree_after)

    # 作者撤回授权，公开详情、列表和回声立即全部不可读。
    revoked = author.post(
        f"/api/v1/origins/{origin_id}/authorizations/revoke",
        json={"scope": "public_display", "reason": "作者决定不再公开"},
    )
    assert revoked.status_code == 200, revoked.text
    assert revoked.json()["management"]["authorization_status"] == "revoked"
    assert revoked.json()["published_at"] is None
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 404
    assert reader.get(f"/api/v1/origins/{origin_id}").status_code == 404
    assert client.get(f"/api/v1/echoes/{root_id}").status_code == 404
    assert client.get(f"/api/v1/origins/{origin_id}/echoes").status_code == 404
    assert client.get("/api/v1/origins").json()["total"] == 0
    assert session.get(Echo, uuid.UUID(root_id)).published_at is None
    history = author.get(f"/api/v1/origins/{origin_id}/authorizations").json()
    assert any(item["status"] == "revoked" for item in history["items"])
    assert session.scalar(select(ModerationRecord)) is not None

    # 审计只保留动作/状态，不记录密码、正文或证据全文。
    logs = session.scalars(select(AuditLog)).all()
    serialized = json.dumps([log.details for log in logs], ensure_ascii=False)
    assert PASSWORD not in serialized
    assert secret_body not in serialized
    assert capsule_body not in serialized
    assert "fictional-consent-001" not in serialized
