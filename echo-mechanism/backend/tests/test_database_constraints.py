"""核心数据库约束测试（不涉及任何业务接口或真实数据）。"""

import uuid

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import (
    Attachment,
    Authorization,
    ContentPermission,
    Echo,
    Origin,
    User,
    utc_now,
)
from tests.factories import new_echo, new_origin, new_user


def test_defaults_keep_new_origin_private_and_unpublished(session: Session) -> None:
    author = new_user(session)
    origin = new_origin(session, author)
    session.refresh(origin)

    assert origin.lifecycle_status == "active"
    assert origin.moderation_status == "pending"
    assert origin.authorization_status == "missing"
    assert origin.visibility == "private"
    assert origin.publish_at is None
    assert origin.published_at is None
    assert origin.created_at is not None
    assert origin.content_time_precision == "unknown"
    assert origin.content_created_year is None
    assert origin.content_created_month is None
    assert origin.content_created_day is None
    assert session.scalars(select(Authorization)).all() == []


def test_users_enforce_unique_normalized_email_and_role(session: Session) -> None:
    new_user(session, "first")
    duplicate = User(
        email="first@example.test",
        username="another_name",
        display_name="另一个测试用户",
        password_hash="schema-test-only-not-a-real-password-hash",
    )
    session.add(duplicate)
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()

    invalid = User(
        email="UPPER@example.test",
        username="third_name",
        display_name="另一个测试用户",
        password_hash="schema-test-only-not-a-real-password-hash",
        role="owner",
    )
    session.add(invalid)
    with pytest.raises(IntegrityError):
        session.flush()


@pytest.mark.parametrize(
    "overrides",
    [
        {"content_time_precision": "year"},
        {"content_time_precision": "month", "content_created_year": 2024},
        {
            "content_time_precision": "unknown",
            "content_created_year": 2024,
        },
        {
            "content_time_precision": "year",
            "content_created_year": 2024,
            "content_created_month": 5,
        },
    ],
)
def test_origin_time_precision_does_not_guess_unknown_dates(
    session: Session, overrides: dict[str, object]
) -> None:
    author = new_user(session)
    origin = Origin(
        author_id=author.id,
        title="时间精度测试",
        body="虚构测试正文",
        **overrides,
    )
    session.add(origin)
    with pytest.raises(IntegrityError):
        session.flush()


def test_echo_parent_must_belong_to_same_origin(session: Session) -> None:
    author = new_user(session)
    first_origin = new_origin(session, author, title="第一段原声")
    second_origin = new_origin(session, author, title="第二段原声")
    parent = new_echo(session, first_origin, author)

    cross_origin_child = Echo(
        origin_id=second_origin.id,
        parent_echo_id=parent.id,
        author_id=author.id,
        body="虚构的跨原声回复",
        depth=1,
        publish_at=utc_now(),
    )
    session.add(cross_origin_child)
    with pytest.raises(IntegrityError):
        session.flush()


def test_echo_rejects_self_parent_and_excessive_depth(session: Session) -> None:
    author = new_user(session)
    origin = new_origin(session, author)
    root = new_echo(session, origin, author)

    root.parent_echo_id = root.id
    root.depth = 1
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()

    author = new_user(session, "beta")
    origin = new_origin(session, author, title="深度测试")
    parent = new_echo(session, origin, author)
    too_deep = Echo(
        origin_id=origin.id,
        parent_echo_id=parent.id,
        author_id=author.id,
        body="虚构的过深回复",
        depth=21,
        publish_at=utc_now(),
    )
    session.add(too_deep)
    with pytest.raises(IntegrityError):
        session.flush()


def test_deleting_origin_with_echo_is_restricted(session: Session) -> None:
    author = new_user(session)
    origin = new_origin(session, author)
    new_echo(session, origin, author)
    session.commit()

    session.delete(origin)
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()

    assert session.get(Origin, origin.id) is not None


