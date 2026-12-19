"""M4 条目→原声生成/关联已有原声/来源快照与统一公开权限闸门（临时 SQLite，虚构）。"""

from __future__ import annotations

import uuid
from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.enums import (
    AuthorizationRecordStatus,
    AuthorizationScope,
    ModerationStatus,
    Visibility,
)
from app.db.models import (
    ArchiveAuthorization,
    ArchiveEntryOriginLink,
    Authorization,
    Origin,
    utc_now,
)
from app.services.access import materialize_publications, publicly_visible_origin
from tests.api_helpers import register_account
from tests.test_archive_entries import _assign, _collection, _setup_admin_page
from tests.test_archive_governance import _auth, _permissions, _review


def _approved_entry(client: TestClient, tmp_path: Path, *, permission_overrides=None):
    admin, fixture, page_id = _setup_admin_page(client, tmp_path)
    collection = _collection(client, admin, "M4 虚构原声测试漂流本")
    _assign(admin, collection["id"], page_id)
    created = admin.post(
        "/api/v1/admin/archive/entries",
        json={
            "collection_id": collection["id"],
            "entry_type": "letter",
            "author_display_name": "作者不详（M4 虚构）",
            "sources": [{"archive_page_id": page_id}],
        },
    )
    assert created.status_code == 201, created.text
    entry = created.json()
    approved = _review(admin, "entry", entry["id"], "approved", "虚构 M4 审核通过")
    assert approved.status_code == 201, approved.text
    flags = permission_overrides or _permissions(
        generate_origin=True, public_display=True
    )
    auth = _auth(
        admin,
        "entry",
        entry["id"],
        {
            "outcome": "granted",
            "permissions": flags,
            "basis_text": "虚构 M4 授权：仅用于自动化验收的档案转原声。",
            "basis_reference": "虚构-M4-AUTH-001",
        },
    )
    assert auth.status_code == 201, auth.text
    return admin, fixture, page_id, entry, auth.json()


