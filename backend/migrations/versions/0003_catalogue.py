"""catalogue: catalogue_source, celestial_object, object_alias; data_class enum

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-06

The data_class enum (ADR-007) is shared later by dataset and analysis_result (M5/M6).
object_alias.alias_norm has a btree index for exact matches and a pg_trgm GIN index for
fuzzy search (pg_trgm is enabled by 0001).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "catalogue_source",
        sa.Column("key", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("filename", sa.String(length=100), nullable=False),
        sa.Column("licence", sa.String(length=100), nullable=False),
        sa.Column("licence_url", sa.Text(), nullable=False),
        sa.Column("attribution", sa.Text(), nullable=False),
        sa.Column("version", sa.String(length=100), nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "loaded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_catalogue_source")),
    )
    op.create_table(
        "celestial_object",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("catalogue_key", sa.String(length=40), nullable=False),
        sa.Column("source_key", sa.String(length=40), nullable=False),
        sa.Column("primary_name", sa.String(length=100), nullable=False),
        sa.Column("object_type", sa.String(length=30), nullable=False),
        sa.Column("source_type", sa.String(length=10), nullable=True),
        sa.Column("ra_deg", sa.Float(), nullable=False),
        sa.Column("dec_deg", sa.Float(), nullable=False),
        sa.Column("frame", sa.String(length=10), server_default="ICRS", nullable=False),
        sa.Column("epoch", sa.String(length=10), nullable=False),
        sa.Column("epoch_tdb_jd", sa.Float(), nullable=False),
        sa.Column("pm_ra_mas_yr", sa.Float(), nullable=True),
        sa.Column("pm_dec_mas_yr", sa.Float(), nullable=True),
        sa.Column("parallax_mas", sa.Float(), nullable=True),
        sa.Column("vmag", sa.Float(), nullable=True),
        sa.Column("bmag", sa.Float(), nullable=True),
        sa.Column("b_v", sa.Float(), nullable=True),
        sa.Column("sp_type", sa.String(length=20), nullable=True),
        sa.Column("size_major_arcmin", sa.Float(), nullable=True),
        sa.Column("size_minor_arcmin", sa.Float(), nullable=True),
        sa.Column("position_angle_deg", sa.Float(), nullable=True),
        sa.Column("surface_brightness", sa.Float(), nullable=True),
        sa.Column("constellation", sa.String(length=3), nullable=True),
        sa.Column("hip", sa.Integer(), nullable=True),
        sa.Column("map_visible", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "data_class",
            sa.Enum("measured", "catalogue", "derived", "simulated", name="data_class"),
            server_default="catalogue",
            nullable=False,
        ),
        sa.Column(
            "extra",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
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
            "dec_deg BETWEEN -90 AND 90", name=op.f("ck_celestial_object_dec_deg_range")
        ),
        sa.CheckConstraint(
            "ra_deg >= 0 AND ra_deg < 360", name=op.f("ck_celestial_object_ra_deg_range")
        ),
        sa.ForeignKeyConstraint(
            ["source_key"],
            ["catalogue_source.key"],
            name=op.f("fk_celestial_object_source_key_catalogue_source"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_celestial_object")),
        sa.UniqueConstraint("catalogue_key", name=op.f("uq_celestial_object_catalogue_key")),
        sa.UniqueConstraint("hip", name=op.f("uq_celestial_object_hip")),
    )
    op.create_index(
        "ix_celestial_object_map",
        "celestial_object",
        ["vmag"],
        unique=False,
        postgresql_where=sa.text("map_visible"),
    )
    op.create_index("ix_celestial_object_type", "celestial_object", ["object_type"], unique=False)
    op.create_index("ix_celestial_object_vmag", "celestial_object", ["vmag"], unique=False)
    op.create_table(
        "object_alias",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("object_id", sa.Uuid(), nullable=False),
        sa.Column("alias", sa.String(length=120), nullable=False),
        sa.Column("alias_norm", sa.String(length=120), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("source_key", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(
            ["object_id"],
            ["celestial_object.id"],
            name=op.f("fk_object_alias_object_id_celestial_object"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_key"],
            ["catalogue_source.key"],
            name=op.f("fk_object_alias_source_key_catalogue_source"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_object_alias")),
    )
    op.create_index("ix_object_alias_norm", "object_alias", ["alias_norm"], unique=False)
    op.create_index(
        "ix_object_alias_norm_trgm",
        "object_alias",
        ["alias_norm"],
        unique=False,
        postgresql_using="gin",
        postgresql_ops={"alias_norm": "gin_trgm_ops"},
    )
    op.create_index(
        "uq_object_alias_object_norm", "object_alias", ["object_id", "alias_norm"], unique=True
    )


def downgrade() -> None:
    op.drop_index("uq_object_alias_object_norm", table_name="object_alias")
    op.drop_index(
        "ix_object_alias_norm_trgm",
        table_name="object_alias",
        postgresql_using="gin",
        postgresql_ops={"alias_norm": "gin_trgm_ops"},
    )
    op.drop_index("ix_object_alias_norm", table_name="object_alias")
    op.drop_table("object_alias")
    op.drop_index("ix_celestial_object_vmag", table_name="celestial_object")
    op.drop_index("ix_celestial_object_type", table_name="celestial_object")
    op.drop_index(
        "ix_celestial_object_map",
        table_name="celestial_object",
        postgresql_where=sa.text("map_visible"),
    )
    op.drop_table("celestial_object")
    op.drop_table("catalogue_source")
    sa.Enum(name="data_class").drop(op.get_bind(), checkfirst=True)
