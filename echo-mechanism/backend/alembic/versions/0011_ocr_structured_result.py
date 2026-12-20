"""add structured Mohe vision result to OCR runs

Revision ID: 0011_ocr_structured_result
Revises: 0010_archive_ocr_runs
Create Date: 2026-12-20 11:10:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0011_ocr_structured_result"
down_revision: str | Sequence[str] | None = "0010_archive_ocr_runs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "archive_ocr_runs",
        sa.Column("structured_result", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("archive_ocr_runs", "structured_result")