def test_preview_and_generate_private_draft_with_provenance_and_permission_blockers(
    client: TestClient, engine, tmp_path: Path
) -> None:
    admin, fixture, page_id = _setup_admin_page(client, tmp_path)
    collection = _collection(client, admin, "M4 虚构原声测试漂流本")
    _assign(admin, collection["id"], page_id)
    created = admin.post(
        "/api/v1/admin/archive/entries",
        json={
            "collection_id": collection["id"],
            "entry_type": "letter",
            "author_display_name": "作者不详（M4 虚构）",
            "sources": [{"archive_page_id": page_id}],
        },
    )
    entry = created.json()
    reader = register_account(client, "OriginReader")
    assert (
        client.get(
            f"/api/v1/admin/archive/entries/{entry['id']}/origin-preview"
        ).status_code
        == 401
    )
    assert (
        reader.get(
            f"/api/v1/admin/archive/entries/{entry['id']}/origin-preview"
        ).status_code
        == 403
    )
    assert (
        reader.post(
            f"/api/v1/admin/archive/entries/{entry['id']}/generate-origin",
            json={"title": "无权限请求", "is_anonymous": True},
        ).status_code
        == 403
    )
    preview = admin.get(
        f"/api/v1/admin/archive/entries/{entry['id']}/origin-preview"
    ).json()
    assert preview["eligible"] is False
    assert any("审核通过" in item for item in preview["blockers"])
    assert preview["linked"] is None
    blocked_review = admin.post(
        f"/api/v1/admin/archive/entries/{entry['id']}/generate-origin",
        json={"title": "不应生成", "is_anonymous": True},
    )
    assert blocked_review.status_code == 409
    assert "审核通过" in blocked_review.json()["detail"]

    assert (
        _review(admin, "entry", entry["id"], "approved", "虚构 M4 审核通过").status_code
        == 201
    )
    preview = admin.get(
        f"/api/v1/admin/archive/entries/{entry['id']}/origin-preview"
    ).json()
    assert preview["eligible"] is False
    assert any("授权" in item for item in preview["blockers"])
    no_generate = _auth(
        admin,
        "entry",
        entry["id"],
        {
            "outcome": "granted",
            "permissions": _permissions(public_display=True),
            "basis_text": "虚构：只有公开展示，没有生成原声",
        },
    )
    assert no_generate.status_code == 201
    preview = admin.get(
        f"/api/v1/admin/archive/entries/{entry['id']}/origin-preview"
    ).json()
    assert preview["eligible"] is False
    assert any("生成原声" in item for item in preview["blockers"])
    assert (
        admin.post(
            f"/api/v1/admin/archive/entries/{entry['id']}/generate-origin",
            json={"title": "不应生成", "is_anonymous": True},
        ).status_code
        == 409
    )

    granted = _auth(
        admin,
        "entry",
        entry["id"],
        {
            "outcome": "granted",
            "permissions": _permissions(generate_origin=True),
            "basis_text": "虚构：允许生成原声草稿",
            "basis_reference": "虚构-M4-AUTH-002",
        },
    )
    assert granted.status_code == 201
    preview = admin.get(
        f"/api/v1/admin/archive/entries/{entry['id']}/origin-preview"
    ).json()
    assert preview["eligible"] is True, preview
    assert preview["linked"] is None
    assert preview["review_status"] == "approved"
    assert preview["authorization"]["version_no"] == 2
    assert preview["default_body"] == entry["proofread_text"]
    assert preview["default_is_anonymous"] is True
    assert preview["warnings"]

    no_csrf = admin.post(
        f"/api/v1/admin/archive/entries/{entry['id']}/generate-origin",
        json={"title": "不应生成", "is_anonymous": True},
        csrf=False,
    )
    assert no_csrf.status_code == 403
    generated = admin.post(
        f"/api/v1/admin/archive/entries/{entry['id']}/generate-origin",
        json={"title": "虚构生成的原声草稿", "is_anonymous": True},
    )
    assert generated.status_code == 201, generated.text
    link = generated.json()
    assert link["relation_type"] == "generated"
    assert link["origin_title"] == "虚构生成的原声草稿"
    assert link["origin_is_anonymous"] is True
    assert link["origin_visibility"] == "private"
    assert link["origin_moderation_status"] == "pending"
    assert link["origin_authorization_status"] == "missing"
    assert link["authorization_version_no"] == 2
    snapshot = link["provenance_snapshot"]
    assert snapshot["entry_code"] == entry["entry_code"]
    assert snapshot["collection_title"] == "M4 虚构原声测试漂流本"
    assert snapshot["sources"][0]["archive_page_code"] == fixture["page_id"]
    assert snapshot["sources"][0]["proofread_version_no"] == 1
    assert snapshot["authorization"]["basis_reference"] == "虚构-M4-AUTH-002"
    assert snapshot["authorization"]["permissions"]["generate_origin"] is True
    assert snapshot["origin_id"] == link["origin_id"]

    origin = admin.get(f"/api/v1/origins/{link['origin_id']}")
    assert origin.status_code == 200, origin.text
    assert origin.json()["title"] == "虚构生成的原声草稿"
    assert origin.json()["body"] == entry["proofread_text"]
    assert origin.json()["management"]["visibility"] == "private"
    assert origin.json()["is_anonymous"] is True
    assert admin.get("/api/v1/origins").json()["total"] == 0  # 私有草稿不进入公开列表
    preview = admin.get(
        f"/api/v1/admin/archive/entries/{entry['id']}/origin-preview"
    ).json()
    assert preview["eligible"] is False
    assert preview["linked"]["origin_id"] == link["origin_id"]
    assert (
        admin.post(
            f"/api/v1/admin/archive/entries/{entry['id']}/generate-origin",
            json={"title": "不应重复生成", "is_anonymous": True},
        ).status_code
        == 409
    )
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Origin)) == 1
        assert db.scalar(select(func.count()).select_from(ArchiveEntryOriginLink)) == 1
    assert client.get("/api/v1/origins").json()["total"] == 0


