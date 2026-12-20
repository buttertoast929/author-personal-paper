"""R4-OCR-1A：单页识别、追加式历史、权限与备份恢复（全部虚构样本/Mock，无付费 API）。"""

from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import PROJECT_ROOT, Settings
from app.db.models import (
    ArchiveOcrRun,
    ArchivePage,
    ArchiveProofreadRevision,
    ArchiveTextVersion,
)
from app.main import create_app
from app.services.ocr.base import OcrProviderError, OcrProviderTimeout
from app.services.ocr.providers.mock import MockOcrProvider
from app.services.ocr.providers.ollama import (
    OllamaVisionProvider,
    clear_availability_cache,
)
from app.services.ocr.schemas import OcrProviderOutput
from tests.api_helpers import register_account
from tests.archive_helpers import build_fictional_archive, fictional_png, import_payload


def _count(engine, model) -> int:
    with Session(engine) as check:
        return int(check.scalar(select(func.count()).select_from(model)) or 0)


def _import_virtual_page(
    admin, test_settings: Settings, root: Path
) -> tuple[dict, dict]:
    fixture = build_fictional_archive(root, with_ocr=False)
    payload = import_payload(fixture, use_ocr=False)
    preview = admin.post("/api/v1/admin/archive/imports/preview", json=payload)
    assert preview.status_code == 200, preview.text
    preview_data = preview.json()
    assert preview_data["new_pages"] == 1
    imported = admin.post(
        "/api/v1/admin/archive/imports",
        json={
            **payload,
            "expected_manifest_sha256": preview_data["manifest_sha256"],
            "expected_preview_token": preview_data["preview_token"],
        },
    )
    assert imported.status_code == 201, imported.text
    assert imported.json()["imported_pages"] == 1
    with Session(create_engine_for(test_settings)) as session:
        page = session.scalar(
            select(ArchivePage).where(ArchivePage.page_id == fixture["page_id"])
        )
        assert page is not None
        detail = admin.get(f"/api/v1/admin/archive/pages/{page.id}")
        assert detail.status_code == 200, detail.text
        return fixture, detail.json()


def create_engine_for(settings: Settings):
    from app.db.session import create_db_engine

    return create_db_engine(settings.database_url)


def _mock_success(text: str, *, marks: list[dict[str, str]] | None = None):
    def fake(self, image_path, **kwargs):
        return OcrProviderOutput(
            provider="mock",
            model="mock-ocr",
            model_version="1",
            prompt_version=None,
            raw_text=text,
            raw_response=None,
            blocks=None,
            uncertain_marks=marks or [],
            confidence=None,
        )

    return fake


