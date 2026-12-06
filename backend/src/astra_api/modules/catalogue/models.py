"""ORM models for the local object catalogue (PLAN.md, Data model; ADR-007).

Positions are stored as published: Hipparcos in ICRS at epoch J1991.25, OpenNGC in
ICRS/J2000. Proper motion is applied at query time (astra_science.catalogue).
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from astra_api.core.db import Base, TimestampMixin

DATA_CLASSES = ("measured", "catalogue", "derived", "simulated")
DataClassEnum = Enum(*DATA_CLASSES, name="data_class")


class CatalogueSource(Base):
    """One pinned source file with its licence and attribution."""

    __tablename__ = "catalogue_source"

    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))
    filename: Mapped[str] = mapped_column(String(100))
    licence: Mapped[str] = mapped_column(String(100))
    licence_url: Mapped[str] = mapped_column(Text)
    attribution: Mapped[str] = mapped_column(Text)
    version: Mapped[str] = mapped_column(String(100))
    notes: Mapped[str] = mapped_column(Text, server_default="")
    loaded_at: Mapped[datetime] = mapped_column(server_default=func.now())


class CelestialObject(TimestampMixin, Base):
    __tablename__ = "celestial_object"
    __table_args__ = (
        CheckConstraint("ra_deg >= 0 AND ra_deg < 360", name="ra_deg_range"),
        CheckConstraint("dec_deg BETWEEN -90 AND 90", name="dec_deg_range"),
        Index("ix_celestial_object_vmag", "vmag"),
        Index("ix_celestial_object_type", "object_type"),
        Index("ix_celestial_object_map", "vmag", postgresql_where=text("map_visible")),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    catalogue_key: Mapped[str] = mapped_column(String(40), unique=True)  # e.g. "hip:27989"
    source_key: Mapped[str] = mapped_column(ForeignKey("catalogue_source.key"))
    primary_name: Mapped[str] = mapped_column(String(100))
    object_type: Mapped[str] = mapped_column(String(30))  # star, galaxy, open_cluster, ...
    source_type: Mapped[str | None] = mapped_column(String(10))  # code as published ("OCl")
    ra_deg: Mapped[float]  # ICRS, at `epoch`
    dec_deg: Mapped[float]
    frame: Mapped[str] = mapped_column(String(10), server_default="ICRS")
    epoch: Mapped[str] = mapped_column(String(10))  # "J1991.25", "J2000.0"
    epoch_tdb_jd: Mapped[float]
    pm_ra_mas_yr: Mapped[float | None]  # mu_alpha * cos(dec)
    pm_dec_mas_yr: Mapped[float | None]
    parallax_mas: Mapped[float | None]
    vmag: Mapped[float | None]
    bmag: Mapped[float | None]
    b_v: Mapped[float | None]
    sp_type: Mapped[str | None] = mapped_column(String(20))
    size_major_arcmin: Mapped[float | None]
    size_minor_arcmin: Mapped[float | None]
    position_angle_deg: Mapped[float | None]
    surface_brightness: Mapped[float | None]  # mag / arcsec^2 (OpenNGC SurfBr)
    constellation: Mapped[str | None] = mapped_column(String(3))
    hip: Mapped[int | None] = mapped_column(Integer, unique=True)
    map_visible: Mapped[bool] = mapped_column(server_default=text("false"))
    data_class: Mapped[str] = mapped_column(DataClassEnum, server_default="catalogue")
    extra: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))

    aliases: Mapped[list["ObjectAlias"]] = relationship(
        back_populates="obj", cascade="all, delete-orphan", passive_deletes=True
    )
    source: Mapped[CatalogueSource] = relationship()


class ObjectAlias(Base):
    __tablename__ = "object_alias"
    __table_args__ = (
        Index("uq_object_alias_object_norm", "object_id", "alias_norm", unique=True),
        Index("ix_object_alias_norm", "alias_norm"),
        Index(
            "ix_object_alias_norm_trgm",
            "alias_norm",
            postgresql_using="gin",
            postgresql_ops={"alias_norm": "gin_trgm_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    object_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("celestial_object.id", ondelete="CASCADE")
    )
    alias: Mapped[str] = mapped_column(String(120))  # as displayed, e.g. "M42"
    alias_norm: Mapped[str] = mapped_column(String(120))  # astra_science.designations
    kind: Mapped[str] = mapped_column(String(20))  # proper_name, bayer, flamsteed, hip, ...
    source_key: Mapped[str] = mapped_column(ForeignKey("catalogue_source.key"))

    obj: Mapped[CelestialObject] = relationship(back_populates="aliases")
