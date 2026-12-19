"""通过现有正式 HTTP API 为独立环境写入演示账号；模式 B 再创建完整虚构漂流本。

只接受由 manage_demo 设置的三项隔离环境变量（数据库、附件目录、会话 Cookie），
不连接正式 .env 数据库，不写真实资料，不调用外部 AI/OCR。
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from .fictional_book import (
    ADMIN_ACCOUNT,
    DISPLAY,
    ECHOES,
    ENTRIES,
    ORIGINS,
    PAGES,
    PARTICIPANTS,
    clean_page_text,
    raw_region_text,
)

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


class ApiUser:
    def __init__(
        self,
        client: TestClient,
        app: Any,
        cookie_name: str,
        user: dict[str, Any],
        cookie: str,
        csrf: str,
    ) -> None:
        self.client = client
        self.app = app
        self.cookie_name = cookie_name
        self.user = user
        self.cookie = cookie
        self.csrf = csrf

    def request(self, method: str, path: str, **kwargs: Any):
        headers = dict(kwargs.pop("headers", {}))
        headers["Cookie"] = f"{self.cookie_name}={self.cookie}"
        if method.upper() not in {"GET", "HEAD", "OPTIONS"}:
            headers["X-CSRF-Token"] = self.csrf
        response = self.client.request(method, path, headers=headers, **kwargs)
        if response.status_code == 429:
            # 种子的一次性进程内调用集中在同一秒，复用产品限流器但清空本进程计数后重试；
            # 不修改产品限流策略、不修改 DB。
            self.app.state.rate_limiter._events.clear()
            response = self.client.request(method, path, headers=headers, **kwargs)
        if response.status_code >= 400:
            raise RuntimeError(
                f"API {method} {path} -> {response.status_code}: {response.text[:800]}"
            )
        return response

    def get(self, path: str, **kwargs: Any):
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any):
        return self.request("POST", path, **kwargs)

    def patch(self, path: str, **kwargs: Any):
        return self.request("PATCH", path, **kwargs)


def _register(
    client: TestClient, app: Any, cookie_name: str, password: str
) -> dict[str, ApiUser]:
    users: dict[str, ApiUser] = {}
    accounts = [ADMIN_ACCOUNT, *PARTICIPANTS]
    for account in accounts:
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": account["email"],
                "username": account["username"],
                "display_name": account["display_name"],
                "password": password,
            },
        )
        if response.status_code == 429:
            app.state.rate_limiter._events.clear()
            response = client.post(
                "/api/v1/auth/register",
                json={
                    "email": account["email"],
                    "username": account["username"],
                    "display_name": account["display_name"],
                    "password": password,
                },
            )
        if response.status_code != 201:
            raise RuntimeError(
                f"register {account['key']} failed: {response.status_code} {response.text[:500]}"
            )
        payload = response.json()
        cookie = response.cookies.get(cookie_name)
        if not cookie:
            raise RuntimeError("register did not set session cookie")
        client.cookies.clear()
        users[account["key"]] = ApiUser(
            client, app, cookie_name, payload["user"], cookie, payload["csrf_token"]
        )
    return users


def _auth_payload(permissions: dict[str, bool], basis: str, ref: str) -> dict[str, Any]:
    return {
        "target_type": "entry",
        "target_id": "",
        "outcome": "granted",
        "permissions": permissions,
        "basis_text": basis,
        "basis_reference": ref,
    }


def _permissions(keys: list[str]) -> dict[str, bool]:
    all_keys = [
        "digital_save",
        "internal_view",
        "public_display",
        "generate_origin",
        "allow_echo",
        "allow_recommendation",
        "allow_download",
        "external_ai",
    ]
    return {k: k in keys for k in all_keys}


def _sqlite_counts(database_url: str) -> dict[str, int]:
    path = database_url.removeprefix("sqlite:///")
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        tables = [
            "users",
            "archive_pages",
            "archive_proofread_revisions",
            "archive_entries",
            "archive_entry_sources",
            "archive_reviews",
            "archive_authorizations",
            "archive_entry_origin_links",
            "origins",
            "authorizations",
            "echoes",
        ]
        result: dict[str, int] = {}
        for table in tables:
            try:
                result[table] = conn.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]
            except sqlite3.OperationalError:
                result[table] = -1
        return result
    finally:
        conn.close()


def _summary_from_db(database_url: str) -> dict[str, int]:
    counts = _sqlite_counts(database_url)
    return counts


def seed_mode(
    mode: str, fixture_dir: Path, accounts_path: Path, summary_path: Path
) -> dict[str, Any]:
    from app.core.config import Settings
    from app.main import create_app

    settings = Settings()
    if settings.environment != "development":
        raise RuntimeError("演示环境必须显式设置 ECHO_ENVIRONMENT=development")
    if "demo" not in settings.database_url.replace("\\", "/").lower():
        raise RuntimeError("拒绝初始化：数据库路径不属于 demo 演示环境")
    if "demo" not in str(settings.archive_storage_dir).replace("\\", "/").lower():
        raise RuntimeError("拒绝初始化：附件目录不属于 demo 演示环境")
    account_doc = json.loads(accounts_path.read_text(encoding="utf-8"))
    password = account_doc["password"]
    app = create_app(settings)
    with TestClient(app) as client:
        users = _register(client, app, settings.session_cookie_name, password)
        admin = users["admin"]
        summary: dict[str, Any] = {
            "mode": mode.upper(),
            "database_url": settings.database_url,
            "archive_storage_dir": settings.archive_storage_dir,
            "accounts": [
                {
                    "key": k,
                    "display_name": u.user["display_name"],
                    "role": u.user["role"],
                }
                for k, u in users.items()
            ],
            "all_fictional": True,
            "simulated_ocr_only": True,
        }
        if mode == "a":
            summary.update(
                {
                    "pages": 0,
                    "entries": 0,
                    "origins": 0,
                    "echoes": 0,
                    "time_capsules": 0,
                }
            )
            summary["counts"] = _summary_from_db(settings.database_url)
            summary_path.write_text(
                json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            return summary

        fixture = json.loads(
            (fixture_dir / "sample-summary.json").read_text(encoding="utf-8")
        )
        payload = {
            "manifest_path": fixture["manifest_path"],
            "output_dir": fixture["output_dir"],
            "ocr_data_dir": fixture["ocr_data_dir"],
        }
        preview = admin.post(
            "/api/v1/admin/archive/imports/preview", json=payload
        ).json()
        if preview["new_pages"] != 24 or preview["duplicate_pages"] != 0:
            raise RuntimeError(
                f"unexpected preview {preview['new_pages']}/{preview['duplicate_pages']}"
            )
        committed = admin.post(
            "/api/v1/admin/archive/imports",
            json={
                **payload,
                "expected_manifest_sha256": preview["manifest_sha256"],
                "expected_preview_token": preview["preview_token"],
            },
        ).json()
        if committed["imported_pages"] != 24:
            raise RuntimeError("not all 24 pages imported")
        page_list = admin.get("/api/v1/admin/archive/pages?limit=100&offset=0").json()
        if page_list["total"] != 24:
            raise RuntimeError(f"page total {page_list['total']}")
        page_id_by_code = {item["page_id"]: item["id"] for item in page_list["items"]}
        page_def_by_code = {page["id"]: page for page in PAGES}
        for code, page in page_def_by_code.items():
            uuid = page_id_by_code[code]
            workspace = admin.get(
                f"/api/v1/admin/archive/pages/{uuid}/proofreading"
            ).json()
            submitted = admin.post(
                f"/api/v1/admin/archive/pages/{uuid}/proofreading/submit",
                json={
                    "text": clean_page_text(page),
                    "notes": "全虚构演示预校对：清理模拟OCR错误",
                    "uncertain_marks": [],
                    "expected_version_no": workspace["head_version_no"],
                },
            ).json()
            if (
                not submitted.get("official")
                or submitted["official"]["version_no"] != 1
            ):
                raise RuntimeError(f"proofread did not become official v1: {code}")
        details = {
            code: admin.get(f"/api/v1/admin/archive/pages/{uuid}").json()
            for code, uuid in page_id_by_code.items()
        }

        collection = admin.post(
            "/api/v1/admin/archive/collections",
            json={
                "title": "《未寄出的四季》",
                "description": "完全虚构的四季漂流本演示样本。人物、地点、信件、日期与经历均为虚构；不是真实北秋资料。",
            },
        ).json()
        collection_id = collection["id"]
        for page in PAGES:
            admin.post(
                f"/api/v1/admin/archive/collections/{collection_id}/pages/{page_id_by_code[page['id']]}"
            )

        # 所有内容条目必须经过正式创建、独立审核、独立授权、生成/公开流程。
        entry_results: dict[str, dict[str, Any]] = {}
        for spec in ENTRIES:
            author_key = spec["author_key"]
            display_name = DISPLAY.get(author_key, author_key)
            author_user_id = (
                users[author_key].user["id"] if author_key in users else None
            )
            sources = []
            custom_text: dict[str, str] = {}
            if spec["region"]:
                for code, ordinal in spec["region"]:
                    detail = details[code]
                    region_file = next(
                        f
                        for f in detail["files"]
                        if f["role"] == "region" and f["ordinal"] == ordinal
                    )
                    sources.append(
                        {
                            "archive_page_id": page_id_by_code[code],
                            "region_file_id": region_file["id"],
                        }
                    )
                    region = page_def_by_code[code]["regions"][ordinal - 1]
                    custom_text = {
                        "raw_text": raw_region_text(region),
                        "proofread_text": region["text"],
                    }
            else:
                for code in spec["pages"]:
                    sources.append({"archive_page_id": page_id_by_code[code]})
            entry_body = {
                "collection_id": collection_id,
                "entry_type": spec["entry_type"],
                "author_display_name": display_name,
                "author_user_id": author_user_id,
                "historical_date": spec["date"],
                "notes": f"{spec['summary']}；全虚构演示资料。",
                "usage_scope": "仅限 Echo Mechanism 全虚构 Alpha 体验，不得用于真实授权或真实资料。",
                "sources": sources,
                **custom_text,
            }
            entry = admin.post("/api/v1/admin/archive/entries", json=entry_body).json()
            entry_results[spec["key"]] = entry

        # 所有条目独立审核（全虚构演示 purpose）。
        for spec in ENTRIES:
            entry = entry_results[spec["key"]]
            admin.post(
                "/api/v1/admin/archive/reviews",
                json={
                    "target_type": "entry",
                    "target_id": entry["id"],
                    "decision": "approved",
                    "notes": f"全虚构演示人工审核通过：{spec['title']}",
                },
            )

        archive_auths: dict[str, dict[str, Any]] = {}
        origin_by_entry: dict[str, str] = {}
        for origin_spec in ORIGINS:
            spec = next(item for item in ENTRIES if item["key"] == origin_spec["entry"])
            entry_key = spec["key"]
            state = origin_spec["state"]
            if state == "public_full":
                perms = _permissions(
                    [
                        "digital_save",
                        "internal_view",
                        "public_display",
                        "generate_origin",
                        "allow_echo",
                        "allow_recommendation",
                        "allow_download",
                        "external_ai",
                    ]
                )
            elif state == "partial_public":
                perms = _permissions(
                    ["internal_view", "public_display", "generate_origin", "allow_echo"]
                )
            elif state == "unauthorized_private":
                perms = _permissions(["internal_view", "generate_origin"])
            else:
                perms = _permissions(
                    [
                        "internal_view",
                        "public_display",
                        "generate_origin",
                        "allow_echo",
                        "allow_recommendation",
                    ]
                )
            auth_payload = _auth_payload(
                perms,
                f"全虚构演示授权：{spec['title']}；仅用于《未寄出的四季》样本，不是真实授权。",
                f"WJDS-DEMO-{spec['key'].upper()}-AUTH",
            )
            auth_payload["target_id"] = entry_results[entry_key]["id"]
            archive_auth = admin.post(
                "/api/v1/admin/archive/authorizations", json=auth_payload
            ).json()
            archive_auths[entry_key] = archive_auth

        now = datetime.now(timezone.utc)
        scheduled_at = now + timedelta(days=5)
        for index, origin_spec in enumerate(ORIGINS, start=1):
            entry_key = origin_spec["entry"]
            entry = entry_results[entry_key]
            state = origin_spec["state"]
            anonymous = state == "anonymous_public"
            generated = admin.post(
                f"/api/v1/admin/archive/entries/{entry['id']}/generate-origin",
                json={"title": origin_spec["title"], "is_anonymous": anonymous},
            ).json()
            origin_id = generated["origin_id"]
            origin_by_entry[entry_key] = origin_id
            if state in {
                "public",
                "public_full",
                "partial_public",
                "scheduled",
                "revoked",
                "anonymous_public",
            }:
                admin.post(
                    f"/api/v1/origins/{origin_id}/authorizations",
                    json={
                        "scope": "public_display",
                        "evidence_ref": f"WJDS-DEMO-ORIGIN-{index:02d}",
                    },
                )
                admin.post(
                    f"/api/v1/admin/origins/{origin_id}/moderation",
                    json={
                        "decision": "approved",
                        "reason": "全虚构演示原声人工审核通过",
                    },
                )
                if state == "scheduled":
                    admin.patch(
                        f"/api/v1/origins/{origin_id}",
                        json={
                            "visibility": "public",
                            "publish_at": scheduled_at.isoformat(),
                        },
                    )
                else:
                    admin.patch(
                        f"/api/v1/origins/{origin_id}", json={"visibility": "public"}
                    )
                if state == "revoked":
                    admin.post(
                        f"/api/v1/admin/archive/authorizations/{archive_auths[entry_key]['id']}/revoke",
                        json={
                            "reason": "全虚构演示：来源条目授权被撤回，关联原声停止公开展示。"
                        },
                    )
            elif state in {"private_pending", "unauthorized_private"}:
                # 已生成私有草稿，原声审核/原声授权仍为 pending/missing。
                pass
            else:
                raise RuntimeError(f"unknown origin state {state}")

        echo_ids: dict[str, str] = {}
        for spec in ECHOES:
            origin_id = origin_by_entry[spec["origin"]]
            payload = {"body": spec["body"], "visibility": spec["visibility"]}
            if spec["capsule_days"] is not None:
                payload["publish_at"] = (
                    now + timedelta(days=spec["capsule_days"])
                ).isoformat()
            parent = spec["parent"]
            if parent:
                response = users[spec["author"]].post(
                    f"/api/v1/echoes/{echo_ids[parent]}/replies", json=payload
                )
            else:
                response = users[spec["author"]].post(
                    f"/api/v1/origins/{origin_id}/echoes", json=payload
                )
            echo_id = response.json()["id"]
            echo_ids[spec["key"]] = echo_id
            if spec["moderation"] == "approved":
                admin.post(
                    f"/api/v1/admin/echoes/{echo_id}/moderation",
                    json={"decision": "approved", "reason": "全虚构演示回声审核通过"},
                )

        counts = _summary_from_db(settings.database_url)
        summary.update(
            {
                "pages": len(PAGES),
                "regions": fixture["regions"],
                "entries": len(entry_results),
                "origins": len(origin_by_entry),
                "echoes": len(echo_ids),
                "time_capsules": sum(
                    1 for e in ECHOES if e["capsule_days"] is not None
                ),
                "cross_page_entries": sum(1 for e in ENTRIES if len(e["pages"]) > 1),
                "multi_author_pages": [p["id"] for p in PAGES if len(p["regions"]) > 1],
                "ocr_errors": fixture["ocr_errors"],
                "collection_id": collection_id,
                "counts": counts,
                "origin_states": {
                    spec["state"]: sum(
                        1 for o in ORIGINS if o["state"] == spec["state"]
                    )
                    for spec in ORIGINS
                },
                "sample_title": "未寄出的四季",
                "all_fictional": True,
                "simulated_ocr_only": True,
            }
        )
        summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["a", "b"], required=True)
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--accounts", required=True)
    parser.add_argument("--summary", required=True)
    args = parser.parse_args()
    result = seed_mode(
        args.mode, Path(args.fixture), Path(args.accounts), Path(args.summary)
    )
    print(
        json.dumps(
            {
                k: result.get(k)
                for k in (
                    "mode",
                    "pages",
                    "entries",
                    "origins",
                    "echoes",
                    "time_capsules",
                    "counts",
                )
                if k in result
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
