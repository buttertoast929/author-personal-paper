"""M3 独立档案审核与 8 项授权登记/撤回/到期（临时 SQLite，完全虚构）。"""

from __future__ import annotations

import uuid
from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    ArchiveAuthorization,
    ArchiveAuthorizationEvent,
    ArchiveReview,
    Origin,
    utc_now,
)
from tests.api_helpers import register_account
from tests.test_archive_entries import _assign, _collection, _setup_admin_page

PERMISSION_KEYS = [
    "digital_save",
    "internal_view",
    "public_display",
    "generate_origin",
    "allow_echo",
    "allow_recommendation",
    "allow_download",
    "external_ai",
]


def _entry_fixture(client: TestClient, tmp_path: Path):
    admin, fixture, page_id = _setup_admin_page(client, tmp_path)
    collection = _collection(client, admin, "M3 虚构授权测试漂流本")
    _assign(admin, collection["id"], page_id)
    created = admin.post(
        "/api/v1/admin/archive/entries",
        json={
            "collection_id": collection["id"],
            "entry_type": "handwritten_note",
            "author_display_name": "作者不详（M3 虚构）",
            "sources": [{"archive_page_id": page_id}],
        },
    )
    assert created.status_code == 201, created.text
    return admin, fixture, page_id, created.json()


def _review(
    admin, target_type: str, target_id: str, decision: str, notes: str | None = None
):
    return admin.post(
        "/api/v1/admin/archive/reviews",
        json={
            "target_type": target_type,
            "target_id": target_id,
            "decision": decision,
            "notes": notes,
        },
    )


def _auth(admin, target_type: str, target_id: str, payload: dict):
    return admin.post(
        "/api/v1/admin/archive/authorizations",
        json={"target_type": target_type, "target_id": target_id, **payload},
    )


def _permissions(**enabled: bool) -> dict[str, bool]:
    return {key: bool(enabled.get(key, False)) for key in PERMISSION_KEYS}


def test_independent_review_is_admin_only_append_only_and_never_authorizes(
    client: TestClient, engine, tmp_path: Path
) -> None:
    admin, _fixture, page_id, entry = _entry_fixture(client, tmp_path)
    reader = register_account(client, "ReviewReader")
    assert client.get("/api/v1/admin/archive/reviews").status_code == 401
    assert reader.get("/api/v1/admin/archive/reviews").status_code == 403
    assert (
        reader.post(
            "/api/v1/admin/archive/reviews",
            json={
                "target_type": "entry",
                "target_id": entry["id"],
                "decision": "approved",
                "notes": "completely fictional",
            },
        ).status_code
        == 403
    )
    assert admin.get("/api/v1/admin/archive/reviews").json()["total"] == 0
    no_csrf = admin.post(
        "/api/v1/admin/archive/reviews",
        json={"target_type": "entry", "target_id": entry["id"], "decision": "approved"},
        csrf=False,
    )
    assert no_csrf.status_code == 403

    # 拒绝/要求修改必须写说明；未知目标 404；未授权状态不允许通过审核被改。
    missing_note = _review(admin, "entry", entry["id"], "rejected")
    assert missing_note.status_code == 422
    changes_missing_note = _review(
        admin, "entry", entry["id"], "changes_requested", "   "
    )
    assert changes_missing_note.status_code == 422
    approved = _review(
        admin, "entry", entry["id"], "approved", "虚构条目的首次审核通过"
    )
    assert approved.status_code == 201, approved.text
    approved_body = approved.json()
    assert approved_body["target_type"] == "entry"
    assert approved_body["target_id"] == entry["id"]
    assert approved_body["decision"] == "approved"
    assert approved_body["notes"] == "虚构条目的首次审核通过"
    assert approved_body["reviewer"]["username"] == "user_admin"
    assert "created_at" in approved_body

    after_approve = admin.get(f"/api/v1/admin/archive/entries/{entry['id']}").json()
    assert after_approve["review_status"] == "approved"
    assert after_approve["authorization_status"] == "missing"
    assert admin.get("/api/v1/admin/archive/authorizations").json()["total"] == 0

    rejected = _review(admin, "entry", entry["id"], "rejected", "虚构：来源说明需补充")
    assert rejected.status_code == 201
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{entry['id']}").json()[
            "review_status"
        ]
        == "rejected"
    )
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{entry['id']}").json()[
            "authorization_status"
        ]
        == "missing"
    )

    page_review = _review(admin, "page", page_id, "approved", "虚构页面审核通过")
    assert page_review.status_code == 201, page_review.text
    assert (
        admin.get(f"/api/v1/admin/archive/pages/{page_id}").json()["review_status"]
        == "approved"
    )

    listed = admin.get(
        f"/api/v1/admin/archive/reviews?target_type=entry&target_id={entry['id']}"
    ).json()
    assert listed["total"] == 2
    assert [item["decision"] for item in listed["items"]] == ["rejected", "approved"]
    assert listed["items"][0]["id"] == rejected.json()["id"]
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(ArchiveReview)) == 3
        assert db.scalar(select(func.count()).select_from(ArchiveAuthorization)) == 0
        assert (
            db.scalar(select(func.count()).select_from(ArchiveAuthorizationEvent)) == 0
        )
        assert db.scalar(select(func.count()).select_from(Origin)) == 0
    assert _review(admin, "entry", str(uuid.uuid4()), "approved").status_code == 404
    assert admin.get("/api/v1/origins").json()["total"] == 0


