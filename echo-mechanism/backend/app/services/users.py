"""注册、登录、会话与个人资料服务。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    generate_secret,
    hash_password,
    hash_token,
    needs_rehash,
    verify_dummy_password,
    verify_password,
)
from app.db.enums import AuditOutcome, UserRole
from app.db.models import User, UserSession, utc_now
from app.schemas.auth import (
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
)
from app.services.audit import log_audit


@dataclass(frozen=True)
class IssuedSession:
    raw_token: str
    csrf_token: str
    record: UserSession


def _serialize_first_registration(session: Session) -> None:
    """串行化首用户管理员判定，避免并发注册各自看到 count==0。

    本地 SQLite 用 BEGIN IMMEDIATE 在判断前取得写锁；PostgreSQL 用事务级
    advisory lock。锁在 commit/rollback 时释放；本项目本地为单 worker，但数据库
    层的串行化同样覆盖多进程/多 worker 的首次注册竞争。
    """

    dialect = session.get_bind().dialect.name
    if dialect == "sqlite":
        # 必须在任何 SELECT 之前拿写锁；等待时间由 SQLite busy_timeout 控制。
        session.execute(text("BEGIN IMMEDIATE"))
    elif dialect == "postgresql":
        session.execute(text("SELECT pg_advisory_xact_lock(739102641)"))


def issue_session(session: Session, user: User, settings: Settings) -> IssuedSession:
    now = utc_now()
    raw_token = generate_secret()
    csrf_token = generate_secret()
    record = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        csrf_token=csrf_token,
        expires_at=now + timedelta(hours=settings.session_ttl_hours),
        last_used_at=now,
    )
    session.add(record)
    return IssuedSession(raw_token=raw_token, csrf_token=csrf_token, record=record)


def register_user(
    session: Session, settings: Settings, data: RegisterRequest
) -> tuple[User, IssuedSession]:
    _serialize_first_registration(session)
    existing = session.scalar(
        select(User).where(
            or_(
                func.lower(User.email) == data.email,
                func.lower(User.username) == data.username.lower(),
            )
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="该邮箱或用户名已被使用。")
    is_first = (session.scalar(select(func.count()).select_from(User)) or 0) == 0
    role = (
        UserRole.ADMIN.value
        if is_first and settings.allow_first_user_admin
        else UserRole.USER.value
    )
    user = User(
        email=data.email,
        username=data.username,
        display_name=data.display_name,
        password_hash=hash_password(data.password),
        role=role,
        timezone="Asia/Shanghai",
    )
    session.add(user)
    session.flush()
    issued = issue_session(session, user, settings)
    log_audit(
        session,
        actor_user_id=user.id,
        action="auth.registered",
        resource_type="user",
        resource_id=user.id,
        details={"role": role},
    )
    session.commit()
    session.refresh(user)
    return user, issued


def login_user(
    session: Session, settings: Settings, data: LoginRequest
) -> tuple[User, IssuedSession]:
    user = session.scalar(select(User).where(func.lower(User.email) == data.email))
    if user is None:
        verify_dummy_password(data.password)
        log_audit(
            session,
            actor_user_id=None,
            action="auth.login_failed",
            resource_type="user",
            outcome=AuditOutcome.FAILURE.value,
            details={"reason_code": "invalid_credentials"},
        )
        session.commit()
        raise HTTPException(status_code=401, detail="邮箱或密码不正确。")
    if not verify_password(user.password_hash, data.password) or not user.is_active:
        log_audit(
            session,
            actor_user_id=None,
            action="auth.login_failed",
            resource_type="user",
            resource_id=user.id,
            outcome=AuditOutcome.FAILURE.value,
            details={"reason_code": "invalid_credentials"},
        )
        session.commit()
        raise HTTPException(status_code=401, detail="邮箱或密码不正确。")
    now = utc_now()
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(data.password)
    user.last_login_at = now
    issued = issue_session(session, user, settings)
    log_audit(
        session,
        actor_user_id=user.id,
        action="auth.login_succeeded",
        resource_type="user",
        resource_id=user.id,
    )
    session.commit()
    session.refresh(user)
    return user, issued


def logout_session(session: Session, user_id, auth_session: UserSession) -> None:
    auth_session.revoked_at = utc_now()
    log_audit(
        session,
        actor_user_id=user_id,
        action="auth.logged_out",
        resource_type="user",
        resource_id=user_id,
    )
    session.commit()


def update_profile(session: Session, actor: User, data: ProfileUpdateRequest) -> User:
    fields = data.model_fields_set
    if "display_name" in fields and data.display_name is not None:
        actor.display_name = data.display_name
    if "bio" in fields:
        actor.bio = data.bio.strip() if data.bio and data.bio.strip() else None
    if "timezone" in fields and data.timezone is not None:
        actor.timezone = data.timezone
    actor.updated_at = utc_now()
    log_audit(
        session,
        actor_user_id=actor.id,
        action="user.profile_updated",
        resource_type="user",
        resource_id=actor.id,
        details={"fields": ",".join(sorted(fields))},
    )
    session.commit()
    session.refresh(actor)
    return actor
