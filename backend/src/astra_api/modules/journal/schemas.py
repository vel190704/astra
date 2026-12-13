"""Request/response models for the journal. Every scientific value states its data_class."""

import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from astra_api.modules.sky.schemas import CloudHour, Interval, TwilightPair, WeatherSummary

Body = Literal["sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune"]
Seeing = Annotated[int, Field(ge=1, le=5, description="Antoniadi scale I (perfect) to V, as 1-5")]
Transparency = Annotated[int, Field(ge=1, le=5, description="1 (poor) to 5 (excellent)")]
Nelm = Annotated[float, Field(ge=0, le=8, description="Naked-eye limiting magnitude")]
Sqm = Annotated[float, Field(ge=10, le=23, description="Sky Quality Meter, mag/arcsec^2")]
SessionStatus = Literal["planned", "active", "ended"]
Method = Literal["visual_estimate", "sqm_meter", "instrument"]
ObservationStatus = Literal["planned", "logged"]
ObservationKind = Literal["visual", "imaging"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ----------------------------------------------------------------- sessions


class SessionTime(_Strict):
    """Start or end of a session; omit ``at_utc`` for now. A time must lie in the session's
    night and not in the future (a night already over can be recorded afterwards)."""

    at_utc: datetime | None = None


class SessionCreate(_Strict):
    location_id: uuid.UUID | None = Field(None, description="Default location if omitted")
    night_date: date | None = Field(
        None, description="Local date of the evening; default: tonight (rolls over at sunrise)"
    )


class SessionUpdate(_Strict):
    """Observed conditions; send null to clear one. A value without a method gets the usual
    one (visual estimate; SQM meter for SQM); a method alone changes how a value was taken."""

    seeing_antoniadi: Seeing | None = None
    seeing_antoniadi_method: Method | None = None
    transparency: Transparency | None = None
    transparency_method: Method | None = None
    nelm: Nelm | None = None
    nelm_method: Method | None = None
    sqm_mag_arcsec2: Sqm | None = None
    sqm_mag_arcsec2_method: Method | None = None
    notes: str | None = None


class Measured(BaseModel):
    """An observed value (by an instrument or by the observer) and how it was obtained."""

    data_class: Literal["measured"] = "measured"
    value: float
    method: Method


class Conditions(BaseModel):
    seeing_antoniadi: Measured | None
    transparency: Measured | None
    nelm: Measured | None
    sqm_mag_arcsec2: Measured | None


class SunSnapshot(BaseModel):
    data_class: Literal["derived"] = "derived"
    alt_deg: float


class MoonSnapshot(BaseModel):
    data_class: Literal["derived"] = "derived"
    alt_deg: float
    illumination_geocentric_pct: float
    illumination_topocentric_pct: float
    phase_name: str


class TwilightSnapshot(BaseModel):
    data_class: Literal["derived"] = "derived"
    sunset_utc: datetime | None
    sunrise_utc: datetime | None
    civil: TwilightPair
    nautical: TwilightPair
    astronomical: TwilightPair
    dark_window: list[Interval]


class ForecastSnapshot(BaseModel):
    """The forecast as it stood at session start: a model prediction, not a measurement."""

    summary: WeatherSummary
    hours: list[CloudHour]


class SessionSnapshot(BaseModel):
    """Sky and forecast when the session started, so a poor night can be explained later.

    ``taken_at_utc`` is the instant described (the session start). A session started live
    has the forecast as it stood; one recorded after the night has the Sun, Moon and twilight
    computed for its start (derived, deterministic) and no forecast, with the reason."""

    taken_at_utc: datetime
    computed_at_utc: datetime | None = None  # when ASTRA computed it (None: same as start)
    after_the_night: bool = False
    location: dict[str, float]  # lat_deg, lon_deg, elevation_m (WGS84)
    ephemeris: str
    frame: str
    software: dict[str, str]
    sun: SunSnapshot
    moon: MoonSnapshot
    twilight: TwilightSnapshot
    forecast: ForecastSnapshot | None
    forecast_absent_reason: str | None = None


class SessionRead(BaseModel):
    id: uuid.UUID
    location_id: uuid.UUID
    location_name: str
    night_date: date
    status: SessionStatus
    start_utc: datetime | None
    end_utc: datetime | None
    conditions: Conditions
    notes: str
    snapshot: SessionSnapshot | None
    planned_count: int
    logged_count: int


# ----------------------------------------------------------------- observations


class TargetRead(BaseModel):
    object_id: uuid.UUID | None
    body: Body | None
    name: str
    obj_type: str | None  # catalogue type; "planet", "moon" or "sun" for bodies


class OpticsRead(BaseModel):
    """Derived from the equipment profiles at the time they were set, with their inputs."""

    data_class: Literal["derived"] = "derived"
    label: str
    method: str
    inputs: dict[str, float]
    magnification: float | None = None
    true_fov_deg: float | None = None
    exit_pupil_mm: float | None = None
    image_scale_arcsec_per_px: float | None = None
    fov_width_deg: float | None = None
    fov_height_deg: float | None = None
    warnings: list[str] = []


class BlobRead(BaseModel):
    sha256: str
    size_bytes: int
    mime: str
    original_filename: str | None
    display_only: bool
    derived_from_sha256: str | None
    url: str


class MediaRead(BaseModel):
    id: uuid.UUID
    role: Literal["raw", "display"]
    caption: str
    blob: BlobRead


class _Equipment(_Strict):
    telescope_id: uuid.UUID | None = None
    eyepiece_id: uuid.UUID | None = None
    barlow_id: uuid.UUID | None = None
    camera_id: uuid.UUID | None = None
    filter_id: uuid.UUID | None = None


class ObservationCreate(_Equipment):
    session_id: uuid.UUID
    object_id: uuid.UUID | None = None
    body: Body | None = None
    status: ObservationStatus = "planned"
    kind: ObservationKind = "visual"
    observed_at_utc: datetime | None = Field(None, description="Default now when logged")
    description: str = Field("", description="Personal visual notes")
    conclusions: str = ""

    @model_validator(mode="after")
    def _one_target(self) -> Self:
        if (self.object_id is None) == (self.body is None):
            raise ValueError("give exactly one of object_id or body")
        return self


class ObservationUpdate(_Equipment):
    status: ObservationStatus | None = None
    kind: ObservationKind | None = None
    observed_at_utc: datetime | None = None
    description: str | None = None
    conclusions: str | None = None


class ObservationRead(BaseModel):
    id: uuid.UUID
    session_id: uuid.UUID
    night_date: date
    location_name: str
    target: TargetRead
    status: ObservationStatus
    kind: ObservationKind
    observed_at_utc: datetime | None
    telescope_id: uuid.UUID | None
    eyepiece_id: uuid.UUID | None
    barlow_id: uuid.UUID | None
    camera_id: uuid.UUID | None
    filter_id: uuid.UUID | None
    optics: OpticsRead | None
    description: str
    conclusions: str
    media: list[MediaRead]
    created_at: datetime


class HistoryFilter(BaseModel):
    """Filters shared by the history list and the exports."""

    status: Literal["planned", "logged", "all"] = "logged"
    object_type: str | None = Field(
        None, description="Catalogue type (galaxy, open_cluster, ...) or planet, moon, sun"
    )
    night_from: date | None = None
    night_to: date | None = None
    location_id: uuid.UUID | None = None
    telescope_id: uuid.UUID | None = None
    eyepiece_id: uuid.UUID | None = None
    camera_id: uuid.UUID | None = None


class SessionDetail(SessionRead):
    observations: list[ObservationRead]


class PlanRequest(_Strict):
    """Add a target to tonight's plan at a location (creating tonight's session if needed)."""

    object_id: uuid.UUID | None = None
    body: Body | None = None
    location_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _one_target(self) -> Self:
        if (self.object_id is None) == (self.body is None):
            raise ValueError("give exactly one of object_id or body")
        return self


class NelmSuggestion(BaseModel):
    """Median of the NELM recorded in a location's sessions; a suggestion, never applied."""

    data_class: Literal["derived"] = "derived"
    location_id: uuid.UUID
    current_nelm: float | None
    sessions_with_nelm: int
    median_nelm: float | None
    suggest: bool
    min_sessions: int


def dump(model: BaseModel) -> dict[str, Any]:
    return model.model_dump(mode="json")