def test_eight_permissions_partial_full_revoke_versions_and_authorization_independent(
    client: TestClient, engine, tmp_path: Path
) -> None:
    admin, _fixture, _page_id, entry = _entry_fixture(client, tmp_path)
    reader = register_account(client, "AuthReader")
    target_type, target_id = "entry", entry["id"]
    assert client.get("/api/v1/admin/archive/authorizations").status_code == 401
    assert reader.get("/api/v1/admin/archive/authorizations").status_code == 403
    assert (
        reader.post(
            "/api/v1/admin/archive/authorizations",
            json={
                "target_type": target_type,
                "target_id": target_id,
                "outcome": "granted",
                "permissions": _permissions(digital_save=True),
                "basis_text": "completely fictional unauthorized attempt",
            },
        ).status_code
        == 403
    )
    assert admin.get("/api/v1/admin/archive/authorizations").json()["total"] == 0

    pending = _auth(
        admin,
        target_type,
        target_id,
        {
            "outcome": "pending",
            "permissions": _permissions(),
            "basis_text": "等待权利人确认；尚未取得任何授权。",
        },
    )
    assert pending.status_code == 201, pending.text
    assert pending.json()["status"] == "pending"
    assert pending.json()["version_no"] == 1
    assert set(pending.json()["permissions"]) == set(PERMISSION_KEYS)
    assert not any(pending.json()["permissions"].values())
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{target_id}").json()[
            "authorization_status"
        ]
        == "pending"
    )
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{target_id}").json()["review_status"]
        == "pending"
    )

    partial = _auth(
        admin,
        target_type,
        target_id,
        {
            "outcome": "granted",
            "permissions": _permissions(digital_save=True, internal_view=True),
            "basis_text": "虚构授权：仅数字化保存与内部查看，未同意公开。",
            "basis_reference": "虚构凭证-2026-001",
        },
    )
    assert partial.status_code == 201, partial.text
    p = partial.json()
    assert p["status"] == "partially_granted"
    assert p["version_no"] == 2
    assert p["permissions"] == _permissions(digital_save=True, internal_view=True)
    assert p["basis_reference"] == "虚构凭证-2026-001"
    assert p["recorded_by"]["username"] == "user_admin"
    # 8 项授权不是 4 个旧 scope；只有勾选的两项为 true。
    assert sum(value for value in p["permissions"].values() if value) == 2
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{target_id}").json()[
            "authorization_status"
        ]
        == "granted"
    )
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{target_id}").json()["review_status"]
        == "pending"
    )

    # 未勾权限/待确认勾权限/依据为空/无效目标/过去到期均 422/404。
    assert (
        _auth(
            admin,
            target_type,
            target_id,
            {"outcome": "granted", "permissions": _permissions(), "basis_text": "x"},
        ).status_code
        == 422
    )
    assert (
        _auth(
            admin,
            target_type,
            target_id,
            {
                "outcome": "pending",
                "permissions": _permissions(public_display=True),
                "basis_text": "x",
            },
        ).status_code
        == 422
    )
    assert (
        _auth(
            admin,
            target_type,
            target_id,
            {
                "outcome": "rejected",
                "permissions": _permissions(allow_echo=True),
                "basis_text": "x",
            },
        ).status_code
        == 422
    )
    assert (
        _auth(
            admin,
            target_type,
            target_id,
            {
                "outcome": "granted",
                "permissions": _permissions(digital_save=True),
                "basis_text": "   ",
            },
        ).status_code
        == 422
    )
    assert (
        _auth(
            admin,
            target_type,
            str(uuid.uuid4()),
            {
                "outcome": "granted",
                "permissions": _permissions(digital_save=True),
                "basis_text": "x",
            },
        ).status_code
        == 404
    )
    past_expiry = _auth(
        admin,
        target_type,
        target_id,
        {
            "outcome": "granted",
            "permissions": _permissions(digital_save=True),
            "basis_text": "虚构过去有效期",
            "expires_at": (utc_now() - timedelta(hours=1)).isoformat(),
        },
    )
    assert past_expiry.status_code == 422

    full = _auth(
        admin,
        target_type,
        target_id,
        {
            "outcome": "granted",
            "permissions": {key: True for key in PERMISSION_KEYS},
            "basis_text": "虚构授权：8 项权限全部登记，仅用于 M3 自动化验收。",
        },
    )
    assert full.status_code == 201, full.text
    assert full.json()["status"] == "granted"
    assert full.json()["version_no"] == 3
    assert all(full.json()["permissions"].values())

    # 旧版本不可跨越撤回：v2 不是最新有效版本 → 409；最新 v3 可撤回。
    old_revoke = admin.post(
        f"/api/v1/admin/archive/authorizations/{p['id']}/revoke",
        json={"reason": "虚构：尝试撤回旧版本"},
    )
    assert old_revoke.status_code == 409
    revoked = admin.post(
        f"/api/v1/admin/archive/authorizations/{full.json()['id']}/revoke",
        json={"reason": "虚构：权利人撤回全部授权"},
    )
    assert revoked.status_code == 201, revoked.text
    revoked_body = revoked.json()
    assert revoked_body["status"] == "revoked"
    assert revoked_body["version_no"] == 4
    assert revoked_body["revoked_at"] is not None
    assert revoked_body["revoked_by"]["username"] == "user_admin"
    assert revoked_body["revocation_reason"] == "虚构：权利人撤回全部授权"
    assert all(revoked_body["permissions"].values())  # 保留当时被撤回的权限快照
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{target_id}").json()[
            "authorization_status"
        ]
        == "revoked"
    )
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{target_id}").json()["review_status"]
        == "pending"
    )

    twice = admin.post(
        f"/api/v1/admin/archive/authorizations/{full.json()['id']}/revoke",
        json={"reason": "虚构：重复撤回"},
    )
    assert twice.status_code == 409
    revoked_twice = admin.post(
        f"/api/v1/admin/archive/authorizations/{revoked_body['id']}/revoke",
        json={"reason": "虚构：重复撤回"},
    )
    assert revoked_twice.status_code == 409

    # 撤回后可重新登记，新版本独立生效；不改变审核状态。
    regrant = _auth(
        admin,
        target_type,
        target_id,
        {
            "outcome": "granted",
            "permissions": _permissions(public_display=True, allow_echo=True),
            "basis_text": "虚构：重新授权公开展示与回应，其他 6 项不授权。",
        },
    )
    assert regrant.status_code == 201, regrant.text
    assert regrant.json()["status"] == "partially_granted"
    assert regrant.json()["version_no"] == 5
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{target_id}").json()[
            "authorization_status"
        ]
        == "granted"
    )
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{target_id}").json()["review_status"]
        == "pending"
    )

    records = admin.get(
        f"/api/v1/admin/archive/authorizations?target_type=entry&target_id={target_id}"
    ).json()
    assert records["total"] == 5
    assert [r["version_no"] for r in records["items"]] == [5, 4, 3, 2, 1]
    assert [r["status"] for r in records["items"]] == [
        "partially_granted",
        "revoked",
        "granted",
        "partially_granted",
        "pending",
    ]
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(ArchiveAuthorization)) == 5
        events = db.scalars(
            select(ArchiveAuthorizationEvent).order_by(
                ArchiveAuthorizationEvent.created_at
            )
        ).all()
        assert len(events) == 5  # 4 次登记 + 1 次撤回；旧版本/重复撤回失败不产生事件
        assert sum(1 for event in events if event.action == "revoked") == 1
        assert db.scalar(select(func.count()).select_from(Origin)) == 0
    assert admin.get("/api/v1/origins").json()["total"] == 0