def test_single_page_mock_flow_appends_history_and_protects_manual_proofread(
    client: TestClient, engine, test_settings: Settings, tmp_path: Path, monkeypatch
) -> None:
    test_settings.ocr_enable_mock = True
    admin = register_account(client, "OcrAdmin")
    fixture, detail = _import_virtual_page(admin, test_settings, tmp_path / "虚构 甲本")
    page_id = detail["id"]
    assert detail["ocr_raw"] is None
    assert detail["ocr_current"] is None
    assert detail["proofread_status"] == "missing"
    assert detail["review_status"] == "pending"
    assert detail["authorization_status"] == "missing"

    workspace_response = admin.get(
        f"/api/v1/admin/archive/pages/{page_id}/proofreading"
    )
    assert workspace_response.status_code == 200, workspace_response.text
    initial = workspace_response.json()
    assert initial["ocr_runs"] == []
    assert initial["page"]["ocr_raw"] is None
    assert (
        initial["draft"] is None
        and initial["official"] is None
        and initial["revisions"] == []
    )
    providers = {item["key"]: item for item in initial["ocr_providers"]}
    assert providers["mock"]["available"] is True
    assert (
        providers["qwen"]["available"] is False
        and providers["qwen"]["is_external"] is True
    )
    assert providers["qwen"]["model"] == "qwen3-vl-plus"
    assert "glm-4.6v" in providers["glm"]["model"]
    # 只读取工作台不会自动调用识别/产生任何版本。
    assert _count(engine, ArchiveOcrRun) == 0
    assert _count(engine, ArchiveProofreadRevision) == 0

    first = admin.post(
        f"/api/v1/admin/archive/pages/{page_id}/ocr/recognize",
        json={"provider": "mock", "source_type": "page"},
    )
    assert first.status_code == 201, first.text
    first_payload = first.json()
    run1 = first_payload["ocr_runs"][0]
    assert run1["version_no"] == 1
    assert run1["status"] == "succeeded"
    assert run1["provider"] == "mock" and run1["model"] == "mock-ocr"
    assert run1["source_type"] == "page"
    assert run1["raw_text"].startswith("【Mock OCR，仅测试，不是真实识别】")
    assert run1["confidence"] is None
    assert run1["blocks"] is None  # Mock 不伪造坐标/置信度
    assert run1["archive_page_id"] == page_id
    assert run1["input_sha256"] == next(
        file["sha256"] for file in detail["files"] if file["role"] == "page"
    )
    assert first_payload["page"]["ocr_current"]["raw_text"] == run1["raw_text"]
    assert (
        first_payload["page"]["ocr_raw"] is None
    )  # 旧的导入原文通道仍是空，不被 Mock 冒充
    assert first_payload["draft"] is None and first_payload["official"] is None
    assert first_payload["page"]["proofread_status"] == "missing"
    assert _count(engine, ArchiveOcrRun) == 1
    assert _count(engine, ArchiveTextVersion) == 0

    # 用户修改后的文字才进入人工校对版本；OCR 原文保持不变。
    edited = "虚构人工修订正文：已对照图片逐字校对。"
    draft = admin.post(
        f"/api/v1/admin/archive/pages/{page_id}/proofreading/drafts",
        json={
            "text": edited,
            "notes": "人工修改，不是 OCR",
            "uncertain_marks": [],
            "expected_version_no": 0,
            "source_ocr_run_id": run1["id"],
        },
    )
    assert draft.status_code == 201, draft.text
    draft_payload = draft.json()
    assert draft_payload["draft"]["text"] == edited
    assert draft_payload["draft"]["source_ocr_run_id"] == run1["id"]
    assert len(draft_payload["ocr_runs"]) == 1
    submitted = admin.post(
        f"/api/v1/admin/archive/pages/{page_id}/proofreading/submit",
        json={
            "text": edited,
            "notes": "已人工校对",
            "uncertain_marks": [],
            "expected_version_no": draft_payload["head_version_no"],
            "source_ocr_run_id": run1["id"],
        },
    )
    assert submitted.status_code == 201, submitted.text
    final = submitted.json()
    assert final["official"]["text"] == edited
    assert final["official"]["source_ocr_run_id"] == run1["id"]
    assert final["page"]["ocr_current"]["raw_text"] == run1["raw_text"]
    assert final["ocr_runs"][0]["id"] == run1["id"]
    with Session(engine) as check:
        saved_run = check.get(ArchiveOcrRun, __import__("uuid").UUID(run1["id"]))
        assert saved_run is not None and saved_run.raw_text == run1["raw_text"]
        assert saved_run.status == "succeeded"
        assert (
            check.scalar(select(func.count()).select_from(ArchiveProofreadRevision))
            >= 2
        )
        page = check.scalar(
            select(ArchivePage).where(
                ArchivePage.id == __import__("uuid").UUID(page_id)
            )
        )
        assert (
            page is not None
            and page.review_status == "pending"
            and page.authorization_status == "missing"
        )

    exported = admin.get(f"/api/v1/admin/archive/ocr/runs/{run1['id']}/export/mohe")
    assert exported.status_code == 200, exported.text
    mohe = exported.json()
    assert mohe["page_id"] == fixture["page_id"]
    assert mohe["merged_text"] == run1["raw_text"]
    assert mohe["source"].startswith("echo-ocr:mock:")
    assert mohe["blocks"] == []
    assert "bbox" not in json.dumps(mohe["blocks"])

    # 重启/重新构建应用后仍能读取结果和历史（同一测试库，不涉及生产数据）。
    with TestClient(create_app(test_settings)) as restarted:
        reloaded = restarted.get(
            f"/api/v1/admin/archive/pages/{page_id}/proofreading",
            headers={"Cookie": f"echo_session={admin.cookie}"},
        )
        assert reloaded.status_code == 200, reloaded.text
        body = reloaded.json()
        assert body["ocr_runs"][0]["id"] == run1["id"]
        assert body["ocr_runs"][0]["raw_text"] == run1["raw_text"]
        assert body["page"]["ocr_current"]["raw_text"] == run1["raw_text"]


