"""M2 漂流本、内容条目、多页/多分区来源与私有边界（全部虚构数据）。"""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.enums import (
    ArchiveFileRole,
    ArchiveProofreadRevisionStatus,
    ArchiveTextKind,
)
from app.db.models import (
    ArchiveEntry,
    ArchiveEntrySource,
    ArchiveFile,
    ArchivePage,
    ArchiveProofreadRevision,
    ArchiveTextVersion,
    Origin,
    utc_now,
)
from tests.api_helpers import register_account
from tests.archive_helpers import build_fictional_archive, import_payload


def _setup_admin_page(client: TestClient, tmp_path: Path):
    fixture = build_fictional_archive(tmp_path, with_ocr=True)
    admin = register_account(client, "Admin")
    payload = import_payload(fixture, use_ocr=True)
    preview = admin.post("/api/v1/admin/archive/imports/preview", json=payload)
    assert preview.status_code == 200, preview.text
    preview_body = preview.json()
    committed = admin.post(
        "/api/v1/admin/archive/imports",
        json={
            **payload,
            "expected_manifest_sha256": preview_body["manifest_sha256"],
            "expected_preview_token": preview_body["preview_token"],
        },
    )
    assert committed.status_code == 201, committed.text
    pages = admin.get("/api/v1/admin/archive/pages").json()["items"]
    assert len(pages) == 1
    return admin, fixture, pages[0]["id"]


def _add_second_page_and_region(engine, admin_id: str):
    with Session(engine) as db:
        first = db.scalar(select(ArchivePage))
        assert first is not None
        region2 = ArchiveFile(
            archive_page_id=first.id,
            role=ArchiveFileRole.REGION.value,
            ordinal=2,
            display_name="regions/虚构页_001_r02.png",
            storage_key="f" * 64,
            sha256="f" * 64,
            size_bytes=200,
            media_type="image/png",
            box_x=60,
            box_y=80,
            box_width=120,
            box_height=140,
        )
        second = ArchivePage(
            source_id=first.source_id,
            page_id="虚构页_002",
            content_fingerprint="9" * 64,
            source_file="虚构 页 002.png",
            processed_file="pages/虚构 页 002.png",
            page_type="text",
            region_source="manual",
            proofread_status="done",
        )
        db.add_all([region2, second])
        db.flush()
        db.add_all(
            [
                ArchiveFile(
                    archive_page_id=second.id,
                    role=ArchiveFileRole.REGION.value,
                    ordinal=1,
                    display_name="regions/虚构页_002_r01.png",
                    storage_key="e" * 64,
                    sha256="e" * 64,
                    size_bytes=201,
                    media_type="image/png",
                    box_x=10,
                    box_y=12,
                    box_width=100,
                    box_height=110,
                ),
                ArchiveTextVersion(
                    archive_page_id=second.id,
                    kind=ArchiveTextKind.OCR_RAW.value,
                    text="第二页 OCR 原文\n第二页第二行",
                ),
                ArchiveTextVersion(
                    archive_page_id=second.id,
                    kind=ArchiveTextKind.MANUAL_PROOFREAD.value,
                    text="第二页人工校对文字\n\n第二段",
                ),
                ArchiveProofreadRevision(
                    archive_page_id=second.id,
                    version_no=1,
                    status=ArchiveProofreadRevisionStatus.SUBMITTED.value,
                    text="第二页人工校对文字\n\n第二段",
                    notes="虚构第二页校对",
                    uncertain_marks=[],
                    created_by_user_id=uuid.UUID(admin_id),
                    submitted_at=utc_now(),
                ),
            ]
        )
        db.commit()
        second_region = db.scalar(
            select(ArchiveFile).where(
                ArchiveFile.archive_page_id == second.id,
                ArchiveFile.role == ArchiveFileRole.REGION.value,
            )
        )
        assert second_region is not None
        return str(region2.id), str(second.id), str(second_region.id)


