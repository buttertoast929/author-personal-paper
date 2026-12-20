"""distinguish native vs legacy-imported archive records and their time semantics

Revision ID: 0012_archive_legacy_provenance
Revises: 0011_ocr_structured_result
Create Date: 2026-12-20 15:45:00.000000

This does not rewrite the already-published 0006 migration or repair rows it
already backfilled. Native/current rows keep their previous meaning. A legacy
record imported explicitly may carry the old recorded time and old ``done``
status without a fabricated new-formal-submission timestamp.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0012_archive_legacy_provenance"
down_revision: str | Sequence[str] | None = "0011_ocr_structured_result"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PROOFREAD_ORIGIN_SQL = (
    "((record_origin = 'native' AND status = 'submitted' AND submitted_at IS NOT NULL) "
    "OR (record_origin = 'native' AND status = 'draft' AND submitted_at IS NULL) "
    "OR (record_origin = 'legacy_import' AND status = 'submitted' AND submitted_at IS NULL))"
)
PROOFREAD_PROVENANCE_SQL = (
    "(record_origin = 'native' AND legacy_source_table IS NULL "
    "AND legacy_source_id IS NULL AND legacy_original_status IS NULL "
    "AND legacy_operator_ref IS NULL AND legacy_recorded_at_raw IS NULL "
    "AND imported_at IS NULL AND imported_by_user_id IS NULL) "
    "OR (record_origin = 'legacy_import' AND status = 'submitted' "
    "AND submitted_at IS NULL AND created_by_user_id IS NULL "
    "AND restored_from_revision_id IS NULL AND source_ocr_run_id IS NULL "
    "AND legacy_source_table IS NOT NULL AND legacy_source_id IS NOT NULL "
    "AND legacy_original_status = 'done' AND legacy_operator_ref IS NOT NULL "
    "AND legacy_recorded_at_raw IS NOT NULL AND imported_at IS NOT NULL "
    "AND imported_by_user_id IS NOT NULL)"
)
SOURCE_PROVENANCE_SQL = (
    "(record_origin = 'native' AND legacy_operator_ref IS NULL "
    "AND imported_at IS NULL AND imported_by_user_id IS NULL) "
    "OR (record_origin = 'legacy_import' AND operator_user_id IS NULL "
    "AND legacy_operator_ref IS NOT NULL AND imported_at IS NOT NULL "
    "AND imported_by_user_id IS NOT NULL)"
)


def upgrade() -> None:
    with op.batch_alter_table("archive_sources", recreate="always") as batch_op:
        batch_op.add_column(
            sa.Column(
                "record_origin",
                sa.String(length=24),
                server_default="native",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column("legacy_operator_ref", sa.String(length=64), nullable=True)
        )
        batch_op.add_column(
            sa.Column("imported_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("imported_by_user_id", sa.Uuid(), nullable=True))
        batch_op.create_foreign_key(
            op.f("fk_archive_sources_imported_by_user_id_users"),
            "users",
            ["imported_by_user_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_check_constraint(
            op.f("ck_archive_sources_record_origin_valid"),
            "record_origin IN ('native', 'legacy_import')",
        )
        batch_op.create_check_constraint(
            op.f("ck_archive_sources_legacy_provenance_consistency"),
            SOURCE_PROVENANCE_SQL,
        )

    with op.batch_alter_table(
        "archive_proofread_revisions", recreate="always"
    ) as batch_op:
        batch_op.add_column(
            sa.Column(
                "record_origin",
                sa.String(length=24),
                server_default="native",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column("legacy_source_table", sa.String(length=64), nullable=True)
        )
        batch_op.add_column(sa.Column("legacy_source_id", sa.Uuid(), nullable=True))
        batch_op.add_column(
            sa.Column("legacy_original_status", sa.String(length=24), nullable=True)
        )
        batch_op.add_column(
            sa.Column("legacy_operator_ref", sa.String(length=64), nullable=True)
        )
        batch_op.add_column(
            sa.Column("legacy_recorded_at_raw", sa.Text(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("imported_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(sa.Column("imported_by_user_id", sa.Uuid(), nullable=True))
        batch_op.create_foreign_key(
            op.f("fk_archive_proofread_revisions_imported_by_user_id_users"),
            "users",
            ["imported_by_user_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.drop_constraint(
            op.f("ck_archive_proofread_revisions_submitted_consistency"), type_="check"
        )
        batch_op.create_check_constraint(
            op.f("ck_archive_proofread_revisions_submitted_consistency"),
            PROOFREAD_ORIGIN_SQL,
        )
        batch_op.create_check_constraint(
            op.f("ck_archive_proofread_revisions_record_origin_valid"),
            "record_origin IN ('native', 'legacy_import')",
        )
        batch_op.create_check_constraint(
            op.f("ck_archive_proofread_revisions_legacy_provenance_consistency"),
            PROOFREAD_PROVENANCE_SQL,
        )
        batch_op.create_unique_constraint(
            "uq_archive_proofread_legacy_source",
            ["legacy_source_table", "legacy_source_id"],
        )


def downgrade() -> None:
    conn = op.get_bind()
    legacy_count = conn.execute(
        sa.text(
            "SELECT count(*) FROM archive_proofread_revisions WHERE record_origin = 'legacy_import'"
        )
    ).scalar_one()
    legacy_sources = conn.execute(
        sa.text(
            "SELECT count(*) FROM archive_sources WHERE record_origin = 'legacy_import'"
        )
    ).scalar_one()
    if legacy_count or legacy_sources:
        raise RuntimeError(
            "0012 cannot be downgraded while legacy-import provenance rows exist; "
            "keep the backup instead of erasing provenance"
        )
    with op.batch_alter_table(
        "archive_proofread_revisions", recreate="always"
    ) as batch_op:
        batch_op.drop_constraint("uq_archive_proofread_legacy_source", type_="unique")
        batch_op.drop_constraint(
            op.f("ck_archive_proofread_revisions_legacy_provenance_consistency"),
            type_="check",
        )
        batch_op.drop_constraint(
            op.f("ck_archive_proofread_revisions_record_origin_valid"), type_="check"
        )
        batch_op.drop_constraint(
            op.f("ck_archive_proofread_revisions_submitted_consistency"), type_="check"
        )
        batch_op.create_check_constraint(
            op.f("ck_archive_proofread_revisions_submitted_consistency"),
            "(status = 'submitted' AND submitted_at IS NOT NULL) "
            "OR (status = 'draft' AND submitted_at IS NULL)",
        )
        batch_op.drop_constraint(
            op.f("fk_archive_proofread_revisions_imported_by_user_id_users"),
            type_="foreignkey",
        )
        for col in (
            "imported_by_user_id",
            "imported_at",
            "legacy_recorded_at_raw",
            "legacy_operator_ref",
            "legacy_original_status",
            "legacy_source_id",
            "legacy_source_table",
            "record_origin",
        ):
            batch_op.drop_column(col)
    with op.batch_alter_table("archive_sources", recreate="always") as batch_op:
        batch_op.drop_constraint(
            op.f("ck_archive_sources_legacy_provenance_consistency"), type_="check"
        )
        batch_op.drop_constraint(
            op.f("ck_archive_sources_record_origin_valid"), type_="check"
        )
        batch_op.drop_constraint(
            op.f("fk_archive_sources_imported_by_user_id_users"), type_="foreignkey"
        )
        for col in (
            "imported_by_user_id",
            "imported_at",
            "legacy_operator_ref",
            "record_origin",
        ):
            batch_op.drop_column(col)
