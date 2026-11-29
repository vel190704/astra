"""seed Chennai as the default observing location

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-29

Coordinates per CLAUDE.md: 13.0827 N, 80.2707 E, ~6 m, Asia/Kolkata.
Bortle and NELM are deliberately left NULL: they are to be judged from the real sky.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        sa.text(
            "INSERT INTO location (id, name, lat_deg, lon_deg, elevation_m, tz, is_default) "
            "VALUES (gen_random_uuid(), 'Chennai', 13.0827, 80.2707, 6, 'Asia/Kolkata', "
            "NOT EXISTS (SELECT 1 FROM location WHERE is_default)) "
            "ON CONFLICT (name) DO NOTHING"
        )
    )


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM location WHERE name = 'Chennai'"))