def test_expiry_is_read_time_status_and_expired_cannot_revoke(
    client: TestClient, engine, tmp_path: Path
) -> None:
    admin, _fixture, _page_id, entry = _entry_fixture(client, tmp_path)
    target_id = entry["id"]
    created = _auth(
        admin,
        "entry",
        target_id,
        {
            "outcome": "granted",
            "permissions": _permissions(internal_view=True),
            "basis_text": "虚构：有期限的内部查看授权",
            "expires_at": (utc_now() + timedelta(days=1)).isoformat(),
        },
    )
    assert created.status_code == 201, created.text
    record = created.json()
    assert record["status"] == "partially_granted"
    assert record["expires_at"] is not None
    with Session(engine) as db:
        row = db.get(ArchiveAuthorization, uuid.UUID(record["id"]))
        assert row is not None
        row.expires_at = utc_now() - timedelta(seconds=1)
        db.commit()
    listed = admin.get(
        f"/api/v1/admin/archive/authorizations?target_type=entry&target_id={target_id}"
    ).json()
    assert listed["total"] == 1
    assert listed["items"][0]["status"] == "expired"
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{target_id}").json()[
            "authorization_status"
        ]
        == "expired"
    )
    with Session(engine) as db:
        events = db.scalars(select(ArchiveAuthorizationEvent)).all()
        assert [event.action for event in events] == ["registered", "expired"]
        row = db.get(ArchiveAuthorization, uuid.UUID(record["id"]))
        assert row is not None and row.status == "expired"
    revoke = admin.post(
        f"/api/v1/admin/archive/authorizations/{record['id']}/revoke",
        json={"reason": "虚构：已经到期后不可再撤回"},
    )
    assert revoke.status_code == 409
    # 到期后重新登记是新的有效版本。
    regrant = _auth(
        admin,
        "entry",
        target_id,
        {
            "outcome": "granted",
            "permissions": _permissions(internal_view=True),
            "basis_text": "虚构：重新确认内部查看授权",
        },
    )
    assert regrant.status_code == 201
    assert regrant.json()["version_no"] == 2
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{target_id}").json()[
            "authorization_status"
        ]
        == "granted"
    )
