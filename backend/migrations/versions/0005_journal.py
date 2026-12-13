"""journal

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-13

Observation journal (PLAN.md, Data model): observing_session (one per location and night, with
measured conditions and the start snapshot), observation (exactly one target: a catalogue
object or a Solar System body), blob (ADR-006 content-addressed files) and observation_media.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "blob",
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("mime", sa.String(length=100), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.Column("storage_path", sa.String(length=80), nullable=False),
        sa.Column("display_only", sa.Boolean(), nullable=False),
        sa.Column("derived_from_sha256", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("size_bytes >= 0", name=op.f("ck_blob_size_nonnegative")),
        sa.ForeignKeyConstraint(
            ["derived_from_sha256"],
            ["blob.sha256"],
            name=op.f("fk_blob_derived_from_sha256_blob"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("sha256", name=op.f("pk_blob")),
    )
    op.create_table(
        "observing_session",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=False),
        sa.Column("night_date", sa.Date(), nullable=False),
        sa.Column("start_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("seeing_antoniadi", sa.SmallInteger(), nullable=True),
        sa.Column("transparency", sa.SmallInteger(), nullable=True),
        sa.Column("nelm", sa.Float(), nullable=True),
        sa.Column("sqm_mag_arcsec2", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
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
            "end_utc IS NULL OR end_utc >= start_utc",
            name=op.f("ck_observing_session_end_after_start"),
        ),
        sa.CheckConstraint(
            "end_utc IS NULL OR start_utc IS NOT NULL",
            name=op.f("ck_observing_session_end_needs_start"),
        ),
        sa.CheckConstraint("nelm BETWEEN 0 AND 8", name=op.f("ck_observing_session_nelm_range")),
        sa.CheckConstraint(
            "seeing_antoniadi BETWEEN 1 AND 5",
            name=op.f("ck_observing_session_seeing_antoniadi_range"),
        ),
        sa.CheckConstraint(
            "sqm_mag_arcsec2 BETWEEN 10 AND 23", name=op.f("ck_observing_session_sqm_range")
        ),
        sa.CheckConstraint(
            "transparency BETWEEN 1 AND 5", name=op.f("ck_observing_session_transparency_range")
        ),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["location.id"],
            name=op.f("fk_observing_session_location_id_location"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_observing_session")),
        sa.UniqueConstraint(
            "location_id", "night_date", name="uq_observing_session_location_night"
        ),
    )
    op.create_table(
        "observation",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("object_id", sa.Uuid(), nullable=True),
        sa.Column("body", sa.String(length=20), nullable=True),
        sa.Column("status", sa.String(length=10), server_default="planned", nullable=False),
        sa.Column("kind", sa.String(length=10), server_default="visual", nullable=False),
        sa.Column("observed_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("telescope_id", sa.Uuid(), nullable=True),
        sa.Column("eyepiece_id", sa.Uuid(), nullable=True),
        sa.Column("barlow_id", sa.Uuid(), nullable=True),
        sa.Column("camera_id", sa.Uuid(), nullable=True),
        sa.Column("filter_id", sa.Uuid(), nullable=True),
        sa.Column("magnification", sa.Float(), nullable=True),
        sa.Column("optics", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("conclusions", sa.Text(), server_default="", nullable=False),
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
            "body IN ('sun', 'moon', 'mercury', 'venus', 'mars', 'jupiter', 'saturn', "
            "'uranus', 'neptune')",
            name=op.f("ck_observation_body_known"),
        ),
        sa.CheckConstraint("kind IN ('visual', 'imaging')", name=op.f("ck_observation_kind_known")),
        sa.CheckConstraint(
            "status = 'planned' OR observed_at_utc IS NOT NULL",
            name=op.f("ck_observation_logged_has_time"),
        ),
        sa.CheckConstraint(
            "status IN ('planned', 'logged')", name=op.f("ck_observation_status_known")
        ),
        sa.CheckConstraint(
            "(object_id IS NULL) <> (body IS NULL)", name=op.f("ck_observation_exactly_one_target")
        ),
        sa.ForeignKeyConstraint(
            ["barlow_id"],
            ["barlow.id"],
            name=op.f("fk_observation_barlow_id_barlow"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["camera_id"],
            ["camera.id"],
            name=op.f("fk_observation_camera_id_camera"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["eyepiece_id"],
            ["eyepiece.id"],
            name=op.f("fk_observation_eyepiece_id_eyepiece"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["filter_id"],
            ["filter.id"],
            name=op.f("fk_observation_filter_id_filter"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["object_id"],
            ["celestial_object.id"],
            name=op.f("fk_observation_object_id_celestial_object"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["observing_session.id"],
            name=op.f("fk_observation_session_id_observing_session"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["telescope_id"],
            ["telescope.id"],
            name=op.f("fk_observation_telescope_id_telescope"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_observation")),
    )
    op.create_index(op.f("ix_observation_object_id"), "observation", ["object_id"], unique=False)
    op.create_index(op.f("ix_observation_session_id"), "observation", ["session_id"], unique=False)
    op.create_table(
        "observation_media",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("observation_id", sa.Uuid(), nullable=False),
        sa.Column("blob_sha256", sa.String(length=64), nullable=False),
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.Column("caption", sa.Text(), server_default="", nullable=False),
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
            "role IN ('raw', 'display')", name=op.f("ck_observation_media_role_known")
        ),
        sa.ForeignKeyConstraint(
            ["blob_sha256"],
            ["blob.sha256"],
            name=op.f("fk_observation_media_blob_sha256_blob"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["observation_id"],
            ["observation.id"],
            name=op.f("fk_observation_media_observation_id_observation"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_observation_media")),
        sa.UniqueConstraint(
            "observation_id", "blob_sha256", name="uq_observation_media_observation_blob"
        ),
    )
    op.create_index(
        op.f("ix_observation_media_observation_id"),
        "observation_media",
        ["observation_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_observation_media_observation_id"), table_name="observation_media")
    op.drop_table("observation_media")
    op.drop_index(op.f("ix_observation_session_id"), table_name="observation")
    op.drop_index(op.f("ix_observation_object_id"), table_name="observation")
    op.drop_table("observation")
    op.drop_table("observing_session")
    op.drop_table("blob")