def test_authorization_has_one_granted_record_per_origin_and_scope(
    session: Session,
) -> None:
    author = new_user(session)
    origin = new_origin(session, author)
    first = Authorization(
        origin_id=origin.id,
        scope="public_display",
        status="granted",
        grantor_user_id=author.id,
        recorded_by_user_id=author.id,
        granted_at=utc_now(),
    )
    session.add(first)
    session.commit()

    duplicate = Authorization(
        origin_id=origin.id,
        scope="public_display",
        status="granted",
        grantor_user_id=author.id,
        recorded_by_user_id=author.id,
        granted_at=utc_now(),
    )
    session.add(duplicate)
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()

    assert len(session.scalars(select(Authorization)).all()) == 1


def test_revoked_authorization_requires_revoked_time(session: Session) -> None:
    author = new_user(session)
    origin = new_origin(session, author)
    invalid = Authorization(
        origin_id=origin.id,
        scope="public_display",
        status="revoked",
        grantor_user_id=author.id,
        granted_at=utc_now(),
        revoked_at=None,
    )
    session.add(invalid)
    with pytest.raises(IntegrityError):
        session.flush()


def test_content_permission_targets_one_item_and_deduplicates_members(
    session: Session,
) -> None:
    author = new_user(session)
    member = new_user(session, "member")
    origin = new_origin(session, author)
    echo = new_echo(session, origin, author)
    session.commit()

    both_targets = ContentPermission(
        origin_id=origin.id,
        echo_id=echo.id,
        user_id=member.id,
        granted_by_user_id=author.id,
    )
    session.add(both_targets)
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()

    permission = ContentPermission(
        origin_id=origin.id,
        user_id=member.id,
        granted_by_user_id=author.id,
    )
    session.add(permission)
    session.commit()
    duplicate = ContentPermission(
        origin_id=origin.id,
        user_id=member.id,
        granted_by_user_id=author.id,
    )
    session.add(duplicate)
    with pytest.raises(IntegrityError):
        session.flush()
    session.rollback()


@pytest.mark.parametrize(
    ("origin_id_supplied", "echo_id_supplied"),
    [(False, False), (True, True)],
)
def test_attachment_requires_exactly_one_owner(
    session: Session, origin_id_supplied: bool, echo_id_supplied: bool
) -> None:
    author = new_user(session, f"att-{origin_id_supplied}-{echo_id_supplied}")
    origin = new_origin(session, author)
    echo = new_echo(session, origin, author)
    attachment = Attachment(
        origin_id=origin.id if origin_id_supplied else None,
        echo_id=echo.id if echo_id_supplied else None,
        uploaded_by_user_id=author.id,
        storage_key=f"test-{uuid.uuid4().hex}",
        original_name="虚构附件.png",
        media_type="image/png",
        size_bytes=1024,
        sha256="a" * 64,
    )
    session.add(attachment)
    with pytest.raises(IntegrityError):
        session.flush()


def test_attachment_rejects_active_content_media_type(session: Session) -> None:
    author = new_user(session)
    origin = new_origin(session, author)
    attachment = Attachment(
        origin_id=origin.id,
        uploaded_by_user_id=author.id,
        storage_key="test-svg",
        original_name="虚构脚本.svg",
        media_type="image/svg+xml",
        size_bytes=1024,
        sha256="b" * 64,
    )
    session.add(attachment)
    with pytest.raises(IntegrityError):
        session.flush()


def test_audit_log_schema_has_no_content_or_secret_columns(engine: object) -> None:
    columns = {column["name"] for column in inspect(engine).get_columns("audit_logs")}  # type: ignore[arg-type]

    assert {
        "action",
        "resource_type",
        "resource_id",
        "outcome",
        "details",
        "created_at",
    } <= columns
    forbidden = ("body", "password", "token", "secret", "api_key", "attachment")
    assert not [name for name in columns if any(word in name for word in forbidden)]