def test_failure_timeout_empty_and_repeat_results_are_all_preserved(
    client: TestClient, engine, test_settings: Settings, tmp_path: Path, monkeypatch
) -> None:
    test_settings.ocr_enable_mock = True
    admin = register_account(client, "OcrHistory")
    _, detail = _import_virtual_page(admin, test_settings, tmp_path / "虚构 乙本")
    page_id = detail["id"]
    plan = iter(
        [
            _mock_success("虚构首次识别：第一版。"),
            lambda self, image_path, **kw: (_ for _ in ()).throw(
                OcrProviderError("mock_failure", "虚构引擎失败")
            ),
            lambda self, image_path, **kw: (_ for _ in ()).throw(OcrProviderTimeout()),
            _mock_success(""),
            _mock_success("虚构后续识别：重新识别第二版。\n第二行。"),
        ]
    )

    def fake(self, image_path, **kwargs):
        return next(plan)(self, image_path, **kwargs)

    monkeypatch.setattr(MockOcrProvider, "recognize", fake)
    url = f"/api/v1/admin/archive/pages/{page_id}/ocr/recognize"

    one = admin.post(url, json={"provider": "mock", "source_type": "page"})
    assert one.status_code == 201, one.text
    assert one.json()["ocr_runs"][0]["version_no"] == 1
    first_id = one.json()["ocr_runs"][0]["id"]

    failed = admin.post(url, json={"provider": "mock", "source_type": "page"})
    assert failed.status_code == 201, failed.text
    failed_payload = failed.json()
    assert failed_payload["ocr_runs"][0]["status"] == "failed"
    assert failed_payload["ocr_runs"][0]["error_type"] == "mock_failure"
    assert failed_payload["ocr_runs"][0]["error_message"] == "虚构引擎失败"
    assert failed_payload["ocr_runs"][0]["raw_text"] == ""
    assert failed_payload["ocr_runs"][1]["id"] == first_id
    assert failed_payload["ocr_runs"][1]["raw_text"] == "虚构首次识别：第一版。"
    assert failed_payload["page"]["ocr_current"]["id"] == first_id

    timeout = admin.post(url, json={"provider": "mock", "source_type": "page"})
    assert timeout.status_code == 201, timeout.text
    timeout_payload = timeout.json()
    assert timeout_payload["ocr_runs"][0]["status"] == "timeout"
    assert timeout_payload["ocr_runs"][0]["error_type"] == "timeout"
    assert timeout_payload["page"]["ocr_current"]["id"] == first_id

    empty = admin.post(url, json={"provider": "mock", "source_type": "page"})
    assert empty.status_code == 201, empty.text
    empty_payload = empty.json()
    assert empty_payload["ocr_runs"][0]["status"] == "succeeded"
    assert empty_payload["ocr_runs"][0]["raw_text"] == ""
    assert empty_payload["page"]["ocr_current"]["version_no"] == 4

    again = admin.post(url, json={"provider": "mock", "source_type": "page"})
    assert again.status_code == 201, again.text
    body = again.json()
    assert [run["version_no"] for run in body["ocr_runs"]] == [5, 4, 3, 2, 1]
    assert [run["status"] for run in body["ocr_runs"]] == [
        "succeeded",
        "succeeded",
        "timeout",
        "failed",
        "succeeded",
    ]
    assert body["page"]["ocr_current"]["version_no"] == 5
    assert (
        body["page"]["ocr_current"]["raw_text"]
        == "虚构后续识别：重新识别第二版。\n第二行。"
    )
    assert body["ocr_runs"][-1]["raw_text"] == "虚构首次识别：第一版。"
    assert _count(engine, ArchiveOcrRun) == 5
    # GET 不触发新识别。
    before = _count(engine, ArchiveOcrRun)
    for _ in range(2):
        read = admin.get(f"/api/v1/admin/archive/pages/{page_id}/proofreading")
        assert read.status_code == 200 and len(read.json()["ocr_runs"]) == 5
    assert _count(engine, ArchiveOcrRun) == before


