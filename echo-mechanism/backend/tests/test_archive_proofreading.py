"""M1 档案 OCR 人工校对：不可变原文、草稿、版本恢复、冲突与审计。"""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import (
    ArchivePage,
    ArchiveProofreadRevision,
    ArchiveTextVersion,
    AuditLog,
)
from app.main import create_app
from tests.api_helpers import PASSWORD, login_account, register_account
from tests.archive_helpers import build_fictional_archive, import_payload


def _import_page(client: TestClient, tmp_path: Path, *, use_ocr: bool = True):
    fixture = build_fictional_archive(tmp_path, with_ocr=use_ocr)
    admin = register_account(client, "Admin")
    payload = import_payload(fixture, use_ocr=use_ocr)
    preview = admin.post("/api/v1/admin/archive/imports/preview", json=payload)
    assert preview.status_code == 200, preview.text
    body = preview.json()
    committed = admin.post(
        "/api/v1/admin/archive/imports",
        json={
            **payload,
            "expected_manifest_sha256": body["manifest_sha256"],
            "expected_preview_token": body["preview_token"],
        },
    )
    assert committed.status_code == 201, committed.text
    pages = admin.get("/api/v1/admin/archive/pages").json()
    assert pages["total"] == 1
    return admin, fixture, pages["items"][0]["id"]


def test_imported_proofread_becomes_submitted_v1_and_workspace_is_admin_only(
    client: TestClient,
    engine,
    tmp_path: Path,
) -> None:
    admin, fixture, record_id = _import_page(client, tmp_path)
    path = f"/api/v1/admin/archive/pages/{record_id}/proofreading"

    response = admin.get(path)
    assert response.status_code == 200, response.text
    workspace = response.json()
    assert workspace["head_version_no"] == 1
    assert workspace["draft"] is None
    assert workspace["official"]["version_no"] == 1
    assert workspace["official"]["status"] == "submitted"
    assert workspace["official"]["text"] == fixture["proofread_text"]
    assert workspace["official"]["created_by"]["username"] == "user_admin"
    assert workspace["official"]["notes"].startswith("导入时带入")
    assert workspace["revisions"][0] == workspace["official"]
    assert workspace["official"]["uncertain_marks"] == []
    assert workspace["page"]["ocr_raw"]["text"] == fixture["raw_text"]
    assert workspace["page"]["proofread"]["text"] == fixture["proofread_text"]
    assert workspace["page"]["files"]
    assert workspace["previous_record_id"] is None
    assert workspace["next_record_id"] is None
    assert (workspace["page_position"], workspace["source_page_count"]) == (1, 1)
    # 新导入的既有 OCR 校正先是一条正式版本；它没有自动把页面送审/授权。
    assert workspace["page"]["review_status"] == "pending"
    assert workspace["page"]["authorization_status"] == "missing"
    assert workspace["page"]["visibility"] == "private"

    anonymous = client.get(path)
    assert anonymous.status_code == 401
    reader = register_account(client, "Reader")
    assert reader.get(path).status_code == 403
    assert reader.get(f"/api/v1/admin/archive/pages/{record_id}").status_code == 403
    missing = f"/api/v1/admin/archive/pages/{uuid.uuid4()}/proofreading"
    assert admin.get(missing).status_code == 404

    # 写接口需要 CSRF；缺失时不会新增任何版本。
    no_csrf = admin.post(
        f"{path}/drafts",
        json={"text": "不应保存", "expected_version_no": 1},
        csrf=False,
    )
    assert no_csrf.status_code == 403
    ordinary_write = reader.post(
        f"{path}/drafts",
        json={"text": "不应保存", "expected_version_no": 1},
    )
    assert ordinary_write.status_code == 403
    with Session(engine) as check:
        assert (
            check.scalar(select(func.count()).select_from(ArchiveProofreadRevision))
            == 1
        )


