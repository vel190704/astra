"""Health-check response."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

IERS_STALE_DAYS = 90


class DatabaseStatus(BaseModel):
    ok: bool
    error: str | None = None


class EphemerisStatus(BaseModel):
    loaded: bool
    file: str | None = None


class EarthOrientationStatus(BaseModel):
    """IERS data behind UT1 and polar motion (ADR-012)."""

    source: str
    iers_data_date: date = Field(description="Last day with a measured UT1-UTC value")
    predicted_until: date = Field(description="Last day covered by IERS predictions")
    age_days: int
    stale: bool = Field(description=f"True when older than {IERS_STALE_DAYS} days")


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    database: DatabaseStatus
    ephemeris: EphemerisStatus
    earth_orientation: EarthOrientationStatus | None = None
    warnings: list[str] = Field(default_factory=list)
