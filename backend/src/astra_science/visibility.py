"""Visibility: rise/transit/set, twilight, altitude curves, dark window, Moon illumination.

Conventions (USNO, https://aa.usno.navy.mil/faq/RST_defs), all as Skyfield's defaults in
``almanac.find_risings`` / ``find_settings`` (verified in Skyfield 1.55 source):
- Sun: centre at -50' (16' semi-diameter + 34' refraction) = -0.8333 deg.
- Moon: centre at -34' minus its topocentric semi-diameter (1737.4 km / distance), so the
  upper limb touches a horizon lowered 34' by refraction; parallax is included because
  the observer is topocentric.
- Other bodies and stars: centre at -34' = -0.5667 deg.
- Twilight: Sun's centre at -6 / -12 / -18 deg, no refraction.
Times are found by Skyfield's hour-angle prediction and refinement (Rhodes, Skyfield docs,
"Almanac computation"). Validated against JPL Horizons crossings to <= 5 s (observed
<= 0.05 s) and transits against Astropy's hour angle (tests/science/test_visibility*.py).

References:
    Urban & Seidelmann (2013), Explanatory Supplement, 3rd ed., ch. 9 (rise/set, twilight).
    Meeus, J. (1998), Astronomical Algorithms, 2nd ed., ch. 15 (rising, transit, setting)
    and ch. 48 (illuminated fraction of the Moon's disk).
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

import numpy as np
from skyfield import almanac

from astra_science.coordinates import (
    Observer,
    Refraction,
    Target,
    observer_at,
    resolve,
)
from astra_science.ephemeris import Ephemeris
from astra_science.timescales import (
    TWILIGHT_DEG,
    night_window,
    night_window_containing,
    to_skyfield_time,
)

SUN_HORIZON_DEG = -50.0 / 60.0
POINT_HORIZON_DEG = -34.0 / 60.0
Window = tuple[datetime, datetime]


@dataclass(frozen=True)
class RiseTransitSet:
    """First rise, upper transit and set inside a window (``None`` if none occurs).

    ``always_up``/``never_up`` describe a window with no rise or set at all.
    """

    rise_utc: datetime | None
    transit_utc: datetime | None
    set_utc: datetime | None
    transit_alt_deg: float | None
    always_up: bool
    never_up: bool


@dataclass(frozen=True)
class AltitudeSample:
    utc: datetime
    alt_deg: float
    az_deg: float


@dataclass(frozen=True)
class Twilight:
    """Sun events within one night window; each ``None`` when it does not occur."""

    sunset_utc: datetime | None
    sunrise_utc: datetime | None
    dusk_utc: dict[str, datetime | None]  # keys: civil, nautical, astronomical
    dawn_utc: dict[str, datetime | None]


def _first(times: Any, flags: Any) -> datetime | None:
    for t, ok in zip(times, flags, strict=True):
        if bool(ok):
            dt: datetime = t.utc_datetime()
            return dt
    return None


def rise_transit_set(
    eph: Ephemeris, observer: Observer, target: Target, window: Window
) -> RiseTransitSet:
    """First rising, upper transit and setting of ``target`` within ``window``.

    Horizons are Skyfield's defaults (see module docstring): Sun -0.8333 deg, Moon upper
    limb at -34' with parallax, others -0.5667 deg. Transit = upper meridian passage.
    """
    ts = eph.timescale
    t0, t1 = to_skyfield_time(ts, window[0]), to_skyfield_time(ts, window[1])
    site = observer_at(eph, observer)
    body = resolve(eph, target)
    rise = _first(*almanac.find_risings(site, body, t0, t1))
    sett = _first(*almanac.find_settings(site, body, t0, t1))
    transits = almanac.find_transits(site, body, t0, t1)
    transit = transits[0].utc_datetime() if len(transits) else None
    transit_alt = None
    if transit is not None:
        alt, _, _ = site.at(transits[0]).observe(body).apparent().altaz()
        transit_alt = float(alt.degrees)
    up = None
    if rise is None and sett is None:
        alt, _, _ = site.at(t0).observe(body).apparent().altaz()
        up = float(alt.degrees) > POINT_HORIZON_DEG
    return RiseTransitSet(
        rise_utc=rise,
        transit_utc=transit,
        set_utc=sett,
        transit_alt_deg=transit_alt,
        always_up=up is True,
        never_up=up is False,
    )


def twilight(eph: Ephemeris, observer: Observer, window: Window) -> Twilight:
    """Sunset, sunrise and civil/nautical/astronomical dusk and dawn within a night window.

    Dusk = the Sun's centre sinking through -6/-12/-18 deg; dawn = rising through it
    (Explanatory Supplement 3rd ed., 9.4). Sunrise/sunset use -0.8333 deg.
    """
    ts = eph.timescale
    t0, t1 = to_skyfield_time(ts, window[0]), to_skyfield_time(ts, window[1])
    site = observer_at(eph, observer)
    sun = eph.kernel["sun"]
    dusk: dict[str, datetime | None] = {}
    dawn: dict[str, datetime | None] = {}
    for name, deg in TWILIGHT_DEG.items():
        dusk[name] = _first(*almanac.find_settings(site, sun, t0, t1, horizon_degrees=deg))
        dawn[name] = _first(*almanac.find_risings(site, sun, t0, t1, horizon_degrees=deg))
    return Twilight(
        sunset_utc=_first(*almanac.find_settings(site, sun, t0, t1)),
        sunrise_utc=_first(*almanac.find_risings(site, sun, t0, t1)),
        dusk_utc=dusk,
        dawn_utc=dawn,
    )


def altitude_curve(
    eph: Ephemeris,
    observer: Observer,
    target: Target,
    start_utc: datetime,
    end_utc: datetime,
    step_min: int = 5,
    refraction: Refraction | None = None,
) -> list[AltitudeSample]:
    """Alt/az sampled every ``step_min`` minutes from ``start`` to ``end`` (inclusive if
    it falls on a step). Same reduction as :func:`astra_science.coordinates.altaz`,
    vectorised over a Skyfield time array.
    """
    if step_min <= 0:
        raise ValueError("step_min must be positive")
    n = int((end_utc - start_utc) / timedelta(minutes=step_min)) + 1
    instants = [start_utc + timedelta(minutes=step_min * i) for i in range(n)]
    t = eph.timescale.from_datetimes(instants)
    app = observer_at(eph, observer).at(t).observe(resolve(eph, target)).apparent()
    if refraction is None:
        alt, az, _ = app.altaz()
    else:
        alt, az, _ = app.altaz(
            temperature_C=refraction.temperature_c, pressure_mbar=refraction.pressure_mbar
        )
    alts = np.atleast_1d(alt.degrees)
    azs = np.atleast_1d(az.degrees) % 360.0
    return [
        AltitudeSample(utc=w, alt_deg=float(a), az_deg=float(z))
        for w, a, z in zip(instants, alts, azs, strict=True)
    ]


def dark_window(
    eph: Ephemeris, observer: Observer, window: Window, require_moon_down: bool = False
) -> list[Window]:
    """Intervals of astronomical darkness (Sun below -18 deg) in a night window.

    With ``require_moon_down``, darkness is further cut to when the Moon's upper limb is
    below the refracted horizon (same convention as moonrise/moonset). Returns zero, one or
    more (start, end) intervals.
    """
    tw = twilight(eph, observer, window)
    start = tw.dusk_utc["astronomical"]
    end = tw.dawn_utc["astronomical"]
    if start is None or end is None or end <= start:
        return []
    if not require_moon_down:
        return [(start, end)]
    ts = eph.timescale
    site = observer_at(eph, observer)
    moon = eph.kernel["moon"]
    t0, t1 = to_skyfield_time(ts, start), to_skyfield_time(ts, end)
    edges = [
        (t.utc_datetime(), "rise")
        for t, ok in zip(*almanac.find_risings(site, moon, t0, t1), strict=True)
        if ok
    ]
    edges += [
        (t.utc_datetime(), "set")
        for t, ok in zip(*almanac.find_settings(site, moon, t0, t1), strict=True)
        if ok
    ]
    edges.sort()
    up = moon_upper_limb_up(eph, observer, start)
    out: list[Window] = []
    cursor = start
    for when, kind in edges:
        if kind == "rise" and not up:
            if when > cursor:
                out.append((cursor, when))
            up = True
        elif kind == "set" and up:
            cursor, up = when, False
    if not up and end > cursor:
        out.append((cursor, end))
    return out


def moon_upper_limb_up(eph: Ephemeris, observer: Observer, when_utc: datetime) -> bool:
    """Whether the Moon's upper limb is above the refracted horizon (rise/set convention)."""
    t = to_skyfield_time(eph.timescale, when_utc)
    site = observer_at(eph, observer)
    alt, _, dist = site.at(t).observe(eph.kernel["moon"]).apparent().altaz()
    semi_diameter_deg = np.degrees(1.7374e6 / dist.m)
    return bool(float(alt.degrees) + semi_diameter_deg > POINT_HORIZON_DEG)