def test_external_default_closed_confirmation_and_authorization_gates_never_send(
    client: TestClient, engine, test_settings: Settings, tmp_path: Path, monkeypatch
) -> None:
    admin = register_account(client, "OcrGate")
    _, detail = _import_virtual_page(admin, test_settings, tmp_path / "虚构 丙本")
    page_id = detail["id"]
    secret = "sk-synthetic-not-real-secret"
    test_settings.ocr_qwen_api_key = secret
    test_settings.ocr_qwen_model = "qwen3.5-ocr"
    url = f"/api/v1/admin/archive/pages/{page_id}/ocr/recognize"

    def should_not_call(*args, **kwargs):
        raise AssertionError("未获授权/未确认时不得真正请求外部服务")

    monkeypatch.setattr("urllib.request.urlopen", should_not_call)
    # 默认 ECHO_OCR_ENABLE_EXTERNAL=false：即使有测试 Key 也不可用。
    default_closed = admin.post(
        url,
        json={
            "provider": "qwen",
            "source_type": "page",
            "external_confirmed": True,
            "external_processing_basis": "虚构授权依据",
        },
    )
    assert default_closed.status_code == 409, default_closed.text
    assert _count(engine, ArchiveOcrRun) == 0

    test_settings.ocr_enable_external = True
    providers = admin.get("/api/v1/admin/archive/ocr/providers")
    assert providers.status_code == 200
    statuses = {item["key"]: item for item in providers.json()}
    assert statuses["qwen"]["available"] is True
    assert (
        statuses["qwen"]["is_external"] is True
        and statuses["qwen"]["costs_may_apply"] is True
    )
    assert secret not in providers.text
    assert secret not in str(statuses)

    # 没有明确用户确认：拒绝，不发送。
    no_confirm = admin.post(url, json={"provider": "qwen", "source_type": "page"})
    assert no_confirm.status_code == 403, no_confirm.text
    assert "未发送图片" in no_confirm.json()["detail"]
    # 勾了确认/写了依据，但本页没有任何 external_ai 授权：拒绝，不发送、不写识别记录。
    unauthorized = admin.post(
        url,
        json={
            "provider": "qwen",
            "source_type": "page",
            "external_confirmed": True,
            "external_processing_basis": "虚构测试授权依据",
        },
    )
    assert unauthorized.status_code == 403, unauthorized.text
    assert "外部 AI 处理" in unauthorized.json()["detail"]
    assert _count(engine, ArchiveOcrRun) == 0
    assert secret not in unauthorized.text
    unknown = admin.post(url, json={"provider": "任意命令", "source_type": "page"})
    assert unknown.status_code == 409
    assert _count(engine, ArchiveOcrRun) == 0


