"""measurement method

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-13

How each session measurement was obtained: visual_estimate, sqm_meter or instrument (decided
2026-12-13; ADR-007 amendment: 'measured' = observed, by an instrument or by the observer).
Existing values get the method they can only have had: seeing, transparency and NELM are
visual estimates, an SQM value came from an SQM meter. A method is present exactly when its
value is.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEFAULTS = {
    "seeing_antoniadi": "visual_estimate",
    "transparency": "visual_estimate",
    "nelm": "visual_estimate",
    "sqm_mag_arcsec2": "sqm_meter",
}
METHODS = "('visual_estimate', 'sqm_meter', 'instrument')"


def upgrade() -> None:
    for m, default in DEFAULTS.items():
        op.add_column("observing_session", sa.Column(f"{m}_method", sa.String(20), nullable=True))
        op.execute(f"UPDATE observing_session SET {m}_method = '{default}' WHERE {m} IS NOT NULL")
        op.create_check_constraint(
            op.f(f"ck_observing_session_{m}_method_known"),
            "observing_session",
            f"{m}_method IN {METHODS}",
        )
        op.create_check_constraint(
            op.f(f"ck_observing_session_{m}_has_method"),
            "observing_session",
            f"({m} IS NULL) = ({m}_method IS NULL)",
        )


def downgrade() -> None:
    for m in DEFAULTS:
        op.drop_constraint(op.f(f"ck_observing_session_{m}_has_method"), "observing_session")
        op.drop_constraint(op.f(f"ck_observing_session_{m}_method_known"), "observing_session")
        op.drop_column("observing_session", f"{m}_method")
