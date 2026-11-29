"""ORM model for saved observing locations (PLAN.md, Data model: `location`)."""

import uuid

from sqlalchemy import CheckConstraint, Index, SmallInteger, String, text
from sqlalchemy.orm import Mapped, mapped_column

from astra_api.core.db import Base, TimestampMixin


class Location(TimestampMixin, Base):
    __tablename__ = "location"
    __table_args__ = (
        CheckConstraint("lat_deg BETWEEN -90 AND 90", name="lat_deg_range"),
        CheckConstraint("lon_deg BETWEEN -180 AND 180", name="lon_deg_range"),
        CheckConstraint("bortle BETWEEN 1 AND 9", name="bortle_range"),
        CheckConstraint("nelm BETWEEN 0 AND 8", name="nelm_range"),
        # At most one default; the service guarantees at least one.
        Index(
            "uq_location_single_default",
            "is_default",
            unique=True,
            postgresql_where=text("is_default"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    lat_deg: Mapped[float]  # geodetic latitude, WGS84, north positive
    lon_deg: Mapped[float]  # geodetic longitude, WGS84, east positive
    elevation_m: Mapped[float] = mapped_column(server_default=text("0"))
    tz: Mapped[str] = mapped_column(String(64))  # IANA zone, used only for display
    bortle: Mapped[int | None] = mapped_column(SmallInteger)
    nelm: Mapped[float | None]  # naked-eye limiting magnitude
    is_default: Mapped[bool] = mapped_column(server_default=text("false"))