def test_link_existing_origin_prevents_duplicates_and_public_link_requires_public_display(
    client: TestClient, engine, tmp_path: Path
) -> None:
    admin, fixture, page_id, entry, _auth_record = _approved_entry(
        client,
        tmp_path,
        permission_overrides=_permissions(generate_origin=True, public_display=True),
    )
    existing = admin.post(
        "/api/v1/origins",
        json={
            "title": "已有虚构原声",
            "body": "已有虚构原声正文，只能由所有者自己管理。",
        },
    )
    assert existing.status_code == 201, existing.text
    origin_id = existing.json()["id"]
    linked = admin.post(
        f"/api/v1/admin/archive/entries/{entry['id']}/link-origin",
        json={"origin_id": origin_id},
    )
    assert linked.status_code == 201, linked.text
    body = linked.json()
    assert body["relation_type"] == "linked"
    assert body["origin_title"] == "已有虚构原声"
    assert (
        body["provenance_snapshot"]["sources"][0]["archive_page_code"]
        == fixture["page_id"]
    )
    assert admin.get(f"/api/v1/origins/{origin_id}").status_code == 200
    assert admin.get(f"/api/v1/origins/{origin_id}").json()["title"] == "已有虚构原声"
    candidates = admin.get("/api/v1/admin/archive/origin-candidates").json()
    candidate = next(item for item in candidates["items"] if item["id"] == origin_id)
    assert candidate["linked_to_entry"] is True
    links = admin.get("/api/v1/admin/archive/origin-links").json()
    assert links["total"] == 1
    assert links["items"][0]["origin_id"] == origin_id
    # 已关联原声不能再关联另一个条目。
    another = admin.post(
        "/api/v1/admin/archive/entries",
        json={
            "collection_id": entry["collection_id"],
            "entry_type": "handwritten_note",
            "author_display_name": "另一位虚构作者",
            "sources": [{"archive_page_id": page_id}],
        },
    )
    assert another.status_code == 201
    another_id = another.json()["id"]
    assert (
        _review(
            admin, "entry", another_id, "approved", "虚构第二条审核通过"
        ).status_code
        == 201
    )
    assert (
        _auth(
            admin,
            "entry",
            another_id,
            {
                "outcome": "granted",
                "permissions": _permissions(generate_origin=True, public_display=True),
                "basis_text": "虚构第二条授权",
            },
        ).status_code
        == 201
    )
    dup_origin = admin.post(
        f"/api/v1/admin/archive/entries/{another_id}/link-origin",
        json={"origin_id": origin_id},
    )
    assert dup_origin.status_code == 409
    # 公开原声需要档案条目有效的「公开展示」授权。
    third = admin.post(
        "/api/v1/admin/archive/entries",
        json={
            "collection_id": entry["collection_id"],
            "entry_type": "handwritten_note",
            "author_display_name": "第三位虚构作者",
            "sources": [{"archive_page_id": page_id}],
        },
    )
    third_id = third.json()["id"]
    assert (
        _review(admin, "entry", third_id, "approved", "虚构第三条审核通过").status_code
        == 201
    )
    assert (
        _auth(
            admin,
            "entry",
            third_id,
            {
                "outcome": "granted",
                "permissions": _permissions(generate_origin=True),
                "basis_text": "虚构第三条：只可生成原声，不可公开展示",
            },
        ).status_code
        == 201
    )
    public_origin = admin.post(
        "/api/v1/origins",
        json={
            "title": "已有公开草稿原声",
            "body": "虚构公开原声",
            "visibility": "public",
        },
    )
    assert public_origin.status_code == 201, public_origin.text
    public_id = public_origin.json()["id"]
    conflict = admin.post(
        f"/api/v1/admin/archive/entries/{third_id}/link-origin",
        json={"origin_id": public_id},
    )
    assert conflict.status_code == 409
    assert "公开展示" in conflict.json()["detail"]
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(ArchiveEntryOriginLink)) == 1
        assert db.scalar(select(func.count()).select_from(Origin)) == 2
    assert admin.get("/api/v1/admin/archive/origin-candidates").json()["total"] == 2


