"""Schemas for /objects. Catalogue values carry data_class 'catalogue'; values computed by
ASTRA (position at an epoch, visibility) carry 'derived' (ADR-007)."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from astra_api.modules.sky.schemas import AltitudePoint, Meta, RefractionParam


class SearchHit(BaseModel):
    id: uuid.UUID
    primary_name: str
    object_type: str
    constellation: str | None
    vmag: float | None
    matched_alias: str = Field(description="The alias that matched the query")
    score: float = Field(description="1 exact, 0.9 prefix, else trigram similarity")


class AliasRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    alias: str
    kind: str
    source_key: str


class SourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    title: str
    url: str
    licence: str
    licence_url: str
    attribution: str
    version: str


class EpochPosition(BaseModel):
    data_class: Literal["derived"] = "derived"
    ra_deg: float
    dec_deg: float
    frame: Literal["ICRS"] = "ICRS"
    epoch: str = Field(description="e.g. J2026.93")
    method: str


class ObjectDetail(BaseModel):
    data_class: Literal["catalogue"] = "catalogue"
    id: uuid.UUID
    primary_name: str
    object_type: str
    source_type: str | None
    ra_deg: float = Field(description="As published, ICRS at `epoch`")
    dec_deg: float
    frame: str
    epoch: str
    pm_ra_mas_yr: float | None = Field(description="mu_alpha * cos(dec)")
    pm_dec_mas_yr: float | None
    parallax_mas: float | None
    vmag: float | None
    bmag: float | None
    b_v: float | None
    sp_type: str | None
    size_major_arcmin: float | None
    size_minor_arcmin: float | None
    position_angle_deg: float | None
    surface_brightness: float | None = Field(description="mag/arcsec^2")
    constellation: str | None
    hip: int | None
    aliases: list[AliasRead]
    source: SourceRead = Field(description="Source of the position and photometry")
    alias_sources: list[SourceRead] = Field(description="Every source that supplied a name")
    position_now: EpochPosition = Field(description="Proper motion applied to the current date")


class ObjectVisibility(BaseModel):
    object_id: uuid.UUID
    primary_name: str
    night_date: date
    window_start_utc: datetime
    window_end_utc: datetime
    altitude_curve: list[AltitudePoint] = Field(description="5-min samples, noon to noon")
    sun_altitude_curve: list[AltitudePoint] = Field(description="Same instants, for shading")
    up_at_sunset: bool
    rose_utc: datetime | None
    rise_utc: datetime | None
    transit_utc: datetime | None
    set_utc: datetime | None
    transit_alt_deg: float | None
    always_up: bool
    never_up: bool
    max_alt_dark_deg: float | None = Field(description="During astronomical darkness")
    up_after_dark: bool


class ObjectVisibilityResponse(BaseModel):
    data: ObjectVisibility
    meta: Meta


__all__ = ["RefractionParam"]
