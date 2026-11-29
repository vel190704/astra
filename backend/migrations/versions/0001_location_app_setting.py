"""location and app_setting tables; enable pg_trgm

Revision ID: 0001
Revises:
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.create_table(
        "location",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("lat_deg", sa.Float(), nullable=False),
        sa.Column("lon_deg", sa.Float(), nullable=False),
        sa.Column("elevation_m", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("tz", sa.String(64), nullable=False),
        sa.Column("bortle", sa.SmallInteger(), nullable=True),
        sa.Column("nelm", sa.Float(), nullable=True),
        sa.Column("is_default", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("lat_deg BETWEEN -90 AND 90", name="ck_location_lat_deg_range"),
        sa.CheckConstraint("lon_deg BETWEEN -180 AND 180", name="ck_location_lon_deg_range"),
        sa.CheckConstraint("bortle BETWEEN 1 AND 9", name="ck_location_bortle_range"),
        sa.CheckConstraint("nelm BETWEEN 0 AND 8", name="ck_location_nelm_range"),
        sa.PrimaryKeyConstraint("id", name="pk_location"),
        sa.UniqueConstraint("name", name="uq_location_name"),
    )
    op.create_index(
        "uq_location_single_default",
        "location",
        ["is_default"],
        unique=True,
        postgresql_where=sa.text("is_default"),
    )
    op.create_table(
        "app_setting",
        sa.Column("key", sa.String(100), nullable=False),
        sa.Column("value", postgresql.JSONB(), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("key", name="pk_app_setting"),
    )


def downgrade() -> None:
    op.drop_table("app_setting")
    op.drop_index("uq_location_single_default", table_name="location")
    op.drop_table("location")
    # pg_trgm is left installed: other objects may come to depend on it.