def _collection(client, admin, title="虚构漂流本") -> dict:
    response = admin.post(
        "/api/v1/admin/archive/collections",
        json={"title": title, "description": "只用于自动化测试的虚构漂流本"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _assign(admin, collection_id: str, page_id: str) -> dict:
    response = admin.post(
        f"/api/v1/admin/archive/collections/{collection_id}/pages/{page_id}"
    )
    assert response.status_code == 200, response.text
    return response.json()


def _first_region_id(collection_detail: dict) -> str:
    for page in collection_detail["pages"]:
        for file in page["files"]:
            if file["role"] == "region":
                return file["id"]
    raise AssertionError("no region")


def test_collections_assignment_permissions_and_counts(
    client: TestClient, tmp_path: Path
) -> None:
    admin, fixture, page_id = _setup_admin_page(client, tmp_path)
    reader = register_account(client, "Reader")
    assert client.get("/api/v1/admin/archive/collections").status_code == 401
    assert reader.get("/api/v1/admin/archive/collections").status_code == 403
    assert reader.get("/api/v1/admin/archive/entries").status_code == 403
    assert admin.get("/api/v1/admin/archive/collections").json()["total"] == 0

    no_csrf = admin.post(
        "/api/v1/admin/archive/collections", json={"title": "不应创建"}, csrf=False
    )
    assert no_csrf.status_code == 403
    forbidden = reader.post(
        "/api/v1/admin/archive/collections", json={"title": "不应创建"}
    )
    assert forbidden.status_code == 403
    assert admin.get("/api/v1/admin/archive/collections").json()["total"] == 0

    collection = _collection(client, admin)
    cid = collection["id"]
    assert collection["title"] == "虚构漂流本"
    assert collection["page_count"] == 0 and collection["entry_count"] == 0
    assert collection["created_by"]["username"] == "user_admin"
    patched = admin.patch(
        f"/api/v1/admin/archive/collections/{cid}",
        json={"title": "虚构漂流本·改名", "description": "仍然虚构"},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["title"] == "虚构漂流本·改名"
    assert patched.json()["description"] == "仍然虚构"

    assigned = _assign(admin, cid, page_id)
    assert assigned["message"] == "页面已归入漂流本。"
    detail = assigned["collection"]
    assert detail["page_count"] == 1 and detail["entry_count"] == 0
    assert [item["id"] for item in detail["pages"]] == [page_id]
    assert any(file["role"] == "region" for file in detail["pages"][0]["files"])
    assert detail["pages"][0]["page_id"] == fixture["page_id"]
    # 幂等分配同一漂流本，不产生重复关联。
    again = _assign(admin, cid, page_id)
    assert again["collection"]["page_count"] == 1

    other = _collection(client, admin, "另一本虚构漂流本")
    conflict = admin.post(
        f"/api/v1/admin/archive/collections/{other['id']}/pages/{page_id}"
    )
    assert conflict.status_code == 409
    assert "另一本漂流本" in conflict.json()["detail"]

    removed = admin.delete(f"/api/v1/admin/archive/collections/{cid}/pages/{page_id}")
    assert removed.status_code == 200, removed.text
    assert removed.json()["collection"]["page_count"] == 0
    after = admin.get(f"/api/v1/admin/archive/collections/{cid}").json()
    assert after["page_count"] == 0
    # 未归属页面不会出现在任何漂流本详情里；原页面仍存在（未被删除）。
    assert (
        admin.get(f"/api/v1/admin/archive/collections/{other['id']}").json()["pages"]
        == []
    )
    still_page = admin.get(f"/api/v1/admin/archive/pages/{page_id}")
    assert still_page.status_code == 200
    assert admin.get("/api/v1/admin/archive/imports").json()["total"] == 1
    assert reader.get(f"/api/v1/admin/archive/pages/{page_id}").status_code == 403
    assert client.get(f"/api/v1/admin/archive/collections/{cid}").status_code == 401


def test_entry_supports_multiple_regions_multiple_pages_and_author_is_not_auto_bound(
    client: TestClient, engine, tmp_path: Path
) -> None:
    admin, fixture, page1_id = _setup_admin_page(client, tmp_path)
    region2_id, page2_id, second_region_id = _add_second_page_and_region(
        engine, admin.user["id"]
    )
    reader = register_account(client, "Reader")
    collection = _collection(client, admin)
    cid = collection["id"]
    first_detail = _assign(admin, cid, page1_id)["collection"]
    region1_id = _first_region_id(first_detail)
    _assign(admin, cid, page2_id)
    detail = admin.get(f"/api/v1/admin/archive/collections/{cid}").json()
    assert len(detail["pages"]) == 2
    assert [item["page_id"] for item in detail["pages"]] == ["虚构页_001", "虚构页_002"]
    region_ids = {
        f["id"]
        for page in detail["pages"]
        if page["id"] == page1_id
        for f in page["files"]
        if f["role"] == "region"
    }
    assert {region1_id, region2_id} <= region_ids

    payload = {
        "collection_id": cid,
        "entry_type": "letter",
        "author_display_name": reader.user["display_name"],
        # 与某个现实用户同名，但没显式 author_user_id：不得自动绑定。
        "historical_date": {
            "precision": "month",
            "year": 1952,
            "month": 3,
            "day": None,
        },
        "notes": "虚构跨页条目；不推测作者身份。",
        "usage_scope": "内部整理备注，不是授权",
        "sources": [
            {"archive_page_id": page1_id, "region_file_id": region1_id},
            {"archive_page_id": page1_id, "region_file_id": region2_id},
            {"archive_page_id": page2_id},
        ],
    }
    created = admin.post("/api/v1/admin/archive/entries", json=payload)
    assert created.status_code == 201, created.text
    entry = created.json()
    assert entry["entry_code"].startswith("ARC-")
    assert entry["collection_id"] == cid
    assert entry["collection_title"] == "虚构漂流本"
    assert entry["entry_type"] == "letter"
    assert entry["author_user_id"] is None
    assert entry["historical_date"] == {
        "precision": "month",
        "year": 1952,
        "month": 3,
        "day": None,
    }
    assert entry["review_status"] == "pending"
    assert entry["authorization_status"] == "missing"
    assert len(entry["sources"]) == 3
    assert sorted(s["region_ordinal"] or 0 for s in entry["sources"]) == [0, 1, 2]
    assert [s["archive_page_code"] for s in entry["sources"]] == [
        "虚构页_001",
        "虚构页_001",
        "虚构页_002",
    ]
    assert all(s["proofread_version_no"] == 1 for s in entry["sources"])
    assert all(s["proofread_revision_id"] for s in entry["sources"])
    assert fixture["raw_text"] in entry["raw_text"]
    assert "第二页 OCR 原文" in entry["raw_text"]
    assert fixture["proofread_text"] in entry["proofread_text"]
    assert "第二页人工校对文字" in entry["proofread_text"]
    assert entry["notes"] == "虚构跨页条目；不推测作者身份。"
    assert entry["usage_scope"] == "内部整理备注，不是授权"
    assert admin.get("/api/v1/origins").json()["total"] == 0
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Origin)) == 0
        assert db.scalar(select(func.count()).select_from(ArchiveEntry)) == 1
        assert db.scalar(select(func.count()).select_from(ArchiveEntrySource)) == 3

    # 同一页、不同作者的另一条目：只是显式选择现实账号并保留独立状态。
    second = admin.post(
        "/api/v1/admin/archive/entries",
        json={
            "collection_id": cid,
            "entry_code": "虚构-手工编号-01",
            "entry_type": "handwritten_note",
            "author_display_name": "另一位虚构作者",
            "author_user_id": reader.user["id"],
            "historical_date": {
                "precision": "unknown",
                "year": None,
                "month": None,
                "day": None,
            },
            "raw_text": "手工填写的原始文字快照",
            "proofread_text": "手工填写的校对文字快照\n保留换行",
            "sources": [{"archive_page_id": page1_id, "region_file_id": region1_id}],
        },
    )
    assert second.status_code == 201, second.text
    second_entry = second.json()
    assert second_entry["entry_code"] == "虚构-手工编号-01"
    assert second_entry["author_user_id"] == reader.user["id"]
    assert second_entry["raw_text"] == "手工填写的原始文字快照"
    assert second_entry["proofread_text"] == "手工填写的校对文字快照\n保留换行"
    assert second_entry["authorization_status"] == "missing"
    assert second_entry["review_status"] == "pending"
    assert (
        admin.get(f"/api/v1/admin/archive/collections/{cid}").json()["entry_count"] == 2
    )
    listed = admin.get(f"/api/v1/admin/archive/entries?collection_id={cid}").json()
    assert listed["total"] == 2
    assert {item["id"] for item in listed["items"]} == {entry["id"], second_entry["id"]}
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{entry['id']}").json()["raw_text"]
        == entry["raw_text"]
    )
    assert reader.get(f"/api/v1/admin/archive/entries/{entry['id']}").status_code == 403
    assert client.get(f"/api/v1/admin/archive/entries/{entry['id']}").status_code == 401

    # 重复编号/未知作者/非本漂流本来源/重复来源/非分区图片都拒绝。
    duplicate = admin.post(
        "/api/v1/admin/archive/entries",
        json={**payload, "entry_code": "虚构-手工编号-01"},
    )
    assert duplicate.status_code == 409
    bad_user = admin.post(
        "/api/v1/admin/archive/entries",
        json={**payload, "author_user_id": str(uuid.uuid4())},
    )
    assert bad_user.status_code == 422
    bad_page = admin.post(
        "/api/v1/admin/archive/entries",
        json={**payload, "sources": [{"archive_page_id": str(uuid.uuid4())}]},
    )
    assert bad_page.status_code == 422
    wrong_region = admin.post(
        "/api/v1/admin/archive/entries",
        json={
            **payload,
            "sources": [
                {"archive_page_id": page1_id, "region_file_id": second_region_id}
            ],
        },
    )
    assert wrong_region.status_code == 422
    with Session(engine) as db:
        region_file = db.get(ArchiveFile, uuid.UUID(region2_id))
        assert region_file is not None
        region_page = db.get(ArchivePage, region_file.archive_page_id)
        assert region_page is not None and str(region_page.id) == page1_id
    duplicate_source = admin.post(
        "/api/v1/admin/archive/entries",
        json={
            **payload,
            "sources": [
                {"archive_page_id": page1_id, "region_file_id": region1_id},
                {"archive_page_id": page1_id, "region_file_id": region1_id},
            ],
        },
    )
    assert duplicate_source.status_code == 422


