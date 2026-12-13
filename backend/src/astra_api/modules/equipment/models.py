"""ORM models for equipment profiles (PLAN.md, Data model: telescope, eyepiece, camera, filter).

Units are in the field names. Optics derived from these (magnification, field, exit pupil)
are computed by astra_science.optics, never typed in by hand.
"""

import uuid

from sqlalchemy import CheckConstraint, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from astra_api.core.db import Base, TimestampMixin

TELESCOPE_KINDS = ("refractor", "reflector", "catadioptric", "binoculars", "other")


class Telescope(TimestampMixin, Base):
    __tablename__ = "telescope"
    __table_args__ = (
        CheckConstraint("aperture_mm > 0", name="aperture_mm_positive"),
        CheckConstraint("focal_length_mm > 0", name="focal_length_mm_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    kind: Mapped[str] = mapped_column(String(20))
    aperture_mm: Mapped[float]
    focal_length_mm: Mapped[float]
    mount: Mapped[str | None] = mapped_column(String(100))
    notes: Mapped[str] = mapped_column(Text, server_default="")


class Eyepiece(TimestampMixin, Base):
    __tablename__ = "eyepiece"
    __table_args__ = (
        CheckConstraint("focal_length_mm > 0", name="focal_length_mm_positive"),
        CheckConstraint("afov_deg > 0 AND afov_deg <= 120", name="afov_deg_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    focal_length_mm: Mapped[float]
    afov_deg: Mapped[float]
    notes: Mapped[str] = mapped_column(Text, server_default="")


class Barlow(TimestampMixin, Base):
    __tablename__ = "barlow"
    __table_args__ = (CheckConstraint("factor > 0", name="factor_positive"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    factor: Mapped[float]
    notes: Mapped[str] = mapped_column(Text, server_default="")


class Camera(TimestampMixin, Base):
    __tablename__ = "camera"
    __table_args__ = (
        CheckConstraint("pixel_um > 0", name="pixel_um_positive"),
        CheckConstraint("width_px > 0 AND height_px > 0", name="size_px_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    pixel_um: Mapped[float]
    width_px: Mapped[int]
    height_px: Mapped[int]
    notes: Mapped[str] = mapped_column(Text, server_default="")


class Filter(TimestampMixin, Base):
    __tablename__ = "filter"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    band: Mapped[str] = mapped_column(String(30))  # e.g. V, R, L, UHC, OIII, H-alpha, ND
    notes: Mapped[str] = mapped_column(Text, server_default="")
