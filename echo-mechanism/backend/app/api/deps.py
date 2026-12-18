"""FastAPI 依赖：数据库会话、当前用户与 CSRF 校验。"""

from __future__ import annotations

import secrets
from collections.abc import Iterator
from dataclasses import dataclass
from typing import cast

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import hash_token
from app.db.models import User, UserSession, utc_now
from app.services.access import ensure_utc


@dataclass(frozen=True)
class AuthContext:
    user: User
    auth_session: UserSession


def get_db(request: Request) -> Iterator[Session]:
    session = Session(request.app.state.engine, expire_on_commit=False)
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_optional_auth(
    request: Request, session: Session = Depends(get_db)
) -> AuthContext | None:
    settings = cast(Settings, request.app.state.settings)
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        return None
    auth_session = session.scalar(
        select(UserSession).where(UserSession.token_hash == hash_token(raw_token))
    )
    if auth_session is None or auth_session.revoked_at is not None:
        return None
    now = utc_now()
    if ensure_utc(auth_session.expires_at) <= now:
        return None
    user = session.get(User, auth_session.user_id)
    if user is None or not user.is_active:
        return None
    return AuthContext(user=user, auth_session=auth_session)


def get_current_auth(
    auth: AuthContext | None = Depends(get_optional_auth),
) -> AuthContext:
    if auth is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="请先登录后再继续。",
        )
    return auth


def require_csrf(
    request: Request, auth: AuthContext = Depends(get_current_auth)
) -> AuthContext:
    header = request.headers.get("X-CSRF-Token", "")
    if not header or not secrets.compare_digest(header, auth.auth_session.csrf_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="安全校验未通过，请刷新页面后重试。",
        )
    return auth