def test_same_page_id_different_archives_and_source_types_do_not_cross(
    client: TestClient, engine, test_settings: Settings, tmp_path: Path
) -> None:
    test_settings.ocr_enable_mock = True
    admin = register_account(client, "OcrIsolation")
    fixture_a, detail_a = _import_virtual_page(
        admin, test_settings, tmp_path / "虚构 甲漂流本"
    )
    fixture_b = build_fictional_archive(tmp_path / "虚构 乙漂流本", with_ocr=False)
    # 同为“虚构页_001”与同名图片，但两个独立档案的内容哈希不同。
    fixture_b["processed_path"].write_bytes(fictional_png(rgb=(12, 34, 56)))
    fixture_b["region_path"].write_bytes(fictional_png(rgb=(78, 90, 123)))
    payload_b = import_payload(fixture_b, use_ocr=False)
    preview_b = admin.post("/api/v1/admin/archive/imports/preview", json=payload_b)
    assert preview_b.status_code == 200, preview_b.text
    imported_b = admin.post(
        "/api/v1/admin/archive/imports",
        json={
            **payload_b,
            "expected_manifest_sha256": preview_b.json()["manifest_sha256"],
            "expected_preview_token": preview_b.json()["preview_token"],
        },
    )
    assert imported_b.status_code == 201, imported_b.text
    assert imported_b.json()["imported_pages"] == 1
    with Session(engine) as check:
        pages = check.scalars(
            select(ArchivePage)
            .where(ArchivePage.page_id == fixture_a["page_id"])
            .order_by(ArchivePage.created_at)
        ).all()
        assert len(pages) == 2
        page_b = pages[1]
        detail_b = admin.get(f"/api/v1/admin/archive/pages/{page_b.id}").json()
    assert detail_a["id"] != detail_b["id"]
    assert detail_a["page_id"] == detail_b["page_id"] == fixture_a["page_id"]
    region_a = next(item for item in detail_a["files"] if item["role"] == "region")
    original_b = next(item for item in detail_b["files"] if item["role"] == "original")

    r_region = admin.post(
        f"/api/v1/admin/archive/pages/{detail_a['id']}/ocr/recognize",
        json={
            "provider": "mock",
            "source_type": "region",
            "region_file_id": region_a["id"],
        },
    )
    assert r_region.status_code == 201, r_region.text
    assert r_region.json()["page"]["ocr_current"]["source_type"] == "region"
    assert r_region.json()["page"]["ocr_current"]["region_ordinal"] == 1
    assert r_region.json()["page"]["ocr_current"]["archive_file_id"] == region_a["id"]

    r_original = admin.post(
        f"/api/v1/admin/archive/pages/{detail_b['id']}/ocr/recognize",
        json={"provider": "mock", "source_type": "original"},
    )
    assert r_original.status_code == 201, r_original.text
    b_body = r_original.json()
    assert b_body["page"]["ocr_current"]["source_type"] == "original"
    assert b_body["page"]["ocr_current"]["archive_file_id"] == original_b["id"]
    assert b_body["ocr_runs"][0]["archive_page_id"] == detail_b["id"]
    assert b_body["ocr_runs"][0]["page_id"] == fixture_b["page_id"]
    cross_link = admin.post(
        f"/api/v1/admin/archive/pages/{detail_b['id']}/proofreading/drafts",
        json={
            "text": "虚构跨页关联应被拒绝",
            "notes": None,
            "uncertain_marks": [],
            "expected_version_no": 0,
            "source_ocr_run_id": r_region.json()["page"]["ocr_current"]["id"],
        },
    )
    assert cross_link.status_code == 422, cross_link.text
    assert "不属于当前档案页面" in cross_link.json()["detail"]
    with Session(engine) as check:
        first = check.scalars(
            select(ArchiveOcrRun).where(
                ArchiveOcrRun.archive_page_id == __import__("uuid").UUID(detail_a["id"])
            )
        ).all()
        second = check.scalars(
            select(ArchiveOcrRun).where(
                ArchiveOcrRun.archive_page_id == __import__("uuid").UUID(detail_b["id"])
            )
        ).all()
        assert len(first) == 1 and len(second) == 1
        assert first[0].input_sha256 == region_a["sha256"]
        assert second[0].input_sha256 == original_b["sha256"]
        assert first[0].archive_file_id != second[0].archive_file_id
        assert first[0].page_id == second[0].page_id
    # 另一页读取不会看到甲本的识别历史。
    read_a = admin.get(
        f"/api/v1/admin/archive/pages/{detail_a['id']}/proofreading"
    ).json()
    read_b = admin.get(
        f"/api/v1/admin/archive/pages/{detail_b['id']}/proofreading"
    ).json()
    assert (
        len(read_a["ocr_runs"]) == 1
        and read_a["ocr_runs"][0]["archive_file_id"] == region_a["id"]
    )
    assert (
        len(read_b["ocr_runs"]) == 1
        and read_b["ocr_runs"][0]["archive_file_id"] == original_b["id"]
    )


