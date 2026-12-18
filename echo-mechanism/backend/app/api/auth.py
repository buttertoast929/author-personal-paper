"""注册、登录、退出与当前会话接口。"""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import AuthContext, get_current_auth, get_db, require_csrf
from app.core.config import Settings
from app.core.rate_limit import (
    LOGIN_LIMIT,
    REGISTER_LIMIT,
    client_subject,
    enforce_rate_limit,
)
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    SessionResponse,
    UserOut,
)
from app.services.users import (
    IssuedSession,
    login_user,
    logout_session,
    register_user,
)

router = APIRouter(prefix="/auth", tags=["认证"])


def _set_session_cookie(
    response: Response, settings: Settings, issued: IssuedSession
) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=issued.raw_token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def _session_response(user, issued: IssuedSession) -> SessionResponse:
    return SessionResponse(
        user=UserOut.model_validate(user), csrf_token=issued.csrf_token
    )


@router.post(
    "/register",
    response_model=SessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="注册并自动登录",
)
def register(
    data: RegisterRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_db),
) -> SessionResponse:
    settings = cast(Settings, request.app.state.settings)
    enforce_rate_limit(request, "register", client_subject(request), *REGISTER_LIMIT)
    user, issued = register_user(session, settings, data)
    _set_session_cookie(response, settings, issued)
    return _session_response(user, issued)


@router.post("/login", response_model=SessionResponse, summary="登录")
def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_db),
) -> SessionResponse:
    settings = cast(Settings, request.app.state.settings)
    enforce_rate_limit(
        request,
        "login",
        f"{client_subject(request)}:{data.email}",
        *LOGIN_LIMIT,
    )
    user, issued = login_user(session, settings, data)
    _set_session_cookie(response, settings, issued)
    return _session_response(user, issued)


@router.get("/me", response_model=SessionResponse, summary="当前登录用户")
def me(auth: AuthContext = Depends(get_current_auth)) -> SessionResponse:
    return SessionResponse(
        user=UserOut.model_validate(auth.user),
        csrf_token=auth.auth_session.csrf_token,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="退出登录")
def logout(
    request: Request,
    response: Response,
    auth: AuthContext = Depends(require_csrf),
    session: Session = Depends(get_db),
) -> None:
    settings = cast(Settings, request.app.state.settings)
    logout_session(session, auth.user.id, auth.auth_session)
    response.delete_cookie(settings.session_cookie_name, path="/")
