"""Pydantic 模型公共配置与时间校验。"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict

from app.db.enums import TimePrecision


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class AuthorOut(ApiModel):
    display_name: str
    username: str


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


# SQLite 会把时区信息去掉；所有对外时间字段在响应模型中统一恢复为带时区的 UTC。
UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]


def require_aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("时间必须包含时区，例如以 Z 结尾的 UTC 时间")
    return value.astimezone(UTC)


def validate_content_time_fields(
    precision: str,
    year: int | None,
    month: int | None,
    day: int | None,
) -> None:
    """验证历史时间精度、范围及真实日历，不把未知时间猜成具体日期。"""

    try:
        parsed_precision = TimePrecision(precision)
    except ValueError:
        raise ValueError("历史时间精度不合法") from None

    if parsed_precision is TimePrecision.UNKNOWN:
        if any(value is not None for value in (year, month, day)):
            raise ValueError("历史时间未知时，年、月、日都必须留空")
        return

    if year is None or not 1 <= year <= 9999:
        raise ValueError("请填写有效年份（1–9999）")
    if parsed_precision is TimePrecision.YEAR:
        if month is not None or day is not None:
            raise ValueError("只精确到年份时，月、日必须留空")
        return
    if month is None or not 1 <= month <= 12:
        raise ValueError("请填写有效月份（1–12）")
    if parsed_precision is TimePrecision.MONTH:
        if day is not None:
            raise ValueError("只精确到月份时，日必须留空")
        return
    if day is None:
        raise ValueError("请填写日期")
    try:
        date(year, month, day)
    except ValueError:
        raise ValueError("这个日期在日历上不存在，请检查年月日") from None