def test_sqlite_backup_carries_new_ocr_table_and_raw_results(
    client: TestClient, test_settings: Settings, tmp_path: Path
) -> None:
    test_settings.ocr_enable_mock = True
    admin = register_account(client, "OcrBackup")
    _, detail = _import_virtual_page(admin, test_settings, tmp_path / "虚构 丁本")
    recognized = admin.post(
        f"/api/v1/admin/archive/pages/{detail['id']}/ocr/recognize",
        json={"provider": "mock", "source_type": "page"},
    )
    assert recognized.status_code == 201
    scripts = PROJECT_ROOT / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from backup_database import create_backup

    result = create_backup(
        test_settings.database_url,
        tmp_path / "虚构 备份目录",
        Path(test_settings.archive_storage_dir),
    )
    assert result.database.is_file() and result.archive_files is not None
    with sqlite3.connect(result.database) as connection:
        assert (
            connection.execute("SELECT count(*) FROM archive_ocr_runs").fetchone()[0]
            == 1
        )
        raw = connection.execute(
            "SELECT raw_text, status FROM archive_ocr_runs"
        ).fetchone()
        assert raw[1] == "succeeded" and raw[0].startswith("【Mock OCR")
    restored = tmp_path / "独立恢复环境"
    restored.mkdir()
    copied = restored / "恢复.db"
    shutil.copy2(result.database, copied)
    with sqlite3.connect(copied) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert (
            connection.execute("SELECT count(*) FROM archive_ocr_runs").fetchone()[0]
            == 1
        )


