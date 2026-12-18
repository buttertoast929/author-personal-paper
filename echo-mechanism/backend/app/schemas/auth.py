"""认证与用户资料请求/响应模型。"""

from __future__ import annotations

import re
import uuid
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator, model_validator

from app.schemas.common import ApiModel, UtcDatetime

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{2,40}$")


def normalize_email(value: str) -> str:
    email = value.strip().lower()
    if len(email) > 254 or not _EMAIL_PATTERN.fullmatch(email):
        raise ValueError("请输入有效的邮箱地址")
    return email


class RegisterRequest(ApiModel):
    email: str
    username: str
    display_name: str
    password: str

    @field_validator("email")
    @classmethod
    def email_valid(cls, value: str) -> str:
        return normalize_email(value)

    @field_validator("username")
    @classmethod
    def username_valid(cls, value: str) -> str:
        if not _USERNAME_PATTERN.fullmatch(value):
            raise ValueError("用户名需为 2–40 位的字母、数字或下划线")
        return value

    @field_validator("display_name")
    @classmethod
    def display_name_valid(cls, value: str) -> str:
        value = value.strip()
        if not 1 <= len(value) <= 80:
            raise ValueError("显示名称需为 1–80 个字符")
        return value

    @field_validator("password")
    @classmethod
    def password_valid(cls, value: str) -> str:
        if not 10 <= len(value) <= 128:
            raise ValueError("密码长度需为 10–128 位")
        if not any(ch.isalpha() for ch in value) or not any(
            ch.isdigit() for ch in value
        ):
            raise ValueError("密码需同时包含字母和数字")
        return value


class LoginRequest(ApiModel):
    email: str
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def email_normalized(cls, value: str) -> str:
        return value.strip().lower()


class UserOut(ApiModel):
    id: uuid.UUID
    email: str
    username: str
    display_name: str
    role: Literal["user", "admin"]
    timezone: str
    bio: str | None
    is_active: bool
    created_at: UtcDatetime


class SessionResponse(ApiModel):
    user: UserOut
    csrf_token: str


class ProfileUpdateRequest(ApiModel):
    display_name: str | None = None
    bio: str | None = Field(default=None, max_length=1000)
    timezone: str | None = None

    @field_validator("display_name")
    @classmethod
    def display_name_valid(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not 1 <= len(value) <= 80:
            raise ValueError("显示名称需为 1–80 个字符")
        return value

    @field_validator("timezone")
    @classmethod
    def timezone_valid(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("时区名称无效，例如 Asia/Shanghai") from None
        return value

    @model_validator(mode="after")
    def at_least_one_field(self) -> ProfileUpdateRequest:
        if not self.model_fields_set:
            raise ValueError("请至少修改一项个人资料")
        return self


class UserListOut(ApiModel):
    items: list[UserOut]
    total: int
