"""add append-only archive OCR run history

Revision ID: 0010_archive_ocr_runs
Revises: 0009_archive_origin_links
Create Date: 2026-12-20 10:20:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0010_archive_ocr_runs"
down_revision: str | Sequence[str] | None = "0009_archive_origin_links"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "archive_ocr_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("archive_page_id", sa.Uuid(), nullable=False),
        sa.Column("archive_file_id", sa.Uuid(), nullable=False),
        sa.Column("input_sha256", sa.String(length=64), nullable=False),
        sa.Column("input_media_type", sa.String(length=100), nullable=False),
        sa.Column("source_type", sa.String(length=16), nullable=False),
        sa.Column("page_id", sa.String(length=200), nullable=False),
        sa.Column("region_id", sa.String(length=64), nullable=True),
        sa.Column("region_ordinal", sa.Integer(), nullable=True),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("model_version", sa.String(length=100), nullable=True),
        sa.Column("prompt_version", sa.String(length=64), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("raw_response", sa.Text(), nullable=True),
        sa.Column("blocks", sa.JSON(), nullable=True),
        sa.Column("uncertain_marks", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("error_type", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "external_confirmed",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("external_processing_basis", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name=op.f("ck_archive_ocr_runs_confidence_range"),
        ),
        sa.CheckConstraint(
            "length(trim(model)) > 0",
            name=op.f("ck_archive_ocr_runs_model_not_empty"),
        ),
        sa.CheckConstraint(
            "length(trim(page_id)) > 0",
            name=op.f("ck_archive_ocr_runs_page_id_not_empty"),
        ),
        sa.CheckConstraint(
            "length(trim(provider)) > 0",
            name=op.f("ck_archive_ocr_runs_provider_not_empty"),
        ),
        sa.CheckConstraint(
            "(source_type = 'region' AND region_id IS NOT NULL AND region_ordinal IS NOT NULL) "
            "OR (source_type <> 'region' AND region_id IS NULL AND region_ordinal IS NULL)",
            name=op.f("ck_archive_ocr_runs_region_fields_consistent"),
        ),
        sa.CheckConstraint(
            "source_type IN ('page', 'original', 'region')",
            name=op.f("ck_archive_ocr_runs_source_type_valid"),
        ),
        sa.CheckConstraint(
            "status IN ('succeeded', 'failed', 'timeout')",
            name=op.f("ck_archive_ocr_runs_status_valid"),
        ),
        sa.CheckConstraint(
            "version_no > 0",
            name=op.f("ck_archive_ocr_runs_version_no_positive"),
        ),
        sa.ForeignKeyConstraint(
            ["archive_file_id"],
            ["archive_files.id"],
            name=op.f("fk_archive_ocr_runs_archive_file_id_archive_files"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["archive_page_id"],
            ["archive_pages.id"],
            name=op.f("fk_archive_ocr_runs_archive_page_id_archive_pages"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_archive_ocr_runs_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_archive_ocr_runs")),
        sa.UniqueConstraint(
            "archive_page_id",
            "version_no",
            name="uq_archive_ocr_runs_page_version",
        ),
    )
    op.create_index(
        "ix_archive_ocr_runs_page_version",
        "archive_ocr_runs",
        ["archive_page_id", "version_no"],
        unique=False,
    )
    op.create_index(
        "ix_archive_ocr_runs_page_created",
        "archive_ocr_runs",
        ["archive_page_id", "created_at"],
        unique=False,
    )
    # 人工校对版本可选记录“最初从哪一次 OCR 结果载入”；人工修改/提交仍走原有版本链。
    op.add_column(
        "archive_proofread_revisions",
        sa.Column("source_ocr_run_id", sa.Uuid(), nullable=True),
    )
    op.create_index(
        "ix_archive_proofread_revisions_source_ocr_run",
        "archive_proofread_revisions",
        ["source_ocr_run_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_archive_proofread_revisions_source_ocr_run",
        table_name="archive_proofread_revisions",
    )
    op.drop_column("archive_proofread_revisions", "source_ocr_run_id")
    op.drop_index("ix_archive_ocr_runs_page_created", table_name="archive_ocr_runs")
    op.drop_index("ix_archive_ocr_runs_page_version", table_name="archive_ocr_runs")
    op.drop_table("archive_ocr_runs")