def test_update_sources_resets_review_but_not_authorization_and_page_removal_is_blocked(
    client: TestClient, engine, tmp_path: Path
) -> None:
    admin, _fixture, page_id = _setup_admin_page(client, tmp_path)
    collection = _collection(client, admin)
    cid = collection["id"]
    detail = _assign(admin, cid, page_id)["collection"]
    region_id = _first_region_id(detail)
    created = admin.post(
        "/api/v1/admin/archive/entries",
        json={
            "collection_id": cid,
            "entry_type": "mixed",
            "author_display_name": "作者不详",
            "sources": [{"archive_page_id": page_id, "region_file_id": region_id}],
        },
    )
    assert created.status_code == 201, created.text
    entry = created.json()
    entry_id = entry["id"]
    with Session(engine) as db:
        row = db.get(ArchiveEntry, uuid.UUID(entry_id))
        assert row is not None
        row.review_status = "approved"
        row.authorization_status = "granted"
        db.commit()

    updated = admin.patch(
        f"/api/v1/admin/archive/entries/{entry_id}",
        json={
            "entry_type": "long_text",
            "author_display_name": "作者不详（已改）",
            "author_user_id": None,
            "historical_date": {
                "precision": "year",
                "year": 1998,
                "month": None,
                "day": None,
            },
            "raw_text": "更新后的原始文字快照",
            "proofread_text": "更新后的校对文字快照\n第二行",
            "notes": "修改后应重审",
            "usage_scope": "仅内部整理",
            "sources": [{"archive_page_id": page_id}],
        },
    )
    assert updated.status_code == 200, updated.text
    changed = updated.json()
    assert changed["entry_type"] == "long_text"
    assert changed["author_display_name"] == "作者不详（已改）"
    assert changed["raw_text"] == "更新后的原始文字快照"
    assert changed["proofread_text"] == "更新后的校对文字快照\n第二行"
    assert changed["review_status"] == "pending"
    # 授权状态不由条目编辑/校对自动授予或重置；M3 才管理独立授权。
    assert changed["authorization_status"] == "granted"
    assert len(changed["sources"]) == 1
    assert changed["sources"][0]["region_file_id"] is None
    with Session(engine) as db:
        sources = db.scalars(select(ArchiveEntrySource)).all()
        assert len(sources) == 1
        assert sources[0].region_file_id is None
        assert sources[0].proofread_revision_id is not None

    # 已被条目引用的页面不能直接从漂流本移出；拒绝后关系/条目仍在。
    blocked = admin.delete(f"/api/v1/admin/archive/collections/{cid}/pages/{page_id}")
    assert blocked.status_code == 409
    assert "内容条目的来源" in blocked.json()["detail"]
    detail_after = admin.get(f"/api/v1/admin/archive/collections/{cid}").json()
    assert detail_after["page_count"] == 1 and len(detail_after["entries"]) == 1
    assert (
        admin.get(f"/api/v1/admin/archive/entries/{entry_id}").json()["entry_code"]
        == entry["entry_code"]
    )