def test_draft_and_submit_keep_raw_immutable_record_author_and_reset_approved_review(
    client: TestClient,
    engine,
    tmp_path: Path,
) -> None:
    admin, fixture, record_id = _import_page(client, tmp_path)
    base = f"/api/v1/admin/archive/pages/{record_id}/proofreading"
    original = admin.get(base).json()
    original_text = original["official"]["text"]
    page_uuid = uuid.UUID(record_id)

    new_text = "第一段人工校对。\n\n第二段保留原始段落。\n第三行仍在。"
    marks = [
        {"text": "校对", "kind": "uncertain"},
        {"text": "看不清的字", "kind": "unreadable"},
    ]
    draft_response = admin.post(
        f"{base}/drafts",
        json={
            "text": new_text,
            "notes": "先保存一份草稿，核对原图后再定。",
            "uncertain_marks": marks,
            "expected_version_no": 1,
        },
    )
    assert draft_response.status_code == 201, draft_response.text
    draft_ws = draft_response.json()
    assert draft_ws["head_version_no"] == 2
    assert draft_ws["draft"]["version_no"] == 2
    assert draft_ws["draft"]["status"] == "draft"
    assert draft_ws["draft"]["text"] == new_text
    assert draft_ws["draft"]["notes"] == "先保存一份草稿，核对原图后再定。"
    assert draft_ws["draft"]["uncertain_marks"] == marks
    assert draft_ws["draft"]["submitted_at"] is None
    assert draft_ws["draft"]["created_by"]["username"] == "user_admin"
    assert draft_ws["official"]["version_no"] == 1
    assert draft_ws["page"]["proofread_status"] == "draft"
    assert draft_ws["page"]["proofread"]["text"] == original_text

    # 草稿不替换当前正式文本，OCR 原始行也不可被覆盖。
    with Session(engine) as check:
        texts = check.scalars(select(ArchiveTextVersion)).all()
        by_kind = {item.kind: item for item in texts}
        assert by_kind["manual_proofread"].text == original_text
        assert by_kind["ocr_raw"].text == fixture["raw_text"]
        page = check.get(ArchivePage, page_uuid)
        assert page is not None and page.proofread_status == "draft"

    # 两个编辑者都基于第 1 版提交；已有第 2 版后，旧基线必须冲突且不落库。
    stale = admin.post(
        f"{base}/submit",
        json={"text": "过期编辑者的内容", "expected_version_no": 1},
    )
    assert stale.status_code == 409
    assert "当前第 2 版" in stale.json()["detail"]
    with Session(engine) as check:
        assert (
            check.scalar(select(func.count()).select_from(ArchiveProofreadRevision))
            == 2
        )

    final_text = new_text + "\n\n最后一段。"
    submitted = admin.post(
        f"{base}/submit",
        json={
            "text": final_text,
            "notes": "已对照原图；看不清的字没有猜补。",
            "uncertain_marks": marks,
            "expected_version_no": 2,
        },
    )
    assert submitted.status_code == 201, submitted.text
    ws = submitted.json()
    assert ws["head_version_no"] == 3
    assert ws["draft"] is None
    assert ws["official"]["version_no"] == 3
    assert ws["official"]["text"] == final_text
    assert ws["official"]["submitted_at"] is not None
    assert ws["official"]["created_by"]["username"] == "user_admin"
    assert ws["page"]["proofread_status"] == "needs_review"
    assert ws["page"]["proofread"]["text"] == final_text
    assert [item["version_no"] for item in ws["revisions"]] == [3, 2, 1]
    # 历史原文和草稿内容保持原样。
    old_versions = {item["version_no"]: item for item in ws["revisions"]}
    assert old_versions[1]["text"] == original_text
    assert old_versions[2]["text"] == new_text
    assert old_versions[1]["status"] == "submitted"
    assert old_versions[2]["status"] == "draft"

    # 已审核页面在正式内容变化后重新进入待审核；草稿保存本身不替换正式内容。
    with Session(engine) as check:
        page = check.get(ArchivePage, page_uuid)
        assert page is not None
        page.review_status = "approved"
        check.commit()
    draft_again = admin.post(
        f"{base}/drafts",
        json={"text": "仅保存中的下一次改动", "expected_version_no": 3},
    )
    assert draft_again.status_code == 201
    assert draft_again.json()["page"]["review_status"] == "approved"
    resubmitted = admin.post(
        f"{base}/submit",
        json={
            "text": final_text + "\n已核对后的补充。",
            "notes": "修改后需要重新审核。",
            "uncertain_marks": [],
            "expected_version_no": 4,
        },
    )
    assert resubmitted.status_code == 201, resubmitted.text
    ws_after = resubmitted.json()
    assert ws_after["page"]["review_status"] == "pending"
    assert ws_after["page"]["proofread_status"] == "done"
    assert ws_after["official"]["version_no"] == 5

    with Session(engine) as check:
        page = check.get(ArchivePage, page_uuid)
        assert page is not None and page.review_status == "pending"
        texts = check.scalars(select(ArchiveTextVersion)).all()
        by_kind = {item.kind: item for item in texts}
        assert by_kind["manual_proofread"].text == final_text + "\n已核对后的补充。"
        assert by_kind["ocr_raw"].text == fixture["raw_text"]
        assert len(check.scalars(select(ArchiveTextVersion)).all()) == 2
        audit = check.scalars(select(AuditLog)).all()
        actions = [item.action for item in audit]
        assert "archive.proofread_draft_saved" in actions
        assert "archive.proofread_submitted" in actions
        proofread_logs = [
            item for item in audit if item.action.startswith("archive.proofread_")
        ]
        for item in proofread_logs:
            dumped = str(item.details)
            assert final_text not in dumped
            assert "核对原图" not in dumped
            assert "看不清" not in dumped


