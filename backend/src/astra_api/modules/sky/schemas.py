"""Response schemas for /sky. Every response is ``{data, meta}`` (PLAN.md, API contracts).

Times are UTC (ISO-8601 with Z); angles in degrees; every coordinate names its frame.
"""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

Ut1Source = Literal["iers-final", "iers-predicted", "skyfield-extrapolated"]
RefractionParam = Literal["standard", "none"]


class MetaLocation(BaseModel):
    id: uuid.UUID
    name: str
    lat_deg: float
    lon_deg: float
    elevation_m: float


class Meta(BaseModel):
    """Provenance of every value in ``data`` (ADR-007, ADR-012)."""

    data_class: Literal["derived"] = "derived"
    computed_at: datetime
    location: MetaLocation
    ephemeris: str
    frame: str
    refraction: str = Field(description="none | standard(10C,1010mbar)")
    ut1_source: Ut1Source = Field(
        description="Earth-rotation data behind topocentric values (worst case in the range)"
    )
    iers_data_date: date = Field(description="Last day with a measured UT1-UTC value")
    iers_predicted_until: date = Field(description="Last day covered by IERS predictions")
    software: dict[str, str]


class Interval(BaseModel):
    start_utc: datetime
    end_utc: datetime


class TwilightPair(BaseModel):
    dusk_utc: datetime | None
    dawn_utc: datetime | None


class AltitudePoint(BaseModel):
    utc: datetime
    alt_deg: float


class SunNight(BaseModel):
    sunset_utc: datetime | None
    sunrise_utc: datetime | None
    civil: TwilightPair
    nautical: TwilightPair
    astronomical: TwilightPair
    altitude_curve: list[AltitudePoint] = Field(
        description="Sun altitude every 5 min, 1 h before sunset to 1 h after sunrise"
    )


class MoonNight(BaseModel):
    up_at_sunset: bool = Field(description="Already above the horizon at sunset")
    rose_utc: datetime | None = Field(description="When up at sunset: the rise before it")
    rise_utc: datetime | None = Field(
        description="First rise after sunset (null when up at sunset or no rise in 2 days)"
    )
    transit_utc: datetime | None = Field(description="Upper transit between rise/sunset and set")
    set_utc: datetime | None = Field(description="First set after the shown rise (or sunset)")
    phase_at_utc: datetime = Field(description="Instant of the phase values (local midnight)")
    illumination_geocentric_pct: float = Field(description="Illuminated fraction x 100, geocentre")
    illumination_topocentric_pct: float = Field(
        description="Illuminated fraction x 100 seen from the location (differs by <= ~0.9 pp)"
    )
    elongation_deg: float = Field(description="Moon-Sun ecliptic longitude, 0 new, 180 full")
    phase_name: str
    waxing: bool


class SkySummary(BaseModel):
    night_date: date
    window_start_utc: datetime = Field(description="Local mean noon on night_date")
    window_end_utc: datetime
    sun: SunNight
    moon: MoonNight
    dark_window: list[Interval] = Field(description="Sun below -18 deg")
    dark_window_moon_down: list[Interval] = Field(description="...and the Moon below horizon")


class SkySummaryResponse(BaseModel):
    data: SkySummary
    meta: Meta


class Magnitude(BaseModel):
    v_mag: float | None
    model: str
    reason: str | None = Field(description="Why v_mag is null, if it is")
    phase_angle_deg: float | None


