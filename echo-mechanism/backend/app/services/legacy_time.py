"""Strict time parsing for historical record import.

SQLite stores the current application's DateTime values as timezone-naive UTC
text (see app.schemas.common._as_utc). Historical strings without an offset are
therefore interpreted as UTC only under that documented convention. Their raw
text is retained separately; missing or invalid values never become ``now``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime

_LEGACY_TIME_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}"
    r"(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})?$"
)


class LegacyTimeError(ValueError):
    """Base error for a historical timestamp that is not safe to import."""


class LegacyTimeMissingError(LegacyTimeError):
    """The old record has no timestamp; no current-time fallback is allowed."""


class LegacyTimeInvalidError(LegacyTimeError):
    """The old value is present but is not an accepted unambiguous timestamp."""


@dataclass(frozen=True)
class ParsedLegacyTime:
    utc: datetime
    raw: str
    source_kind: str
    had_explicit_offset: bool
    had_microseconds: bool
    assumed_naive_sqlite_utc: bool


def parse_legacy_time(value: object) -> ParsedLegacyTime:
    """Parse old datetime values while preserving their recorded precision.

    Accepted inputs are ``datetime`` objects and ISO-like strings with an
    explicit second. Naive datetime/string values follow the application's
    documented SQLite UTC storage convention, not the host's local timezone.
    """

    if value is None:
        raise LegacyTimeMissingError("历史时间为空，不能使用当前时间替代")
    if isinstance(value, datetime):
        raw = value.isoformat()
        try:
            aware = (
                value.replace(tzinfo=UTC)
                if value.tzinfo is None
                else value.astimezone(UTC)
            )
        except (ValueError, OverflowError) as error:
            raise LegacyTimeInvalidError("历史 datetime 无法规范化到 UTC") from error
        return ParsedLegacyTime(
            utc=aware,
            raw=raw,
            source_kind="datetime",
            had_explicit_offset=value.tzinfo is not None,
            had_microseconds=value.microsecond != 0,
            assumed_naive_sqlite_utc=value.tzinfo is None,
        )
    if not isinstance(value, str):
        raise LegacyTimeInvalidError("历史时间类型不受支持")
    raw = value.strip()
    if not raw:
        raise LegacyTimeMissingError("历史时间为空字符串，不能使用当前时间替代")
    if not _LEGACY_TIME_RE.fullmatch(raw):
        raise LegacyTimeInvalidError(
            "历史时间格式不受支持（须含日期、时分秒，可选微秒和明确时区偏移）"
        )
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as error:
        raise LegacyTimeInvalidError("历史时间不是有效的日历时间") from error
    explicit = parsed.tzinfo is not None
    try:
        aware = parsed.astimezone(UTC) if explicit else parsed.replace(tzinfo=UTC)
    except (ValueError, OverflowError) as error:
        raise LegacyTimeInvalidError("历史时间无法规范化到 UTC") from error
    return ParsedLegacyTime(
        utc=aware,
        raw=value,
        source_kind="string",
        had_explicit_offset=explicit,
        had_microseconds="." in raw,
        assumed_naive_sqlite_utc=not explicit,
    )


def sqlite_utc_text(value: datetime) -> str:
    """Render an aware UTC datetime in the app's existing SQLite UTC format."""

    if value.tzinfo is None or value.utcoffset() is None:
        raise LegacyTimeInvalidError("写出历史时间前必须具有时区")
    return (
        value.astimezone(UTC)
        .replace(tzinfo=None)
        .isoformat(sep=" ", timespec="microseconds")
    )