def test_revoking_or_expiring_archive_authorization_hides_linked_public_origin(
    client: TestClient, engine, tmp_path: Path
) -> None:
    admin, _fixture, _page_id, entry, auth_record = _approved_entry(client, tmp_path)
    reader = register_account(client, "RevokeReader")
    generated = admin.post(
        f"/api/v1/admin/archive/entries/{entry['id']}/generate-origin",
        json={"title": "虚构公开闭环测试", "is_anonymous": False},
    )
    assert generated.status_code == 201, generated.text
    origin_id = uuid.UUID(generated.json()["origin_id"])
    # 仅用于测试：模拟该原声已经走完自身审核、公开授权、计划到达公开条件。
    with Session(engine) as db:
        origin = db.get(Origin, origin_id)
        assert origin is not None
        origin.visibility = Visibility.PUBLIC.value
        origin.moderation_status = ModerationStatus.APPROVED.value
        origin.authorization_status = "granted"
        origin.publish_at = utc_now() - timedelta(seconds=1)
        db.add(
            Authorization(
                origin_id=origin_id,
                scope=AuthorizationScope.PUBLIC_DISPLAY.value,
                status=AuthorizationRecordStatus.GRANTED.value,
                grantor_user_id=uuid.UUID(admin.user["id"]),
                recorded_by_user_id=uuid.UUID(admin.user["id"]),
                granted_at=utc_now(),
            )
        )
        db.flush()
        materialize_publications(db, utc_now())
        assert publicly_visible_origin(db, origin) is True
        assert origin.published_at is not None
        db.commit()
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 200
    assert client.get("/api/v1/origins").json()["total"] == 1

    revoked = admin.post(
        f"/api/v1/admin/archive/authorizations/{auth_record['id']}/revoke",
        json={"reason": "虚构：权利人撤回档案授权"},
    )
    assert revoked.status_code == 201, revoked.text
    with Session(engine) as db:
        origin = db.get(Origin, origin_id)
        assert origin is not None
        assert origin.published_at is None
        assert publicly_visible_origin(db, origin) is False
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 404
    assert client.get("/api/v1/origins").json()["total"] == 0
    assert reader.get(f"/api/v1/origins/{origin_id}").status_code == 404
    assert reader.get(f"/api/v1/origins/{origin_id}/echoes").status_code == 404
    admin_history = admin.get(
        f"/api/v1/admin/archive/authorizations?target_type=entry&target_id={entry['id']}"
    ).json()
    assert admin_history["items"][0]["id"] == revoked.json()["id"]
    assert admin_history["items"][0]["status"] == "revoked"
    assert admin_history["items"][0]["revocation_reason"] == "虚构：权利人撤回档案授权"
    assert admin.get(f"/api/v1/origins/{origin_id}").status_code == 200

    regrant = _auth(
        admin,
        "entry",
        entry["id"],
        {
            "outcome": "granted",
            "permissions": _permissions(generate_origin=True, public_display=True),
            "basis_text": "虚构：重新确认公开展示授权",
        },
    )
    assert regrant.status_code == 201
    with Session(engine) as db:
        origin = db.get(Origin, origin_id)
        assert origin is not None
        materialize_publications(db, utc_now())
        assert publicly_visible_origin(db, origin) is True
        assert origin.published_at is not None
        db.commit()
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 200
    # 过期也按读取/物化时判定：过期后同样立即不可公开。
    with Session(engine) as db:
        row = db.get(ArchiveAuthorization, uuid.UUID(regrant.json()["id"]))
        assert row is not None
        row.expires_at = utc_now() - timedelta(seconds=1)
        db.commit()
    listed = admin.get(
        f"/api/v1/admin/archive/authorizations?target_type=entry&target_id={entry['id']}"
    ).json()
    assert listed["items"][0]["status"] == "expired"
    with Session(engine) as db:
        origin = db.get(Origin, origin_id)
        assert origin is not None
        assert publicly_visible_origin(db, origin) is False
        assert origin.published_at is None
    assert client.get(f"/api/v1/origins/{origin_id}").status_code == 404


def test_generated_archive_origin_can_save_visibility_edit_without_falsifying_source(
    client: TestClient, tmp_path: Path
) -> None:
    admin, _fixture, _page_id, entry, _auth_record = _approved_entry(client, tmp_path)
    generated = admin.post(
        f"/api/v1/admin/archive/entries/{entry['id']}/generate-origin",
        json={"title": "虚构档案来源编辑回归", "is_anonymous": False},
    )
    assert generated.status_code == 201, generated.text
    origin_id = generated.json()["origin_id"]
    payload = {
        "title": "虚构档案来源编辑回归",
        "body": entry["proofread_text"],
        "source_type": "archive_import",
        "visibility": "public",
        "is_anonymous": False,
        "content_time_precision": "unknown",
        "content_created_year": None,
        "content_created_month": None,
        "content_created_day": None,
        "publish_at": None,
        "tag_names": [],
    }
    saved = admin.patch(f"/api/v1/origins/{origin_id}", json=payload)
    assert saved.status_code == 200, saved.text
    assert saved.json()["management"]["visibility"] == "public"
    # 已生成的档案来源不可在编辑表单里伪装成普通原声来源，也不可把普通来源伪装成档案来源。
    forged = admin.patch(
        f"/api/v1/origins/{origin_id}", json={**payload, "source_type": "user_text"}
    )
    assert forged.status_code == 409
    assert (
        admin.get(f"/api/v1/origins/{origin_id}").json()["source_type"]
        == "archive_import"
    )
