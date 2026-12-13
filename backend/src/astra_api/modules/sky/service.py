"""Sky computations for the dashboard: astra_science calls plus caching and envelopes.

Nightly results are memoised with ``functools.lru_cache`` keyed on (site, night date,
refraction model), as PLAN.md describes; nothing is persisted. Instant-dependent values
(alt/az "now") are computed per request; they are cheap.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from importlib.metadata import version
from typing import TYPE_CHECKING, Any

from sqlalchemy.orm import Session

from astra_api.core.errors import DomainError, ServiceUnavailableError
from astra_api.modules.locations import service as locations
from astra_api.modules.sky import schemas as s
from astra_science import events as ev
from astra_science.bodies import PLANETS
from astra_science.coordinates import (
    STANDARD_REFRACTION,
    Observer,
    Refraction,
    altaz,
    angular_separation_deg,
    apparent_radec,
    astrometric_radec,
    constellation_of,
)
from astra_science.ephemeris import Ephemeris
from astra_science.magnitudes import planet_magnitude
from astra_science.timescales import night_window
from astra_science.visibility import (
    altitude_curve,
    current_night,
    dark_window,
    max_alt_while_dark,
    moon_illumination_pct,
    moon_phase,
    night_rise_set,
    twilight,
)

if TYPE_CHECKING:
    from astra_api.modules.sky.catalogue_cache import SkyCatalogue

MAX_EVENT_RANGE = timedelta(days=400)
DEFAULT_EVENT_RANGE = timedelta(days=30)
CONJUNCTION_MAX_SEP_DEG = 2.0
UP_AFTER_DARK_MIN_ALT_DEG = 10.0


class BadRangeError(DomainError):
    status = 422
    type_slug = "validation-error"


@dataclass(frozen=True)
class Site:
    """Hashable site for cache keys, with its location row's identity."""

    id: Any
    name: str
    observer: Observer
    nelm: float | None = None  # naked-eye limiting magnitude recorded for the location


def refraction_model(param: s.RefractionParam) -> Refraction | None:
    return STANDARD_REFRACTION if param == "standard" else None


def describe_refraction(refraction: Refraction | None) -> str:
    return "none" if refraction is None else refraction.describe()


def require_ephemeris(eph: Ephemeris | None) -> Ephemeris:
    if eph is None:
        raise ServiceUnavailableError(
            "Ephemeris not loaded; run `make fetch-data` and restart the API."
        )
    return eph


def resolve_site(session: Session, location_id: Any | None) -> Site:
    loc = (
        locations.get_location(session, location_id)
        if location_id is not None
        else locations.get_default_location(session)
    )
    return Site(
        id=loc.id,
        name=loc.name,
        observer=Observer(lat_deg=loc.lat_deg, lon_deg=loc.lon_deg, elevation_m=loc.elevation_m),
        nelm=loc.nelm,
    )


def _software() -> dict[str, str]:
    return {p: version(p) for p in ("astra", "skyfield", "astropy", "astropy-iers-data", "numpy")}


def build_meta(
    eph: Ephemeris, site: Site, frame: str, refraction: Refraction | None, latest: datetime
) -> s.Meta:
    eo = eph.earth_orientation
    o = site.observer
    return s.Meta(
        computed_at=datetime.now(UTC),
        location=s.MetaLocation(
            id=site.id,
            name=site.name,
            lat_deg=o.lat_deg,
            lon_deg=o.lon_deg,
            elevation_m=o.elevation_m,
        ),
        ephemeris=eph.name,
        frame=frame,
        refraction=describe_refraction(refraction),
        ut1_source=eo.ut1_source(latest),
        iers_data_date=eo.iers_data_date,
        iers_predicted_until=eo.predicted_until,
        software=_software(),
    )


# ----------------------------------------------------------------- summary


