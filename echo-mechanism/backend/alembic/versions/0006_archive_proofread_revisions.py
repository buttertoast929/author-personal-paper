"""add archive proofread revision history

Revision ID: 0006_archive_proofread_revisions
Revises: 0005_member_invitations
Create Date: 2026-12-19 21:50:00.000000
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa

from alembic import op

revision: str = "0006_archive_proofread_revisions"
down_revision: str | Sequence[str] | None = "0005_member_invitations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "archive_proofread_revisions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("archive_page_id", sa.Uuid(), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("uncertain_marks", sa.JSON(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("restored_from_revision_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "version_no >= 1",
            name=op.f("ck_archive_proofread_revisions_version_no_positive"),
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'submitted')",
            name=op.f("ck_archive_proofread_revisions_status_valid"),
        ),
        sa.CheckConstraint(
            "(status = 'submitted' AND submitted_at IS NOT NULL) "
            "OR (status = 'draft' AND submitted_at IS NULL)",
            name=op.f("ck_archive_proofread_revisions_submitted_consistency"),
        ),
        sa.CheckConstraint(
            "restored_from_revision_id IS NULL OR status = 'submitted'",
            name=op.f("ck_archive_proofread_revisions_restored_only_submitted"),
        ),
        sa.ForeignKeyConstraint(
            ["archive_page_id"],
            ["archive_pages.id"],
            name=op.f("fk_archive_proofread_revisions_archive_page_id_archive_pages"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_archive_proofread_revisions_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["restored_from_revision_id"],
            ["archive_proofread_revisions.id"],
            name=op.f(
                "fk_archive_proofread_revisions_restored_from_revision_id_archive_proofread_revisions"
            ),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_archive_proofread_revisions")),
        sa.UniqueConstraint(
            "archive_page_id",
            "version_no",
            name="uq_archive_proofread_page_version",
        ),
    )
    with op.batch_alter_table("archive_proofread_revisions", schema=None) as batch_op:
        batch_op.create_index(
            "ix_archive_proofread_revisions_page",
            ["archive_page_id"],
            unique=False,
        )

    # Existing upstream/manual proofreads become the first submitted revision.
    # This is a history pointer only: OCR raw text stays untouched.
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            "SELECT v.archive_page_id, v.text, v.created_at, s.operator_user_id "
            "FROM archive_text_versions v "
            "JOIN archive_pages p ON p.id = v.archive_page_id "
            "JOIN archive_sources s ON s.id = p.source_id "
            "WHERE v.kind = 'manual_proofread' "
            "ORDER BY v.archive_page_id"
        )
    ).all()
    revisions = sa.table(
        "archive_proofread_revisions",
        sa.column("id", sa.Uuid()),
        sa.column("archive_page_id", sa.Uuid()),
        sa.column("version_no", sa.Integer()),
        sa.column("status", sa.String()),
        sa.column("text", sa.Text()),
        sa.column("notes", sa.Text()),
        sa.column("uncertain_marks", sa.JSON()),
        sa.column("created_by_user_id", sa.Uuid()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("submitted_at", sa.DateTime(timezone=True)),
        sa.column("restored_from_revision_id", sa.Uuid()),
    )
    now = datetime.now(UTC)
    payload: list[dict[str, object]] = []
    for page_id, text, created_at, operator_id in rows:
        created = created_at if isinstance(created_at, datetime) else now
        if created.tzinfo is None:
            created = created.replace(tzinfo=UTC)
        payload.append(
            {
                "id": uuid.uuid4(),
                "archive_page_id": (
                    page_id
                    if isinstance(page_id, uuid.UUID)
                    else uuid.UUID(str(page_id))
                ),
                "version_no": 1,
                "status": "submitted",
                "text": text,
                "notes": "导入时带入的既有校对文本（校对工作台启用前）",
                "uncertain_marks": [],
                "created_by_user_id": (
                    operator_id
                    if operator_id is None or isinstance(operator_id, uuid.UUID)
                    else uuid.UUID(str(operator_id))
                ),
                "created_at": created,
                "submitted_at": created,
                "restored_from_revision_id": None,
            }
        )
    if payload:
        bind.execute(revisions.insert(), payload)


def downgrade() -> None:
    with op.batch_alter_table("archive_proofread_revisions", schema=None) as batch_op:
        batch_op.drop_index("ix_archive_proofread_revisions_page")
    op.drop_table("archive_proofread_revisions")