def test_restore_creates_new_official_version_and_rejects_drafts_or_other_pages(
    client: TestClient,
    engine,
    tmp_path: Path,
) -> None:
    admin, fixture, record_id = _import_page(client, tmp_path)
    base = f"/api/v1/admin/archive/pages/{record_id}/proofreading"
    v1 = admin.get(base).json()["official"]
    first_submit = admin.post(
        f"{base}/submit",
        json={
            "text": "第二版：完全虚构的校对文本。\n\n保留换行。",
            "notes": "第二版说明",
            "uncertain_marks": [{"text": "校对", "kind": "uncertain"}],
            "expected_version_no": 1,
        },
    )
    assert first_submit.status_code == 201, first_submit.text
    v2 = first_submit.json()["official"]

    with Session(engine) as check:
        page = check.get(ArchivePage, uuid.UUID(record_id))
        assert page is not None
        page.review_status = "approved"
        check.commit()

    restored = admin.post(
        f"{base}/revisions/{v1['id']}/restore",
        json={"expected_version_no": 2},
    )
    assert restored.status_code == 201, restored.text
    ws = restored.json()
    assert ws["head_version_no"] == 3
    assert ws["official"]["version_no"] == 3
    assert ws["official"]["text"] == fixture["proofread_text"]
    assert ws["official"]["notes"] == "恢复自第 1 版"
    assert ws["official"]["restored_from_revision_id"] == v1["id"]
    assert ws["official"]["restored_from_version_no"] == 1
    assert ws["official"]["created_by"]["username"] == "user_admin"
    assert ws["page"]["review_status"] == "pending"
    assert ws["page"]["proofread_status"] == "done"
    assert ws["revisions"][1]["id"] == v2["id"]
    assert ws["revisions"][1]["text"] == "第二版：完全虚构的校对文本。\n\n保留换行。"
    assert ws["revisions"][2]["text"] == fixture["proofread_text"]
    with Session(engine) as check:
        rows = check.scalars(select(ArchiveProofreadRevision)).all()
        assert len(rows) == 3
        assert rows[0].text != rows[1].text

    # 草稿能被查看和保留，但不能直接当作历史正式版本恢复。
    draft = admin.post(
        f"{base}/drafts",
        json={"text": "第四版只是草稿", "expected_version_no": 3},
    )
    assert draft.status_code == 201
    draft_id = draft.json()["draft"]["id"]
    draft_restore = admin.post(
        f"{base}/revisions/{draft_id}/restore",
        json={"expected_version_no": 4},
    )
    assert draft_restore.status_code == 409
    assert "只能恢复已提交" in draft_restore.json()["detail"]
    with Session(engine) as check:
        assert (
            check.scalar(select(func.count()).select_from(ArchiveProofreadRevision))
            == 4
        )

    # 恢复也会新建版本：历史版本永远不会被改写或删除。
    again = admin.post(
        f"{base}/revisions/{v1['id']}/restore",
        json={"expected_version_no": 4},
    )
    assert again.status_code == 201, again.text
    assert again.json()["official"]["version_no"] == 5
    assert again.json()["official"]["restored_from_version_no"] == 1
    with Session(engine) as check:
        revisions = check.scalars(
            select(ArchiveProofreadRevision).order_by(
                ArchiveProofreadRevision.version_no
            )
        ).all()
        assert [item.version_no for item in revisions] == [1, 2, 3, 4, 5]
        assert revisions[0].text == fixture["proofread_text"]
        assert revisions[3].status == "draft"
        assert revisions[4].restored_from_revision_id == uuid.UUID(v1["id"])

    # 不存在的版本不能通过本页 URL 恢复。
    missing_target = admin.post(
        f"{base}/revisions/{uuid.uuid4()}/restore",
        json={"expected_version_no": 5},
    )
    assert missing_target.status_code == 404


def test_two_editors_saving_from_the_same_version_one_wins_one_conflicts(
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    barrier = Barrier(2)
    with TestClient(create_app(test_settings)) as setup_client:
        admin, _fixture, record_id = _import_page(setup_client, tmp_path)
        email = admin.user["email"]
        path = f"/api/v1/admin/archive/pages/{record_id}/proofreading/drafts"

    def save(text: str) -> int:
        with TestClient(create_app(test_settings)) as local_client:
            actor = login_account(local_client, email, PASSWORD)
            barrier.wait(timeout=10)
            response = actor.post(path, json={"text": text, "expected_version_no": 1})
            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = sorted(
            future.result(timeout=30)
            for future in (
                pool.submit(save, "编辑者甲的草稿"),
                pool.submit(save, "编辑者乙的草稿"),
            )
        )
    assert statuses == [201, 409], statuses
    with TestClient(create_app(test_settings)) as verify_client:
        admin = login_account(verify_client, email, PASSWORD)
        ws = admin.get(f"/api/v1/admin/archive/pages/{record_id}/proofreading").json()
        assert ws["head_version_no"] == 2
        assert ws["draft"]["version_no"] == 2
        assert ws["draft"]["text"] in {"编辑者甲的草稿", "编辑者乙的草稿"}
        assert ws["official"]["version_no"] == 1
        assert ws["page"]["proofread"]["text"] != ws["draft"]["text"]
