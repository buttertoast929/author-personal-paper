"""密码哈希与会话令牌工具。"""

from __future__ import annotations

import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

# 未知账号登录时也执行一次哈希校验，避免用响应耗时枚举账号。
_DUMMY_HASH = _hasher.hash("echo-mechanism-dummy-password-2026")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (InvalidHashError, VerificationError):
        return False


def verify_dummy_password(password: str) -> None:
    try:
        _hasher.verify(_DUMMY_HASH, password)
    except (InvalidHashError, VerificationError):
        return


def needs_rehash(password_hash: str) -> bool:
    try:
        return _hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def generate_secret() -> str:
    """生成至少 256 位熵的 URL 安全随机令牌。"""

    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
