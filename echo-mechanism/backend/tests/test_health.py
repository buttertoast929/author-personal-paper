"""健康检查、接口文档和连通状态测试。"""

from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import Settings
from app.db.schema import CURRENT_SCHEMA_REVISION
from app.main import create_app


def test_health_reports_api_and_database_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "回声机制 API"
    assert payload["version"] == "0.4.0"
    parsed = datetime.fromisoformat(payload["checked_at"])
    assert parsed.tzinfo is not None
    assert payload["database"] == {
        "status": "ok",
        "dialect": "sqlite",
        "schema_revision": CURRENT_SCHEMA_REVISION,
        "detail": None,
    }


def test_root_and_docs_are_available(client: TestClient) -> None:
    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["docs"] == "/docs"

    docs = client.get("/docs")
    assert docs.status_code == 200
    assert "swagger" in docs.text.lower()

    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    paths = set(schema.json()["paths"])
    assert {
        "/api/v1/health",
        "/api/v1/auth/register",
        "/api/v1/auth/login",
        "/api/v1/origins",
        "/api/v1/origins/{origin_id}/echoes",
        "/api/v1/admin/overview",
        "/api/v1/pool",
        "/api/v1/pool/rules",
        "/api/v1/pool/on-this-day",
        "/api/v1/admin/discovery/weights",
        "/api/v1/admin/archive/imports/preview",
        "/api/v1/admin/archive/files/{file_id}",
    } <= paths


def test_health_rejects_database_without_migrations(database_url: str) -> None:
    settings = Settings(environment="test", database_url=database_url)
    app = create_app(settings)
    with TestClient(app) as test_client:
        response = test_client.get("/api/v1/health")

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["database"]["status"] == "error"
    assert (
        payload["database"]["detail"]
        == "数据库暂时不可用或尚未完成初始化，请检查服务端日志。"
    )
    assert "Traceback" not in response.text
    assert database_url not in response.text


def test_health_rejects_outdated_schema_revision(
    client: TestClient, engine: object
) -> None:
    with engine.begin() as connection:  # type: ignore[attr-defined]
        connection.execute(
            text("UPDATE alembic_version SET version_num = :revision"),
            {"revision": "0000_outdated"},
        )

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["database"]["schema_revision"] == "0000_outdated"
    assert "数据库迁移版本" in payload["database"]["detail"]


def test_cors_allows_only_configured_local_frontend(client: TestClient) -> None:
    allowed = client.get("/api/v1/health", headers={"Origin": "http://127.0.0.1:5173"})
    assert allowed.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"

    denied = client.get(
        "/api/v1/health", headers={"Origin": "https://untrusted.example.test"}
    )
    assert "access-control-allow-origin" not in denied.headers

    preflight = client.options(
        "/api/v1/pool/preferences",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "PUT",
            "Access-Control-Request-Headers": "content-type,x-csrf-token",
        },
    )
    assert preflight.status_code == 200
    assert (
        preflight.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
    )
    assert "PUT" in preflight.headers.get("access-control-allow-methods", "")
