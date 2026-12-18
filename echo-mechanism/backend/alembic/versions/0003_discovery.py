"""add echo pool tags, preferences, views and recommendation weights

Revision ID: 0003_discovery
Revises: 0002_user_sessions
Create Date: 2026-12-18
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_discovery"
down_revision: str | Sequence[str] | None = "0002_user_sessions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tags",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=30), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(trim(name)) > 0", name=op.f("ck_tags_name_not_empty")
        ),
        sa.CheckConstraint("length(name) <= 30", name=op.f("ck_tags_name_length")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tags")),
        sa.UniqueConstraint("name", name="uq_tags_name"),
    )

    op.create_table(
        "origin_tags",
        sa.Column("origin_id", sa.Uuid(), nullable=False),
        sa.Column("tag_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["origin_id"],
            ["origins.id"],
            name=op.f("fk_origin_tags_origin_id_origins"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"],
            ["tags.id"],
            name=op.f("fk_origin_tags_tag_id_tags"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("origin_id", "tag_id", name=op.f("pk_origin_tags")),
    )
    op.create_index("ix_origin_tags_tag", "origin_tags", ["tag_id"])
    op.create_index("ix_origin_tags_origin", "origin_tags", ["origin_id"])

    op.create_table(
        "user_topic_preferences",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("tag_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_topic_preferences_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["tag_id"],
            ["tags.id"],
            name=op.f("fk_user_topic_preferences_tag_id_tags"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "user_id", "tag_id", name=op.f("pk_user_topic_preferences")
        ),
    )
    op.create_index(
        "ix_user_topic_preferences_tag", "user_topic_preferences", ["tag_id"]
    )

    op.create_table(
        "origin_views",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("origin_id", sa.Uuid(), nullable=False),
        sa.Column(
            "viewed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_origin_views_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["origin_id"],
            ["origins.id"],
            name=op.f("fk_origin_views_origin_id_origins"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "origin_id", name=op.f("pk_origin_views")),
    )
    op.create_index("ix_origin_views_viewed_at", "origin_views", ["viewed_at"])
    op.create_index("ix_origin_views_origin", "origin_views", ["origin_id"])

    op.create_table(
        "discovery_settings",
        sa.Column("id", sa.Integer(), server_default="1", nullable=False),
        sa.Column("unanswered", sa.Integer(), server_default="30", nullable=False),
        sa.Column(
            "historical_distance", sa.Integer(), server_default="20", nullable=False
        ),
        sa.Column(
            "topic_preference", sa.Integer(), server_default="15", nullable=False
        ),
        sa.Column(
            "long_undiscovered", sa.Integer(), server_default="15", nullable=False
        ),
        sa.Column("anniversary", sa.Integer(), server_default="10", nullable=False),
        sa.Column(
            "random_exploration", sa.Integer(), server_default="10", nullable=False
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint("id = 1", name=op.f("ck_discovery_settings_single_row")),
        sa.CheckConstraint(
            "unanswered BETWEEN 0 AND 100",
            name=op.f("ck_discovery_settings_unanswered_range"),
        ),
        sa.CheckConstraint(
            "historical_distance BETWEEN 0 AND 100",
            name=op.f("ck_discovery_settings_historical_distance_range"),
        ),
        sa.CheckConstraint(
            "topic_preference BETWEEN 0 AND 100",
            name=op.f("ck_discovery_settings_topic_preference_range"),
        ),
        sa.CheckConstraint(
            "long_undiscovered BETWEEN 0 AND 100",
            name=op.f("ck_discovery_settings_long_undiscovered_range"),
        ),
        sa.CheckConstraint(
            "anniversary BETWEEN 0 AND 100",
            name=op.f("ck_discovery_settings_anniversary_range"),
        ),
        sa.CheckConstraint(
            "random_exploration BETWEEN 0 AND 100",
            name=op.f("ck_discovery_settings_random_exploration_range"),
        ),
        sa.CheckConstraint(
            "unanswered + historical_distance + topic_preference "
            "+ long_undiscovered + anniversary + random_exploration = 100",
            name=op.f("ck_discovery_settings_weights_sum_100"),
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"],
            ["users.id"],
            name=op.f("fk_discovery_settings_updated_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_discovery_settings")),
    )
    settings_table = sa.table(
        "discovery_settings",
        sa.column("id", sa.Integer()),
    )
    op.bulk_insert(settings_table, [{"id": 1}])


def downgrade() -> None:
    op.drop_table("discovery_settings")
    op.drop_index("ix_origin_views_origin", table_name="origin_views")
    op.drop_index("ix_origin_views_viewed_at", table_name="origin_views")
    op.drop_table("origin_views")
    op.drop_index("ix_user_topic_preferences_tag", table_name="user_topic_preferences")
    op.drop_table("user_topic_preferences")
    op.drop_index("ix_origin_tags_origin", table_name="origin_tags")
    op.drop_index("ix_origin_tags_tag", table_name="origin_tags")
    op.drop_table("origin_tags")
    op.drop_table("tags")