class PlanetRow(BaseModel):
    name: str
    ephemeris_body: str = Field(description="DE440s target (barycentre for Mars-Neptune)")
    ra_deg: float = Field(description="Astrometric RA, ICRS (J2000 axes), geocentric")
    dec_deg: float = Field(description="Astrometric Dec, ICRS (J2000 axes), geocentric")
    apparent_ra_deg: float = Field(description="Apparent RA of date, topocentric")
    apparent_dec_deg: float = Field(description="Apparent Dec of date, topocentric")
    alt_deg: float = Field(description="Topocentric apparent altitude; refraction per meta")
    az_deg: float = Field(description="Azimuth from north through east")
    distance_au: float
    elongation_deg: float = Field(description="Geocentric angular distance from the Sun")
    magnitude: Magnitude
    constellation: str = Field(description="IAU abbreviation (Roman 1987 boundaries)")
    up_at_sunset: bool = Field(description="Already above the horizon at sunset")
    rose_utc: datetime | None = Field(description="When up at sunset: the rise before it")
    rise_utc: datetime | None = Field(
        description="First rise after sunset (null when up at sunset or no rise in 2 days)"
    )
    transit_utc: datetime | None = Field(description="Upper transit between rise/sunset and set")
    set_utc: datetime | None = Field(description="First set after the shown rise (or sunset)")
    transit_alt_deg: float | None
    always_up: bool
    never_up: bool
    max_alt_dark_deg: float | None = Field(
        description="Highest altitude during astronomical darkness (Sun <= -18 deg), 5-min samples"
    )
    up_after_dark: bool = Field(
        description="Geometry only: reaches 10 deg during astronomical darkness tonight"
    )


class SkyPlanets(BaseModel):
    at_utc: datetime
    night_date: date
    planets: list[PlanetRow]


class SkyPlanetsResponse(BaseModel):
    data: SkyPlanets
    meta: Meta


class SkyEvent(BaseModel):
    kind: Literal["moon_phase", "opposition", "greatest_elongation", "conjunction"]
    utc: datetime
    bodies: list[str]
    value_deg: float | None = Field(description="Elongation or separation, where meaningful")
    detail: str | None = Field(description="Phase name, or east/west for elongations")


class SkyEvents(BaseModel):
    from_utc: datetime
    to_utc: datetime
    conjunction_max_sep_deg: float
    events: list[SkyEvent]


class SkyEventsResponse(BaseModel):
    data: SkyEvents
    meta: Meta


# ----------------------------------------------------------------- sky map (M3b)
# Compact parallel arrays: the map draws ~9k stars and ~1k polylines per time step.
# Alt/az are topocentric apparent degrees; polylines are flat [az0, alt0, az1, alt1, ...].


class MapStars(BaseModel):
    hip: list[int]
    alt_deg: list[float]
    az_deg: list[float]
    mag: list[float]
    bv: list[float | None]
    names: dict[str, str] = Field(
        description="HIP -> proper name, for stars bright enough to label"
    )


class MapBody(BaseModel):
    name: str
    alt_deg: float
    az_deg: float
    mag: float | None


class MapMoon(BaseModel):
    alt_deg: float
    az_deg: float
    illumination_pct: float = Field(description="Topocentric illuminated fraction x 100")
    angular_diameter_deg: float
    limb_alt_deg: float = Field(description="Point 1 deg from the Moon toward the Sun")
    limb_az_deg: float


class MapDsos(BaseModel):
    id: list[str]
    name: list[str]
    type: list[str]
    mag: list[float | None]
    size_arcmin: list[float | None]
    alt_deg: list[float]
    az_deg: list[float]


class MapLine(BaseModel):
    id: str
    polylines: list[list[float]]


class MapLabel(BaseModel):
    id: str
    name: str
    alt_deg: float
    az_deg: float


class MapMilkyWay(BaseModel):
    level: int = Field(description="1 faintest outline .. 5 brightest")
    rings: list[list[float]]


class SkyMap(BaseModel):
    at_utc: datetime
    mag_limit: float
    stars: MapStars
    planets: list[MapBody]
    sun: MapBody
    moon: MapMoon
    dsos: MapDsos
    constellation_lines: list[MapLine]
    constellation_borders: list[list[float]]
    constellation_labels: list[MapLabel]
    milky_way: list[MapMilkyWay]


class SkyMapResponse(BaseModel):
    data: SkyMap
    meta: Meta
