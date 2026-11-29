"""Request/response schemas for observing locations. Coordinates are geodetic (WGS84)."""

import uuid
from datetime import datetime
from typing import Annotated, Any, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


def _check_tz(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"unknown IANA time zone: {value!r}") from exc
    return value


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
LatDeg = Annotated[float, Field(ge=-90, le=90, description="Geodetic latitude, north positive")]
LonDeg = Annotated[float, Field(ge=-180, le=180, description="Geodetic longitude, east positive")]
ElevationM = Annotated[float, Field(ge=-500, le=9000, description="Height above sea level")]
Tz = Annotated[str, AfterValidator(_check_tz), Field(description="IANA zone, e.g. Asia/Kolkata")]
Bortle = Annotated[int, Field(ge=1, le=9)]
Nelm = Annotated[float, Field(ge=0, le=8, description="Naked-eye limiting magnitude")]


class LocationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    lat_deg: LatDeg
    lon_deg: LonDeg
    elevation_m: ElevationM = 0.0
    tz: Tz
    bortle: Bortle | None = None
    nelm: Nelm | None = None
    is_default: bool = False


class LocationUpdate(BaseModel):
    """Partial update: only fields present in the request are changed."""

    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    lat_deg: LatDeg | None = None
    lon_deg: LonDeg | None = None
    elevation_m: ElevationM | None = None
    tz: Tz | None = None
    bortle: Bortle | None = None
    nelm: Nelm | None = None
    is_default: bool | None = None

    @model_validator(mode="after")
    def _required_fields_not_null(self) -> Self:
        nullable = {"bortle", "nelm"}
        for field in self.model_fields_set - nullable:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self

    def changes(self) -> dict[str, Any]:
        return self.model_dump(exclude_unset=True)


class LocationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    lat_deg: float
    lon_deg: float
    elevation_m: float
    tz: str
    bortle: int | None
    nelm: float | None
    is_default: bool
    created_at: datetime
    updated_at: datetime