@lru_cache(maxsize=64)
def _summary(eph: Ephemeris, obs: Observer, night: date, refr: Refraction | None) -> s.SkySummary:
    window = night_window(obs.lon_deg, night)
    tw = twilight(eph, obs, window)
    moon = night_rise_set(eph, obs, "moon", night)
    midnight = window[0] + timedelta(hours=12)
    phase = moon_phase(eph, midnight)
    curve_start = (tw.sunset_utc or window[0]) - timedelta(hours=1)
    curve_end = (tw.sunrise_utc or window[1]) + timedelta(hours=1)
    sun_curve = altitude_curve(eph, obs, "sun", curve_start, curve_end, 5, refr)

    def pair(name: str) -> s.TwilightPair:
        return s.TwilightPair(dusk_utc=tw.dusk_utc[name], dawn_utc=tw.dawn_utc[name])

    def intervals(xs: list[tuple[datetime, datetime]]) -> list[s.Interval]:
        return [s.Interval(start_utc=a, end_utc=b) for a, b in xs]

    return s.SkySummary(
        night_date=night,
        window_start_utc=window[0],
        window_end_utc=window[1],
        sun=s.SunNight(
            sunset_utc=tw.sunset_utc,
            sunrise_utc=tw.sunrise_utc,
            civil=pair("civil"),
            nautical=pair("nautical"),
            astronomical=pair("astronomical"),
            altitude_curve=[s.AltitudePoint(utc=p.utc, alt_deg=p.alt_deg) for p in sun_curve],
        ),
        moon=s.MoonNight(
            up_at_sunset=moon.up_at_sunset,
            rose_utc=moon.rose_utc,
            rise_utc=moon.rise_utc,
            transit_utc=moon.transit_utc,
            set_utc=moon.set_utc,
            phase_at_utc=midnight,
            illumination_geocentric_pct=phase.illumination_pct,
            illumination_topocentric_pct=moon_illumination_pct(eph, midnight, obs),
            elongation_deg=phase.elongation_deg,
            phase_name=phase.phase_name,
            waxing=phase.waxing,
        ),
        dark_window=intervals(dark_window(eph, obs, window)),
        dark_window_moon_down=intervals(dark_window(eph, obs, window, require_moon_down=True)),
    )


def summary(
    eph: Ephemeris,
    site: Site,
    night: date | None,
    refraction: s.RefractionParam,
    now: datetime | None = None,
) -> s.SkySummaryResponse:
    refr = refraction_model(refraction)
    if night is None:
        night = current_night(eph, site.observer, now or datetime.now(UTC))
    data = _summary(eph, site.observer, night, refr)
    frame = (
        "rise/set/twilight: topocentric, USNO horizons (Sun -0.8333, Moon upper limb -34', "
        "twilight -6/-12/-18 deg); Moon rise/transit/set anchored at the night's sunset; "
        f"altitude curve: topocentric apparent, refraction={describe_refraction(refr)}; "
        "Moon phase geocentric; illumination geocentric and topocentric"
    )
    return s.SkySummaryResponse(
        data=data, meta=build_meta(eph, site, frame, refr, data.window_end_utc)
    )


# ----------------------------------------------------------------- planets


@dataclass(frozen=True)
class _PlanetNight:
    up_at_sunset: bool
    rose_utc: datetime | None
    rise_utc: datetime | None
    transit_utc: datetime | None
    set_utc: datetime | None
    transit_alt_deg: float | None
    always_up: bool
    never_up: bool
    max_alt_dark_deg: float | None
    up_after_dark: bool


@lru_cache(maxsize=64)
def _planets_night(
    eph: Ephemeris, obs: Observer, night: date, refr: Refraction | None
) -> dict[str, _PlanetNight]:
    window = night_window(obs.lon_deg, night)
    sun = altitude_curve(eph, obs, "sun", *window, 5, refr)
    out = {}
    for name, key in PLANETS.items():
        rts = night_rise_set(eph, obs, key, night)
        curve = altitude_curve(eph, obs, key, *window, 5, refr)
        best = max_alt_while_dark(curve, sun)
        out[name] = _PlanetNight(
            up_at_sunset=rts.up_at_sunset,
            rose_utc=rts.rose_utc,
            rise_utc=rts.rise_utc,
            transit_utc=rts.transit_utc,
            set_utc=rts.set_utc,
            transit_alt_deg=rts.transit_alt_deg,
            always_up=rts.always_up,
            never_up=rts.never_up,
            max_alt_dark_deg=best,
            up_after_dark=best is not None and best >= UP_AFTER_DARK_MIN_ALT_DEG,
        )
    return out


