"""数据库状态取值。

状态以带检查约束的字符串保存，便于跨 SQLite / PostgreSQL 迁移，也避免把
生命周期、审核、授权、可见范围和公开时间混在同一个字段。
"""

from enum import StrEnum


class UserRole(StrEnum):
    USER = "user"
    ADMIN = "admin"


class OriginSourceType(StrEnum):
    USER_TEXT = "user_text"
    HISTORICAL_MESSAGE = "historical_message"
    DRIFT_NOTEBOOK = "drift_notebook"
    OCR_TEXT = "ocr_text"
    ARCHIVE_IMPORT = "archive_import"
    OTHER_AUTHORIZED = "other_authorized"


class LifecycleStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    WITHDRAWN = "withdrawn"
    DELETED = "deleted"


class ModerationStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CHANGES_REQUESTED = "changes_requested"


class AuthorizationStatus(StrEnum):
    MISSING = "missing"
    PENDING = "pending"
    GRANTED = "granted"
    REVOKED = "revoked"
    EXPIRED = "expired"


class Visibility(StrEnum):
    PRIVATE = "private"
    SELECTED = "selected"
    PUBLIC = "public"


class InvitationStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    EXPIRED = "expired"
    REVOKED = "revoked"


class TimePrecision(StrEnum):
    UNKNOWN = "unknown"
    YEAR = "year"
    MONTH = "month"
    DAY = "day"


class AuthorizationScope(StrEnum):
    PUBLIC_DISPLAY = "public_display"
    SELECTED_MEMBERS_DISPLAY = "selected_members_display"
    ARCHIVE_PRESERVATION = "archive_preservation"
    AI_PROCESSING = "ai_processing"


class AuthorizationRecordStatus(StrEnum):
    GRANTED = "granted"
    REVOKED = "revoked"
    EXPIRED = "expired"


class ModerationDecision(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"
    CHANGES_REQUESTED = "changes_requested"
    PUBLICATION_SUSPENDED = "publication_suspended"


class AuditOutcome(StrEnum):
    SUCCESS = "success"
    FAILURE = "failure"
    DENIED = "denied"


class ArchiveProofreadStatus(StrEnum):
    """导入页面的人工校对状态；上游文件状态映射，但不会自动审核/授权。"""

    MISSING = "missing"
    DRAFT = "draft"
    NEEDS_REVIEW = "needs_review"
    DONE = "done"


class ArchiveFileRole(StrEnum):
    ORIGINAL = "original"
    PAGE = "page"
    REGION = "region"


class ArchiveTextKind(StrEnum):
    OCR_RAW = "ocr_raw"
    MANUAL_PROOFREAD = "manual_proofread"


class ArchiveOcrSourceType(StrEnum):
    PAGE = "page"
    ORIGINAL = "original"
    REGION = "region"


class ArchiveOcrRunStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMEOUT = "timeout"


class ArchiveProofreadRevisionStatus(StrEnum):
    """校对工作台单个保存版本的归属状态；草稿不等于当前正式文本。"""

    DRAFT = "draft"
    SUBMITTED = "submitted"


class ArchiveRecordOrigin(StrEnum):
    """历史记录来源：本系统产生，或从旧库选择性导入。"""

    NATIVE = "native"
    LEGACY_IMPORT = "legacy_import"


class ArchiveEntryType(StrEnum):
    """M2 档案内容条目的内容类型。"""

    HANDWRITTEN_NOTE = "handwritten_note"
    LONG_TEXT = "long_text"
    LETTER = "letter"
    DRAWING = "drawing"
    PHOTO_CAPTION = "photo_caption"
    MIXED = "mixed"
    OTHER = "other"


class ArchiveReviewDecision(StrEnum):
    """独立于原声审核的档案审核决定（append-only 记录）。"""

    APPROVED = "approved"
    REJECTED = "rejected"
    CHANGES_REQUESTED = "changes_requested"


class ArchiveAuthorizationStatus(StrEnum):
    """档案独立授权登记状态；部分授权由 8 项权限布尔值派生。"""

    PENDING = "pending"
    GRANTED = "granted"
    PARTIALLY_GRANTED = "partially_granted"
    REJECTED = "rejected"
    REVOKED = "revoked"
    EXPIRED = "expired"


class ArchiveAuthorizationEventAction(StrEnum):
    REGISTERED = "registered"
    REVOKED = "revoked"
    EXPIRED = "expired"


class ArchiveTargetType(StrEnum):
    PAGE = "page"
    ENTRY = "entry"


class ArchiveOriginLinkRelation(StrEnum):
    GENERATED = "generated"
    LINKED = "linked"


def values_for(enum_class: type[StrEnum]) -> str:
    """生成供 CHECK 约束使用的 SQL 字符串列表。"""

    return ", ".join(f"'{member.value}'" for member in enum_class)
