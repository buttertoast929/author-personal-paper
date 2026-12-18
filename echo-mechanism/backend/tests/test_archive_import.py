"""阶段 4 北秋漂流本档案导入：只使用虚构图片、虚构 manifest 与虚构 OCR。"""

from __future__ import annotations

import copy
import hashlib
import json
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import (
    ArchiveFile,
    ArchiveImportFailure,
    ArchivePage,
    ArchiveSource,
    ArchiveTextVersion,
    AuditLog,
    Origin,
)
from tests.api_helpers import register_account
from tests.archive_helpers import (
    build_fictional_archive,
    fictional_png,
    import_payload,
)


def _count(engine: Engine, model) -> int:
    with Session(engine) as check:
        return int(check.scalar(select(func.count()).select_from(model)) or 0)


def _preview(admin, payload: dict) -> dict:
    response = admin.post("/api/v1/admin/archive/imports/preview", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def _commit(admin, payload: dict, preview: dict):
    return admin.post(
        "/api/v1/admin/archive/imports",
        json={
            **payload,
            "expected_manifest_sha256": preview["manifest_sha256"],
            "expected_preview_token": preview["preview_token"],
        },
    )


def test_preview_is_read_only_and_import_keeps_archive_private(
    client: TestClient,
    engine: Engine,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    fixture = build_fictional_archive(
        tmp_path, with_ocr=True, with_error=True, with_missing=True
    )
    admin = register_account(client, "Admin")
    payload = import_payload(fixture, use_ocr=True)
    storage_root = Path(test_settings.archive_storage_dir)

    preview_response = admin.post("/api/v1/admin/archive/imports/preview", json=payload)
    assert preview_response.status_code == 200, preview_response.text
    preview = preview_response.json()
    assert preview["manifest_name"] == "manifest.json"
    assert preview["manifest_version"] == "1.0"
    assert preview["total_pages"] == 3
    assert preview["new_pages"] == 1
    assert preview["duplicate_pages"] == 0
    assert preview["failed_pages"] == 2
    assert len(preview["preview_token"]) == 64
    assert str(tmp_path) not in preview_response.text
    assert preview["pages"] == [
        {
            "page_index": 1,
            "page_id": fixture["page_id"],
            "source_file": "虚构 页 001.png",
            "page_type": "text",
            "classification_confidence": 0.65,
            "region_count": 1,
            "proofread_status": "done",
            "historical_date": {
                "precision": "day",
                "year": 1952,
                "month": 3,
                "day": 12,
            },
            "upstream_auth_label": "公开",
            "status": "new",
            "existing_page_record_id": None,
        }
    ]
    failures = {item["error_code"]: item for item in preview["failures"]}
    assert set(failures) == {"upstream_error", "processed_missing"}
    assert failures["upstream_error"]["page_id"] == "坏页_002"
    assert failures["upstream_error"]["stage"] == "preprocess"
    assert "<输入目录>" in failures["upstream_error"]["message"]
    assert failures["processed_missing"]["page_id"] == "缺页_003"
    assert failures["processed_missing"]["stage"] == "output"

    # 预览绝不写库/写文件，也不改原图。
    for model in (
        ArchiveSource,
        ArchivePage,
        ArchiveFile,
        ArchiveTextVersion,
        ArchiveImportFailure,
    ):
        assert _count(engine, model) == 0
    assert not storage_root.exists()
    assert fixture["original_path"].read_bytes() == fixture["original_bytes"]

    imported = _commit(admin, payload, preview)
    assert imported.status_code == 201, imported.text
    payload_out = imported.json()
    assert payload_out["manifest_pages"] == 3
    assert payload_out["imported_pages"] == 1
    assert payload_out["duplicate_pages"] == 0
    assert payload_out["failed_pages"] == 2
    assert len(payload_out["failures"]) == 2
    assert str(tmp_path) not in imported.text

    with Session(engine) as check:
        source = check.scalar(select(ArchiveSource))
        assert source is not None
        assert source.operator_user_id == uuid.UUID(admin.user["id"])
        assert source.manifest_pages == 3
        assert source.imported_pages == 1
        assert source.failed_pages == 2
        pages = check.scalars(select(ArchivePage)).all()
        assert len(pages) == 1
        page = pages[0]
        assert page.page_id == fixture["page_id"]
        assert page.source_file == "虚构 页 001.png"
        assert page.processed_file == "pages/虚构 页 001.png"
        assert page.page_type == "text"
        assert page.proofread_status == "done"
        assert page.review_status == "pending"
        assert page.authorization_status == "missing"
        assert page.visibility == "private"
        assert page.historical_time_precision == "day"
        assert (page.historical_year, page.historical_month, page.historical_day) == (
            1952,
            3,
            12,
        )
        assert page.upstream_ocr_status == "pending"
        assert page.upstream_manual_review_status == "pending"
        assert page.upstream_authorization_status == "pending"
        # 上游 auth_level 只是参考标签，不构成 Echo Mechanism 的授权。
        assert page.upstream_auth_label == "公开"
        assert page.authorization_status == "missing"

        files = check.scalars(
            select(ArchiveFile).order_by(ArchiveFile.role, ArchiveFile.ordinal)
        ).all()
        by_role = {item.role: item for item in files}
        assert set(by_role) == {"original", "page", "region"}
        assert (
            by_role["original"].sha256
            == hashlib.sha256(fixture["original_bytes"]).hexdigest()
        )
        assert (
            by_role["page"].sha256
            == hashlib.sha256(fixture["processed_bytes"]).hexdigest()
        )
        assert (
            by_role["region"].sha256
            == hashlib.sha256(fixture["region_bytes"]).hexdigest()
        )
        assert (
            by_role["region"].box_x,
            by_role["region"].box_y,
            by_role["region"].box_width,
            by_role["region"].box_height,
        ) == (4, 5, 20, 24)
        assert by_role["region"].ordinal == 1
        assert by_role["original"].media_type == "image/png"
        for item in files:
            assert str(tmp_path) not in item.storage_key
            assert (storage_root / item.storage_key).read_bytes() == (
                fixture["original_bytes"]
                if item.role == "original"
                else fixture["processed_bytes"]
                if item.role == "page"
                else fixture["region_bytes"]
            )

        texts = check.scalars(select(ArchiveTextVersion)).all()
        by_kind = {item.kind: item for item in texts}
        assert set(by_kind) == {"ocr_raw", "manual_proofread"}
        assert by_kind["ocr_raw"].text == fixture["raw_text"]
        assert by_kind["ocr_raw"].engine == "fictional-ocr-engine-v1"
        assert by_kind["ocr_raw"].blocks[0]["raw_qwen"] == fixture["raw_text"]
        assert by_kind["manual_proofread"].text == fixture["proofread_text"]
        assert by_kind["manual_proofread"].external_status == "done"

        failure_rows = check.scalars(
            select(ArchiveImportFailure).order_by(ArchiveImportFailure.page_index)
        ).all()
        assert [item.error_code for item in failure_rows] == [
            "upstream_error",
            "processed_missing",
        ]
        for item in failure_rows:
            assert str(tmp_path) not in item.message
            assert (
                "<输入目录>" in item.message or item.error_code == "processed_missing"
            )

        audit = check.scalar(
            select(AuditLog).where(AuditLog.action == "archive.imported")
        )
        assert audit is not None
        assert audit.details is not None
        assert audit.details["imported_pages"] == 1
        assert audit.details["failed_pages"] == 2
        assert fixture["raw_text"] not in str(audit.details)
        assert fixture["proofread_text"] not in str(audit.details)

    assert fixture["original_path"].read_bytes() == fixture["original_bytes"]
    # 独立档案默认私有，不是 Origin，也不会出现在回声池。
    assert _count(engine, Origin) == 0
    assert client.get("/api/v1/pool").json()["total"] == 0
    assert client.get("/api/v1/origins").json()["total"] == 0

    detail = admin.get(f"/api/v1/admin/archive/pages/{page.id}")
    assert detail.status_code == 200, detail.text
    assert str(tmp_path) not in detail.text
    detail_payload = detail.json()
    assert detail_payload["visibility"] == "private"
    assert detail_payload["authorization_status"] == "missing"
    assert detail_payload["manifest_name"] == "manifest.json"
    assert len(detail_payload["files"]) == 3
    assert detail_payload["ocr_raw"]["text"] == fixture["raw_text"]
    assert detail_payload["proofread"]["text"] == fixture["proofread_text"]

    original_file = admin.get(f"/api/v1/admin/archive/files/{by_role['original'].id}")
    assert original_file.status_code == 200
    assert original_file.headers["content-type"] == "image/png"
    assert original_file.content == fixture["original_bytes"]


def test_reimport_is_deduplicated_and_changed_manifest_creates_new_version(
    client: TestClient, engine: Engine, tmp_path: Path
) -> None:
    fixture = build_fictional_archive(tmp_path)
    admin = register_account(client, "Admin")
    payload = import_payload(fixture)
    first_preview = _preview(admin, payload)
    assert _commit(admin, payload, first_preview).status_code == 201
    assert _count(engine, ArchivePage) == 1

    second_preview = _preview(admin, payload)
    assert second_preview["new_pages"] == 0
    assert second_preview["duplicate_pages"] == 1
    assert second_preview["failed_pages"] == 0
    assert second_preview["pages"][0]["status"] == "duplicate"
    assert second_preview["pages"][0]["existing_page_record_id"] is not None
    second_import = _commit(admin, payload, second_preview)
    assert second_import.status_code == 201
    assert second_import.json()["imported_pages"] == 0
    assert second_import.json()["duplicate_pages"] == 1
    assert _count(engine, ArchivePage) == 1
    assert _count(engine, ArchiveSource) == 2

    # 同 manifest 摘要下把文件换掉：不自动覆盖，也不悄悄生成第二个版本。
    fixture["processed_path"].write_bytes(fictional_png(rgb=(17, 33, 55)))
    changed_file_preview = _preview(admin, payload)
    assert changed_file_preview["new_pages"] == 0
    assert changed_file_preview["duplicate_pages"] == 0
    assert changed_file_preview["failed_pages"] == 1
    assert (
        changed_file_preview["failures"][0]["error_code"]
        == "page_changed_without_manifest_change"
    )
    assert _count(engine, ArchivePage) == 1

    # 重新生成 manifest 后，相同 page_id 的新内容允许作为新版本追加，旧版保留。
    manifest_document = copy.deepcopy(fixture["manifest"])
    manifest_document["description"] = "虚构测试清单 v2（文件内容已变化）"
    fixture["manifest_path"].write_text(
        json.dumps(manifest_document, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    version_preview = _preview(admin, payload)
    assert version_preview["new_pages"] == 1
    assert version_preview["duplicate_pages"] == 0
    assert version_preview["failed_pages"] == 0
    assert _commit(admin, payload, version_preview).status_code == 201
    assert _count(engine, ArchivePage) == 2
    # 没有传入 OCR 数据目录：不伪造原文，校对状态是 missing，审核/授权仍待处理。
    with Session(engine) as check:
        pages = check.scalars(
            select(ArchivePage).order_by(ArchivePage.created_at)
        ).all()
        assert len({page.page_id for page in pages}) == 1
        assert all(page.proofread_status == "missing" for page in pages)
        assert all(page.visibility == "private" for page in pages)
        assert check.scalar(select(func.count()).select_from(ArchiveTextVersion)) == 0


def test_validation_requires_admin_csrf_and_matching_preview(
    client: TestClient,
    engine: Engine,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    fixture = build_fictional_archive(tmp_path)
    admin = register_account(client, "Admin")
    other = register_account(client, "Other")
    payload = import_payload(fixture)
    preview_url = "/api/v1/admin/archive/imports/preview"
    import_url = "/api/v1/admin/archive/imports"

    assert client.post(preview_url, json=payload).status_code == 401
    assert other.post(preview_url, json=payload).status_code == 403
    assert (
        admin.request("POST", preview_url, csrf=False, json=payload).status_code == 403
    )
    assert (
        other.post(
            import_url,
            json={
                **payload,
                "expected_manifest_sha256": "0" * 64,
                "expected_preview_token": "0" * 64,
            },
        ).status_code
        == 403
    )

    bad_json = tmp_path / "坏的manifest.json"
    bad_json.write_text("{这不是JSON", encoding="utf-8")
    invalid = admin.post(
        preview_url,
        json={"manifest_path": str(bad_json), "output_dir": str(fixture["output_dir"])},
    )
    assert invalid.status_code == 422
    assert "JSON" in invalid.json()["detail"]

    document = copy.deepcopy(fixture["manifest"])
    document["version"] = "2.0"
    fixture["manifest_path"].write_text(
        json.dumps(document, ensure_ascii=False), encoding="utf-8"
    )
    unsupported = admin.post(preview_url, json=payload)
    assert unsupported.status_code == 422
    assert "版本" in unsupported.json()["detail"]

    document = copy.deepcopy(fixture["manifest"])
    del document["pages"][0]["processed_file"]
    fixture["manifest_path"].write_text(
        json.dumps(document, ensure_ascii=False), encoding="utf-8"
    )
    malformed = admin.post(preview_url, json=payload)
    assert malformed.status_code == 422
    assert "第 1 个页面" in malformed.json()["detail"]
    assert "processed_file" in malformed.json()["detail"]
    for model in (ArchiveSource, ArchivePage, ArchiveFile, ArchiveImportFailure):
        assert _count(engine, model) == 0
    assert not Path(test_settings.archive_storage_dir).exists()

    # 恢复一份有效 manifest 后，检查确认必须对应刚预览的内容。
    fixture["manifest_path"].write_text(
        json.dumps(fixture["manifest"], ensure_ascii=False), encoding="utf-8"
    )
    good_preview = _preview(admin, payload)
    bad_sha = admin.post(
        import_url,
        json={
            **payload,
            "expected_manifest_sha256": "0" * 64,
            "expected_preview_token": good_preview["preview_token"],
        },
    )
    assert bad_sha.status_code == 409
    bad_token = admin.post(
        import_url,
        json={
            **payload,
            "expected_manifest_sha256": good_preview["manifest_sha256"],
            "expected_preview_token": "0" * 64,
        },
    )
    assert bad_token.status_code == 409
    assert _count(engine, ArchiveSource) == 0

    # 预览后改动文件，旧预览令牌/摘要不得用来导入。
    fixture["processed_path"].write_bytes(fictional_png(rgb=(1, 2, 3)))
    stale = _commit(admin, payload, good_preview)
    assert stale.status_code == 409
    assert _count(engine, ArchiveSource) == 0
    fresh_preview = _preview(admin, payload)
    assert _commit(admin, payload, fresh_preview).status_code == 201


def test_conflicts_bad_paths_and_outside_sources_are_isolated_failures(
    client: TestClient, engine: Engine, test_settings: Settings, tmp_path: Path
) -> None:
    fixture = build_fictional_archive(tmp_path)
    admin = register_account(client, "Admin")
    payload = import_payload(fixture)
    main_page = copy.deepcopy(fixture["manifest"]["pages"][0])
    duplicate_one = copy.deepcopy(main_page)
    duplicate_one["page_id"] = "重复页"
    duplicate_two = copy.deepcopy(duplicate_one)
    traversal = copy.deepcopy(main_page)
    traversal["page_id"] = "越界页"
    traversal["processed_file"] = "../逃逸页面.png"
    outside_path = tmp_path / "外部 图片.png"
    outside_path.write_bytes(fictional_png(rgb=(44, 55, 66)))
    outside = copy.deepcopy(main_page)
    outside["page_id"] = "外部原图"
    outside["source_file"] = str(outside_path)
    fixture["manifest"]["pages"] = [
        main_page,
        duplicate_one,
        duplicate_two,
        traversal,
        outside,
    ]
    fixture["manifest_path"].write_text(
        json.dumps(fixture["manifest"], ensure_ascii=False, indent=2), encoding="utf-8"
    )

    preview = _preview(admin, payload)
    assert preview["total_pages"] == 5
    assert preview["new_pages"] == 1
    assert preview["duplicate_pages"] == 0
    assert preview["failed_pages"] == 4
    codes = sorted(item["error_code"] for item in preview["failures"])
    assert codes == sorted(
        [
            "duplicate_page_id",
            "duplicate_page_id",
            "invalid_output_path",
            "source_outside_input",
        ]
    )
    assert all("越界" not in (item["message"] or "") for item in preview["failures"])
    # 绝对路径和不安全相对路径不得出现在响应中。
    assert str(tmp_path) not in json.dumps(preview, ensure_ascii=False)

    imported = _commit(admin, payload, preview)
    assert imported.status_code == 201, imported.text
    assert imported.json()["imported_pages"] == 1
    assert imported.json()["failed_pages"] == 4
    assert _count(engine, ArchivePage) == 1
    assert _count(engine, ArchiveImportFailure) == 4
    assert _count(engine, ArchiveFile) == 3
    with Session(engine) as check:
        page = check.scalar(select(ArchivePage))
        assert page is not None and page.page_id == fixture["page_id"]
        assert all(
            role == "original" or role == "page" or role == "region"
            for role in check.scalars(select(ArchiveFile.role)).all()
        )
        failures = check.scalars(select(ArchiveImportFailure)).all()
        assert all(fixture["page_id"] != item.page_id for item in failures)
    assert str(tmp_path) not in imported.text


def test_archive_read_and_file_endpoints_require_admin(
    client: TestClient, tmp_path: Path, engine: Engine
) -> None:
    fixture = build_fictional_archive(tmp_path, with_ocr=True)
    admin = register_account(client, "Admin")
    other = register_account(client, "Other")
    payload = import_payload(fixture, use_ocr=True)
    preview = _preview(admin, payload)
    imported = _commit(admin, payload, preview)
    assert imported.status_code == 201
    source_id = imported.json()["id"]

    with Session(engine) as check:
        page = check.scalar(select(ArchivePage))
        file = check.scalar(select(ArchiveFile).where(ArchiveFile.role == "original"))
        assert page is not None and file is not None
        record_id = str(page.id)
        file_id = str(file.id)

    for url in (
        f"/api/v1/admin/archive/pages/{record_id}",
        "/api/v1/admin/archive/pages",
        "/api/v1/admin/archive/imports",
        f"/api/v1/admin/archive/imports/{source_id}",
        f"/api/v1/admin/archive/files/{file_id}",
    ):
        assert client.get(url).status_code == 401
        assert other.get(url).status_code == 403

    pages = admin.get("/api/v1/admin/archive/pages")
    assert pages.status_code == 200
    assert pages.json()["total"] == 1
    assert str(tmp_path) not in pages.text
    sources = admin.get("/api/v1/admin/archive/imports")
    assert sources.status_code == 200
    assert sources.json()["items"][0]["imported_pages"] == 1
    assert str(tmp_path) not in sources.text
    detail = admin.get(f"/api/v1/admin/archive/imports/{source_id}")
    assert detail.status_code == 200
    assert detail.json()["failures"] == []
    original = admin.get(f"/api/v1/admin/archive/files/{file_id}")
    assert original.status_code == 200
    assert original.content == fixture["original_bytes"]
    assert "no-store" in original.headers["cache-control"]


def test_invalid_historical_date_fails_only_that_page(
    client: TestClient, engine: Engine, tmp_path: Path
) -> None:
    fixture = build_fictional_archive(tmp_path, with_ocr=True)
    admin = register_account(client, "Admin")
    annotation_path = (
        fixture["ocr_data_dir"] / "annotations" / f"{fixture['page_id']}.json"
    )
    annotation = json.loads(annotation_path.read_text(encoding="utf-8"))
    annotation["meta"]["date"] = "2023-02-30"
    annotation_path.write_text(
        json.dumps(annotation, ensure_ascii=False), encoding="utf-8"
    )
    payload = import_payload(fixture, use_ocr=True)
    preview = _preview(admin, payload)
    assert preview["new_pages"] == 0
    assert preview["failed_pages"] == 1
    assert preview["failures"][0]["error_code"] == "historical_date_invalid"
    assert preview["failures"][0]["stage"] == "ocr"
    assert _count(engine, ArchivePage) == 0


def test_ocr_archive_snapshot_supplies_proofread_when_working_annotation_gone(
    client: TestClient, engine: Engine, tmp_path: Path
) -> None:
    """ocr_proof 的已归档导出快照仍是人工校对来源；缺工作稿时不能丢掉校对结果。"""

    fixture = build_fictional_archive(tmp_path, with_ocr=True)
    admin = register_account(client, "Admin")
    page_id = fixture["page_id"]
    annotation_path = fixture["ocr_data_dir"] / "annotations" / f"{page_id}.json"
    snapshot = json.loads(annotation_path.read_text(encoding="utf-8"))
    snapshot["archived_at"] = "2026-01-03T04:05:06"
    snapshot["kind"] = "bundle"
    snapshot["image"] = f"{page_id}.png"
    snapshot.pop("updated_at", None)
    archived_path = (
        fixture["ocr_data_dir"] / "archives" / "batch_001" / f"{page_id}.json"
    )
    archived_path.parent.mkdir(parents=True, exist_ok=True)
    archived_path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    annotation_path.unlink()

    payload = import_payload(fixture, use_ocr=True)
    preview = _preview(admin, payload)
    assert preview["new_pages"] == 1
    assert preview["failed_pages"] == 0
    assert preview["pages"][0]["proofread_status"] == "done"
    assert _commit(admin, payload, preview).status_code == 201

    with Session(engine) as check:
        texts = {
            item.kind: item for item in check.scalars(select(ArchiveTextVersion)).all()
        }
        assert set(texts) == {"ocr_raw", "manual_proofread"}
        proofread = texts["manual_proofread"]
        assert proofread.text == fixture["proofread_text"]
        assert proofread.external_status == "done"
        assert proofread.engine == "ocr_proof_archive"
        assert proofread.upstream_updated_at == "2026-01-03T04:05:06"