def planets(
    eph: Ephemeris,
    cmap: Any,
    site: Site,
    at: datetime | None,
    refraction: s.RefractionParam,
) -> s.SkyPlanetsResponse:
    refr = refraction_model(refraction)
    at = (at or datetime.now(UTC)).astimezone(UTC)
    obs = site.observer
    night = current_night(eph, obs, at)
    nightly = _planets_night(eph, obs, night, refr)
    sun = astrometric_radec(eph, "sun", at)
    rows = []
    for name, key in PLANETS.items():
        astro = astrometric_radec(eph, key, at)
        app = apparent_radec(eph, key, at, obs)
        hor = altaz(eph, key, at, obs, refr)
        m = planet_magnitude(eph, name, at)
        n = nightly[name]
        rows.append(
            s.PlanetRow(
                name=name,
                ephemeris_body=key,
                ra_deg=astro.ra_deg,
                dec_deg=astro.dec_deg,
                apparent_ra_deg=app.ra_deg,
                apparent_dec_deg=app.dec_deg,
                alt_deg=hor.alt_deg,
                az_deg=hor.az_deg,
                distance_au=float(astro.distance_au or 0.0),
                elongation_deg=angular_separation_deg(
                    astro.ra_deg, astro.dec_deg, sun.ra_deg, sun.dec_deg
                ),
                magnitude=s.Magnitude(
                    v_mag=m.v_mag, model=m.model, reason=m.reason, phase_angle_deg=m.phase_angle_deg
                ),
                constellation=constellation_of(cmap, astro.ra_deg, astro.dec_deg),
                **n.__dict__,
            )
        )
    frame = (
        "ra/dec: astrometric ICRS (J2000 axes), geocentric; apparent_ra/dec: of date, "
        f"topocentric; alt/az: topocentric apparent, refraction={describe_refraction(refr)}; "
        "magnitude and elongation: geocentric"
    )
    return s.SkyPlanetsResponse(
        data=s.SkyPlanets(at_utc=at, night_date=night, planets=rows),
        meta=build_meta(eph, site, frame, refr, max(at, night_window(obs.lon_deg, night)[1])),
    )


# ----------------------------------------------------------------- events


@lru_cache(maxsize=16)
def _events_days(eph: Ephemeris, first: date, last: date) -> tuple[ev.Event, ...]:
    start = datetime(first.year, first.month, first.day, tzinfo=UTC)
    end = datetime(last.year, last.month, last.day, tzinfo=UTC) + timedelta(days=1)
    return tuple(ev.all_events(eph, start, end, CONJUNCTION_MAX_SEP_DEG))


def events(
    eph: Ephemeris, site: Site, start: datetime | None, end: datetime | None
) -> s.SkyEventsResponse:
    start = (start or datetime.now(UTC)).astimezone(UTC)
    end = (end or start + DEFAULT_EVENT_RANGE).astimezone(UTC)
    if end <= start:
        raise BadRangeError("'to' must be after 'from'.")
    if end - start > MAX_EVENT_RANGE:
        raise BadRangeError(f"Range is limited to {MAX_EVENT_RANGE.days} days.")
    found = _events_days(eph, start.date(), end.date())
    items = [
        s.SkyEvent(
            kind=e.kind,
            utc=e.utc,
            bodies=list(e.bodies),
            value_deg=e.value_deg,
            detail=e.detail,
        )
        for e in found
        if start <= e.utc < end
    ]
    frame = "geocentric apparent of date (ecliptic of date for phases and oppositions)"
    return s.SkyEventsResponse(
        data=s.SkyEvents(
            from_utc=start,
            to_utc=end,
            conjunction_max_sep_deg=CONJUNCTION_MAX_SEP_DEG,
            events=items,
        ),
        meta=build_meta(eph, site, frame, None, end),
    )


def load_map_catalogue(session: Session, settings: Any) -> "SkyCatalogue":
    """Load the sky-map catalogue, or 503 if ``make catalogue`` has not been run."""
    from astra_api.modules.sky.catalogue_cache import GeometryPaths, load_sky_catalogue

    paths = GeometryPaths.in_dir(settings.resolved_data_dir / "catalogue")
    missing = [p.name for p in vars(paths).values() if not p.is_file()]
    if missing:
        raise ServiceUnavailableError(
            f"Sky catalogue files missing ({', '.join(missing)}); run `make catalogue`."
        )
    cat = load_sky_catalogue(session, paths)
    if cat.counts.get("stars", 0) == 0:
        raise ServiceUnavailableError("The star catalogue is empty; run `make catalogue`.")
    return cat
