"""仅用于数据库结构测试的虚构对象工厂。"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models import Echo, Origin, User, utc_now


def new_user(session: Session, label: str = "alpha") -> User:
    normalized_label = label.lower()
    user = User(
        email=f"{normalized_label}@example.test",
        username=f"user_{label}",
        display_name=f"测试用户{label}",
        password_hash="schema-test-only-not-a-real-password-hash",
    )
    session.add(user)
    session.flush()
    return user


def new_origin(session: Session, author: User, **overrides: object) -> Origin:
    values: dict[str, object] = {
        "author_id": author.id,
        "title": "一段虚构的测试原声",
        "body": "这是一段仅用于自动化测试的虚构文字，不来自任何真实人物。",
    }
    values.update(overrides)
    origin = Origin(**values)
    session.add(origin)
    session.flush()
    return origin


def new_echo(
    session: Session, origin: Origin, author: User, **overrides: object
) -> Echo:
    values: dict[str, object] = {
        "origin_id": origin.id,
        "author_id": author.id,
        "body": "这是一条虚构的测试回声。",
        "publish_at": utc_now(),
    }
    values.update(overrides)
    echo = Echo(**values)
    session.add(echo)
    session.flush()
    return echo
