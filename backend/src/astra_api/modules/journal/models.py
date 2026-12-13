"""ORM models for the observation journal (PLAN.md, Data model: observing_session, observation,
blob, observation_media).

Separation (PLAN.md): the session's measured conditions (seeing, transparency, NELM, SQM) are
their own columns; an observation keeps personal visual notes (``description``) and
``conclusions`` in separate fields. Per-observation numeric measurements wait for M5
(docs/ideas.md, observation_measurement).
"""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from astra_api.core.db import Base, TimestampMixin
from astra_science.bodies import MOON, PLANETS, SUN

SOLAR_SYSTEM_BODIES = (SUN, MOON, *PLANETS)
OBSERVATION_KINDS = ("visual", "imaging")
OBSERVATION_STATUSES = ("planned", "logged")
MEDIA_ROLES = ("raw", "display")
# How each session measurement was obtained (data_class 'measured' = observed: by an
# instrument or by the observer, ADR-007 amendment 2026-12-13).
MEASUREMENT_METHODS = ("visual_estimate", "sqm_meter", "instrument")
MEASUREMENTS = ("seeing_antoniadi", "transparency", "nelm", "sqm_mag_arcsec2")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class ObservingSession(TimestampMixin, Base):
    """One observing night at one location. ``night_date`` is the local evening's date by the
    M2 rule (visibility.current_night); ``snapshot`` is taken when the session starts."""

    __tablename__ = "observing_session"
    __table_args__ = (
        UniqueConstraint("location_id", "night_date", name="uq_observing_session_location_night"),
        CheckConstraint("seeing_antoniadi BETWEEN 1 AND 5", name="seeing_antoniadi_range"),
        CheckConstraint("transparency BETWEEN 1 AND 5", name="transparency_range"),
        CheckConstraint("nelm BETWEEN 0 AND 8", name="nelm_range"),
        CheckConstraint("sqm_mag_arcsec2 BETWEEN 10 AND 23", name="sqm_range"),
        *(
            CheckConstraint(_in(f"{m}_method", MEASUREMENT_METHODS), name=f"{m}_method_known")
            for m in MEASUREMENTS
        ),
        *(
            CheckConstraint(f"({m} IS NULL) = ({m}_method IS NULL)", name=f"{m}_has_method")
            for m in MEASUREMENTS
        ),
        CheckConstraint("end_utc IS NULL OR start_utc IS NOT NULL", name="end_needs_start"),
        CheckConstraint("end_utc IS NULL OR end_utc >= start_utc", name="end_after_start"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    location_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("location.id", ondelete="RESTRICT"))
    night_date: Mapped[date]
    start_utc: Mapped[datetime | None]
    end_utc: Mapped[datetime | None]
    # Measured by the observer (data_class 'measured'); all optional.
    seeing_antoniadi: Mapped[int | None] = mapped_column(SmallInteger)  # I-V stored as 1-5
    transparency: Mapped[int | None] = mapped_column(SmallInteger)  # 1 (poor) - 5 (excellent)
    nelm: Mapped[float | None]  # naked-eye limiting magnitude
    sqm_mag_arcsec2: Mapped[float | None]  # Sky Quality Meter reading
    seeing_antoniadi_method: Mapped[str | None] = mapped_column(String(20))
    transparency_method: Mapped[str | None] = mapped_column(String(20))
    nelm_method: Mapped[str | None] = mapped_column(String(20))
    sqm_mag_arcsec2_method: Mapped[str | None] = mapped_column(String(20))
    notes: Mapped[str] = mapped_column(Text, server_default="")
    snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)


class Observation(TimestampMixin, Base):
    """A planned or logged observation of exactly one target: a catalogue object or a Solar
    System body (planets, the Moon and the Sun are not catalogue rows)."""

    __tablename__ = "observation"
    __table_args__ = (
        CheckConstraint("(object_id IS NULL) <> (body IS NULL)", name="exactly_one_target"),
        CheckConstraint(_in("body", SOLAR_SYSTEM_BODIES), name="body_known"),
        CheckConstraint(_in("kind", OBSERVATION_KINDS), name="kind_known"),
        CheckConstraint(_in("status", OBSERVATION_STATUSES), name="status_known"),
        CheckConstraint(
            "status = 'planned' OR observed_at_utc IS NOT NULL", name="logged_has_time"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("observing_session.id", ondelete="CASCADE"), index=True
    )
    object_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("celestial_object.id", ondelete="RESTRICT"), index=True
    )
    body: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(10), server_default="planned")
    kind: Mapped[str] = mapped_column(String(10), server_default="visual")
    observed_at_utc: Mapped[datetime | None]
    telescope_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("telescope.id", ondelete="SET NULL")
    )
    eyepiece_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("eyepiece.id", ondelete="SET NULL")
    )
    barlow_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("barlow.id", ondelete="SET NULL")
    )
    camera_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("camera.id", ondelete="SET NULL")
    )
    filter_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("filter.id", ondelete="SET NULL")
    )
    # Derived optics, computed when the equipment is set and frozen with its inputs, so later
    # edits to an equipment profile do not rewrite history.
    magnification: Mapped[float | None]
    optics: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    description: Mapped[str] = mapped_column(Text, server_default="")  # personal visual notes
    conclusions: Mapped[str] = mapped_column(Text, server_default="")


class Blob(Base):
    """A stored file (ADR-006). ``display_only``: lossy, non-linear images (phone JPEG/HEIC,
    PNG) that must never be offered to photometry."""

    __tablename__ = "blob"
    __table_args__ = (CheckConstraint("size_bytes >= 0", name="size_nonnegative"),)

    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    mime: Mapped[str] = mapped_column(String(100))
    original_filename: Mapped[str | None] = mapped_column(String(255))
    storage_path: Mapped[str] = mapped_column(String(80))  # relative to the blob root
    display_only: Mapped[bool] = mapped_column(Boolean)
    # A display copy (e.g. JPEG of a HEIC) points at the original it was made from.
    derived_from_sha256: Mapped[str | None] = mapped_column(
        ForeignKey("blob.sha256", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ObservationMedia(TimestampMixin, Base):
    __tablename__ = "observation_media"
    __table_args__ = (
        UniqueConstraint(
            "observation_id", "blob_sha256", name="uq_observation_media_observation_blob"
        ),
        CheckConstraint(_in("role", MEDIA_ROLES), name="role_known"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    observation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("observation.id", ondelete="CASCADE"), index=True
    )
    blob_sha256: Mapped[str] = mapped_column(ForeignKey("blob.sha256", ondelete="RESTRICT"))
    role: Mapped[str] = mapped_column(String(10))  # raw = the upload; display = shown in the UI
    caption: Mapped[str] = mapped_column(Text, server_default="")