@dataclass(frozen=True)
class MoonPhase:
    illumination_pct: float  # geocentric illuminated fraction x 100
    elongation_deg: float  # Moon minus Sun apparent ecliptic longitude, 0 = new, 180 = full
    phase_name: str
    waxing: bool


PHASE_NAMES = [
    "new moon",
    "waxing crescent",
    "first quarter",
    "waxing gibbous",
    "full moon",
    "waning gibbous",
    "last quarter",
    "waning crescent",
]


def phase_name(elongation_deg: float) -> str:
    """Name of the phase: 8 bins of 45 deg centred on new (0), first quarter (90), full
    (180) and last quarter (270) ecliptic elongation."""
    return PHASE_NAMES[int(((elongation_deg % 360.0) + 22.5) // 45.0) % 8]


def moon_phase(eph: Ephemeris, when_utc: datetime) -> MoonPhase:
    """Geocentric Moon illumination and phase.

    Illuminated fraction: Skyfield ``almanac.fraction_illuminated`` = (1 + cos i) / 2 with
    i the Sun-Moon-Earth phase angle (Meeus ch. 48). Elongation: ``almanac.moon_phase``,
    the difference of apparent ecliptic longitudes of date. Validated against Horizons
    quantity 10 to <= 0.5 percentage points (test_visibility_golden.py).
    """
    t = to_skyfield_time(eph.timescale, when_utc)
    frac = float(almanac.fraction_illuminated(eph.kernel, "moon", t))
    elong = float(almanac.moon_phase(eph.kernel, t).degrees) % 360.0
    return MoonPhase(
        illumination_pct=frac * 100.0,
        elongation_deg=elong,
        phase_name=phase_name(elong),
        waxing=elong < 180.0,
    )


def max_alt_while_dark(
    target_curve: list[AltitudeSample],
    sun_curve: list[AltitudeSample],
    sun_max_alt_deg: float = TWILIGHT_DEG["astronomical"],
) -> float | None:
    """Highest sampled altitude of the target while the Sun is at or below
    ``sun_max_alt_deg`` (default -18 deg: astronomical darkness); ``None`` if never dark."""
    dark = [
        t.alt_deg
        for t, s in zip(target_curve, sun_curve, strict=True)
        if s.alt_deg <= sun_max_alt_deg
    ]
    return max(dark) if dark else None


def up_after_dark(
    target_curve: list[AltitudeSample],
    sun_curve: list[AltitudeSample],
    min_alt_deg: float = 10.0,
    sun_max_alt_deg: float = TWILIGHT_DEG["astronomical"],
) -> bool:
    """Geometric "up after dark": the target reaches ``min_alt_deg`` while the Sun is at or
    below -18 deg (astronomical darkness). Brightness, clouds and light pollution are
    observing conditions, judged separately (PLAN.md)."""
    best = max_alt_while_dark(target_curve, sun_curve, sun_max_alt_deg)
    return best is not None and best >= min_alt_deg


def current_night(eph: Ephemeris, observer: Observer, now_utc: datetime) -> date:
    """The observing night to show at ``now``: it rolls over at the local sunrise.

    Start from the mean-noon rule (``timescales.night_window_containing``), which gives the
    previous evening for any morning instant; if that night's sunrise (Sun -0.8333 deg)
    has already happened, the coming night is the current one. Without a sunrise in the
    window (polar day or night) the mean-noon rule stands.
    """
    night, window = night_window_containing(observer.lon_deg, now_utc)
    ts = eph.timescale
    sunrise = _first(
        *almanac.find_risings(
            observer_at(eph, observer),
            eph.kernel["sun"],
            to_skyfield_time(ts, window[0]),
            to_skyfield_time(ts, window[1]),
        )
    )
    if sunrise is not None and now_utc >= sunrise:
        return night + timedelta(days=1)
    return night


@dataclass(frozen=True)
class NightRiseSet:
    """Rise/transit/set for one observing night, anchored at that night's sunset.

    - Up at sunset: ``up_at_sunset`` is True, ``rise_utc`` is None, ``rose_utc`` is the
      rise before sunset, ``set_utc`` the first set after sunset.
    - Otherwise: ``rise_utc`` is the first rise after sunset (possibly the next morning)
      and ``set_utc`` the set that follows it, even beyond the 24 h window.
    ``transit_utc`` is the upper transit between the shown rise (or sunset) and the set.
    No rise or set within 2 days: ``always_up`` / ``never_up``.
    """

    sunset_utc: datetime | None
    up_at_sunset: bool
    rose_utc: datetime | None
    rise_utc: datetime | None
    transit_utc: datetime | None
    set_utc: datetime | None
    transit_alt_deg: float | None
    always_up: bool
    never_up: bool


def _events(finder: Any, site: Any, body: Any, t0: Any, t1: Any) -> list[datetime]:
    times, ok = finder(site, body, t0, t1)
    return [t.utc_datetime() for t, flag in zip(times, ok, strict=True) if bool(flag)]


def _is_up(eph: Ephemeris, observer: Observer, target: Target, when: datetime) -> bool:
    """Above the body's rise/set horizon (Skyfield's conventions; see module docstring)."""
    if target == "moon":
        return moon_upper_limb_up(eph, observer, when)
    t = to_skyfield_time(eph.timescale, when)
    alt, _, _ = observer_at(eph, observer).at(t).observe(resolve(eph, target)).apparent().altaz()
    horizon = SUN_HORIZON_DEG if target == "sun" else POINT_HORIZON_DEG
    return bool(float(alt.degrees) > horizon)


def night_rise_set(
    eph: Ephemeris, observer: Observer, target: Target, night_date: date
) -> NightRiseSet:
    """Rise, transit and set to show for the night of ``night_date`` (see NightRiseSet).

    Anchor: the night's sunset (Sun -0.8333 deg) inside the mean-noon window, or the
    window start when the Sun does not set (polar). Events come from Skyfield's
    ``find_risings``/``find_settings``/``find_transits`` with the same horizons as
    :func:`rise_transit_set`, searched from 1.5 days before to 2 days after the anchor.
    """
    window = night_window(observer.lon_deg, night_date)
    ts = eph.timescale
    site = observer_at(eph, observer)
    tw0, tw1 = to_skyfield_time(ts, window[0]), to_skyfield_time(ts, window[1])
    sunset = _first(*almanac.find_settings(site, eph.kernel["sun"], tw0, tw1))
    anchor = sunset or window[0]
    body = resolve(eph, target)
    t0 = to_skyfield_time(ts, anchor - timedelta(days=1.5))
    t1 = to_skyfield_time(ts, anchor + timedelta(days=2))
    rises = _events(almanac.find_risings, site, body, t0, t1)
    sets = _events(almanac.find_settings, site, body, t0, t1)
    up = _is_up(eph, observer, target, anchor)
    if not rises and not sets:
        return NightRiseSet(sunset, up, None, None, None, None, None, up, not up)
    if up:
        rose = max((r for r in rises if r <= anchor), default=None)
        rise = None
        start = anchor
    else:
        rose = None
        rise = min((r for r in rises if r > anchor), default=None)
        start = rise or anchor
    sett = min((x for x in sets if x > start), default=None)
    transit = transit_alt = None
    end = sett or anchor + timedelta(days=2)
    transits = almanac.find_transits(
        site, body, to_skyfield_time(ts, start), to_skyfield_time(ts, end)
    )
    if len(transits):
        transit = transits[0].utc_datetime()
        alt, _, _ = site.at(transits[0]).observe(body).apparent().altaz()
        transit_alt = float(alt.degrees)
    return NightRiseSet(
        sunset_utc=sunset,
        up_at_sunset=up,
        rose_utc=rose,
        rise_utc=rise,
        transit_utc=transit,
        set_utc=sett,
        transit_alt_deg=transit_alt,
        always_up=False,
        never_up=False,
    )


def moon_illumination_pct(
    eph: Ephemeris, when_utc: datetime, observer: Observer | None = None
) -> float:
    """Illuminated fraction of the Moon's disc x 100, geocentric or seen from ``observer``.

    Method: k = (1 + cos i) / 2 (Meeus ch. 48) with i the Sun-Moon-observer angle, the Moon
    at t - tau (light-time) and the Sun at that same instant. Geocentric results equal
    Skyfield's ``almanac.fraction_illuminated`` (to < 1e-4 pp over 2026-2027).

    Topocentric vs geocentric: the observer's offset turns the Moon-observer direction by
    up to the horizontal parallax HP (0.899-1.025 deg), so |Delta k| <= 0.5 sin(i) HP,
    largest at a quarter Moon on the horizon. A 10-min scan of 2026-2027 from Chennai gave
    a maximum of 0.860 pp (2027-10-22 18:30 UTC, 49.65 % lit, Moon at 0.7 deg altitude),
    against a bound of 0.862 pp. Validated against JPL Horizons quantity 10 from the
    Chennai site to <= 0.1 pp (test_moon_night.py).
    """
    t = to_skyfield_time(eph.timescale, when_utc)
    origin = observer_at(eph, observer).at(t)
    moon = origin.observe(eph.kernel["moon"])
    moon_bcrs = origin.position.au + moon.position.au
    sun = eph.kernel["sun"].at(eph.timescale.tt_jd(t.tt - moon.light_time)).position.au
    to_sun = sun - moon_bcrs
    to_observer = -moon.position.au
    cos_i = float(
        np.dot(to_sun, to_observer) / (np.linalg.norm(to_sun) * np.linalg.norm(to_observer))
    )
    return (1.0 + cos_i) / 2.0 * 100.0
