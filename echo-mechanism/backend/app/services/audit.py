"""审计日志：仅保存白名单内的非敏感元数据。"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.db.enums import AuditOutcome
from app.db.models import AuditLog

ALLOWED_DETAIL_KEYS = frozenset(
    {
        "from",
        "to",
        "scope",
        "decision",
        "fields",
        "reason_code",
        "count",
        "role",
        "manifest_sha256",
        "imported_pages",
        "duplicate_pages",
        "failed_pages",
        "total_pages",
        "version_no",
        "restored_from_version",
    }
)


def log_audit(
    session: Session,
    *,
    actor_user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: uuid.UUID | None = None,
    outcome: str = AuditOutcome.SUCCESS.value,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    clean: dict[str, Any] = {}
    if details:
        for key, value in details.items():
            if key in ALLOWED_DETAIL_KEYS and isinstance(
                value, (str, int, bool, type(None))
            ):
                clean[key] = value
    record = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        outcome=outcome,
        details=clean or None,
    )
    session.add(record)
    return record
