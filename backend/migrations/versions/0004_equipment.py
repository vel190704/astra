"""equipment

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-13

Equipment profiles (PLAN.md, Data model: telescope, eyepiece, camera, filter) plus Barlow
lenses; units in field names, positive-value checks, unique names.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "barlow",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("factor", sa.Float(), nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("factor > 0", name=op.f("ck_barlow_factor_positive")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_barlow")),
        sa.UniqueConstraint("name", name=op.f("uq_barlow_name")),
    )
    op.create_table(
        "camera",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("pixel_um", sa.Float(), nullable=False),
        sa.Column("width_px", sa.Integer(), nullable=False),
        sa.Column("height_px", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("pixel_um > 0", name=op.f("ck_camera_pixel_um_positive")),
        sa.CheckConstraint(
            "width_px > 0 AND height_px > 0", name=op.f("ck_camera_size_px_positive")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_camera")),
        sa.UniqueConstraint("name", name=op.f("uq_camera_name")),
    )
    op.create_table(
        "eyepiece",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("focal_length_mm", sa.Float(), nullable=False),
        sa.Column("afov_deg", sa.Float(), nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "afov_deg > 0 AND afov_deg <= 120", name=op.f("ck_eyepiece_afov_deg_range")
        ),
        sa.CheckConstraint(
            "focal_length_mm > 0", name=op.f("ck_eyepiece_focal_length_mm_positive")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_eyepiece")),
        sa.UniqueConstraint("name", name=op.f("uq_eyepiece_name")),
    )
    op.create_table(
        "filter",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("band", sa.String(length=30), nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_filter")),
        sa.UniqueConstraint("name", name=op.f("uq_filter_name")),
    )
    op.create_table(
        "telescope",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("aperture_mm", sa.Float(), nullable=False),
        sa.Column("focal_length_mm", sa.Float(), nullable=False),
        sa.Column("mount", sa.String(length=100), nullable=True),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("aperture_mm > 0", name=op.f("ck_telescope_aperture_mm_positive")),
        sa.CheckConstraint(
            "focal_length_mm > 0", name=op.f("ck_telescope_focal_length_mm_positive")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_telescope")),
        sa.UniqueConstraint("name", name=op.f("uq_telescope_name")),
    )


def downgrade() -> None:
    op.drop_table("telescope")
    op.drop_table("filter")
    op.drop_table("eyepiece")
    op.drop_table("camera")
    op.drop_table("barlow")
