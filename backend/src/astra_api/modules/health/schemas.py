"""Health-check response."""

from typing import Literal

from pydantic import BaseModel


class DatabaseStatus(BaseModel):
    ok: bool
    error: str | None = None


class EphemerisStatus(BaseModel):
    loaded: bool
    file: str | None = None


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    database: DatabaseStatus
    ephemeris: EphemerisStatus