def test_ollama_structured_result_persists_strict_mohe_json_and_rejects_wrong_page_id(
    client: TestClient, engine, test_settings: Settings, tmp_path: Path, monkeypatch
) -> None:
    admin = register_account(client, "OcrVlm")
    _, detail = _import_virtual_page(admin, test_settings, tmp_path / "虚构 VLM本")
    page_record_id = detail["id"]
    business_page_id = detail["page_id"]
    clear_availability_cache()
    # 不实际调用 Ollama：只 stub 本地 Provider 的可用性与 /api/chat 返回，验证 Echo 服务/严格校验/入库/导出。
    monkeypatch.setattr(
        OllamaVisionProvider, "check_availability", lambda self: (True, None)
    )
    model_result = {
        "page_id": business_page_id,
        "page_type": "mixed",
        "segments": [
            {"idx": 1, "kind": "body", "text": "虚构正文第一行。\n\n虚构正文第二段。"},
            {"idx": 2, "kind": "note", "text": "[便签] 虚构便签。"},
            {"idx": 3, "kind": "image", "text": "[图：虚构的小图]"},
        ],
        "author_guess": "虚构候选作者（未确认）",
        "date_guess": None,
        "date_raw": None,
        "date_precision": "unknown",
        "confidence": "medium",
        "uncertain_chars": 0,
        "issues": [],
    }
    raw = json.dumps(
        {
            "model": "qwen3-vl:4b-instruct-q4_K_M",
            "message": {
                "role": "assistant",
                "content": json.dumps(model_result, ensure_ascii=False),
            },
            "done": True,
            "done_reason": "stop",
        },
        ensure_ascii=False,
    )
    monkeypatch.setattr(
        OllamaVisionProvider, "_post_chat", lambda self, payload: (raw, "200")
    )
    created = admin.post(
        f"/api/v1/admin/archive/pages/{page_record_id}/ocr/recognize",
        json={"provider": "ollama", "source_type": "page"},
    )
    assert created.status_code == 201, created.text
    run = created.json()["ocr_runs"][0]
    assert run["status"] == "succeeded" and run["provider"] == "ollama"
    assert run["prompt_version"] == "mohe_handwriting_zh_v1"
    assert run["confidence"] is None  # 模型自评 medium 不得假冒 numeric/Ocr准确率
    assert run["structured_result"] == model_result
    assert len(run["blocks"]) == 4  # 非空行级 blocks，保留空行于 merged_text/segments
    assert all(
        "bbox" not in block and "bbox_approx" not in block for block in run["blocks"]
    )
    assert (
        run["blocks"][1]["segment_idx"] == 1
        and run["blocks"][1]["segment_line_index"] == 3
    )
    assert (
        run["blocks"][2]["segment_kind"] == "note"
        and run["blocks"][3]["segment_kind"] == "image"
    )
    assert "虚构正文第一行。\n\n虚构正文第二段。" in run["raw_text"]
    assert created.json()["page"]["ocr_current"]["structured_result"] == model_result
    # 旧墨河格式导出：merged_text 非空行与 blocks 一一对应；原始 segments 不丢。
    exported = admin.get(f"/api/v1/admin/archive/ocr/runs/{run['id']}/export/mohe")
    assert exported.status_code == 200, exported.text
    page_json = exported.json()
    assert page_json["segments"] == model_result["segments"]
    assert page_json["merged_text"] == run["raw_text"]
    assert [block["text"] for block in page_json["blocks"]] == [
        line for line in page_json["merged_text"].split("\n") if line.strip()
    ]
    assert (
        page_json["meta"]["model_candidates"]["author_guess"]
        == "虚构候选作者（未确认）"
    )
    assert page_json["meta"]["model_candidates"]["confidence_self_report"] == "medium"
    assert "author" not in page_json["meta"] and "date" not in page_json["meta"]
    assert page_json["meta"]["coordinate_status"] == "model_returned_no_coordinates"

    # 模型返回错误 page_id：整条 run 失败，raw_text 空/structured_result 空，不串到其他页；旧成功 current 保留。
    wrong = {**model_result, "page_id": "另一虚构页"}
    raw_wrong = json.dumps(
        {
            "model": "qwen3-vl:4b-instruct-q4_K_M",
            "message": {
                "role": "assistant",
                "content": json.dumps(wrong, ensure_ascii=False),
            },
            "done": True,
            "done_reason": "stop",
        },
        ensure_ascii=False,
    )
    monkeypatch.setattr(
        OllamaVisionProvider, "_post_chat", lambda self, payload: (raw_wrong, "200")
    )
    rejected = admin.post(
        f"/api/v1/admin/archive/pages/{page_record_id}/ocr/recognize",
        json={"provider": "ollama", "source_type": "page"},
    )
    assert rejected.status_code == 201, rejected.text
    failed_body = rejected.json()
    failed_run = failed_body["ocr_runs"][0]
    assert (
        failed_run["status"] == "failed"
        and failed_run["error_type"] == "model_page_id_mismatch"
    )
    assert failed_run["raw_text"] == "" and failed_run["structured_result"] is None
    assert failed_run["raw_response"] == raw_wrong
    assert failed_run["confidence"] is None
    assert failed_body["ocr_runs"][1]["id"] == run["id"]
    assert failed_body["page"]["ocr_current"]["id"] == run["id"]
