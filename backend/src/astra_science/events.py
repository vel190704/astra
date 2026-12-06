"""Sky events in a date range: Moon phases, oppositions, greatest elongations, conjunctions.

All geocentric, from apparent positions of date. Each search is a Skyfield search
(``find_discrete`` for sign changes, ``find_maxima``/``find_minima`` for extrema, refined
to 1 s):
- Moon phases: the Moon-Sun difference of apparent ecliptic longitude of date reaches
  0/90/180/270 deg (``almanac.moon_phases``).
- Opposition: planet-Sun ecliptic longitude difference reaches 180 deg
  (``almanac.oppositions_conjunctions``), Mars to Neptune.
- Greatest elongation: local maximum of the Sun-planet angular separation, Mercury and
  Venus; "east" (evening sky) when the planet's ecliptic longitude exceeds the Sun's.
- Conjunction: here, a local minimum (appulse) of the angular separation between two
  bodies below ``max_sep_deg`` (default 2 deg), among the planets and the Moon. This is
  the closest approach, not the instant of equal right ascension or longitude.

Validated against JPL Horizons series (scripts/golden/events.py; test_events_golden.py).

References:
    Meeus, J. (1998), Astronomical Algorithms, 2nd ed., ch. 36 (planetary phenomena),
    ch. 49 (Moon phases), ch. 17-18 (angular separation, planetary conjunctions).
    Rhodes, B., Skyfield documentation, "Almanac computation" and "Searching".
"""

from dataclasses import dataclass, field
from datetime import datetime
from itertools import combinations
from typing import Any

from skyfield import almanac
from skyfield.framelib import ecliptic_frame
from skyfield.searchlib import find_maxima, find_minima

from astra_science.bodies import INNER_PLANETS, MOON, OUTER_PLANETS, PLANETS, kernel_key
from astra_science.ephemeris import Ephemeris
from astra_science.timescales import to_skyfield_time

PHASES = ("new_moon", "first_quarter", "full_moon", "last_quarter")


@dataclass(frozen=True)
class Event:
    kind: str  # moon_phase | opposition | greatest_elongation | conjunction
    utc: datetime
    bodies: tuple[str, ...] = ()
    value_deg: float | None = None  # elongation or separation, where meaningful
    detail: str | None = None  # phase name, or "east"/"west" for elongations
    extra: dict[str, Any] = field(default_factory=dict)


def _times(eph: Ephemeris, start: datetime, end: datetime) -> tuple[Any, Any]:
    if end <= start:
        raise ValueError("end must be after start")
    return to_skyfield_time(eph.timescale, start), to_skyfield_time(eph.timescale, end)


def moon_phases(eph: Ephemeris, start: datetime, end: datetime) -> list[Event]:
    """New, first-quarter, full and last-quarter Moon instants (Meeus ch. 49 definition)."""
    t0, t1 = _times(eph, start, end)
    times, phases = almanac.find_discrete(t0, t1, almanac.moon_phases(eph.kernel))
    return [
        Event(kind="moon_phase", utc=t.utc_datetime(), bodies=(MOON,), detail=PHASES[int(p)])
        for t, p in zip(times, phases, strict=True)
    ]


def oppositions(eph: Ephemeris, start: datetime, end: datetime) -> list[Event]:
    """Oppositions of Mars to Neptune (planet-Sun apparent ecliptic longitude = 180 deg)."""
    t0, t1 = _times(eph, start, end)
    out = []
    for name in OUTER_PLANETS:
        f = almanac.oppositions_conjunctions(eph.kernel, eph.kernel[PLANETS[name]])
        times, values = almanac.find_discrete(t0, t1, f)
        out += [
            Event(kind="opposition", utc=t.utc_datetime(), bodies=(name,))
            for t, v in zip(times, values, strict=True)
            if int(v) == 1
        ]
    return out


def _elongation_fn(eph: Ephemeris, name: str) -> Any:
    earth, sun, planet = eph.kernel["earth"], eph.kernel["sun"], eph.kernel[PLANETS[name]]

    def elongation_deg(t: Any) -> Any:
        e = earth.at(t)
        return e.observe(sun).apparent().separation_from(e.observe(planet).apparent()).degrees

    elongation_deg.step_days = 5.0  # type: ignore[attr-defined]  # extrema >= ~3 weeks apart
    return elongation_deg


def greatest_elongations(eph: Ephemeris, start: datetime, end: datetime) -> list[Event]:
    """Greatest elongations of Mercury and Venus, with the side of the Sun (east = evening)."""
    t0, t1 = _times(eph, start, end)
    earth, sun = eph.kernel["earth"], eph.kernel["sun"]
    out = []
    for name in INNER_PLANETS:
        times, values = find_maxima(t0, t1, _elongation_fn(eph, name))
        for t, v in zip(times, values, strict=True):
            e = earth.at(t)
            _, slon, _ = e.observe(sun).apparent().frame_latlon(ecliptic_frame)
            _, plon, _ = (
                e.observe(eph.kernel[PLANETS[name]]).apparent().frame_latlon(ecliptic_frame)
            )
            east = (plon.degrees - slon.degrees) % 360.0 < 180.0
            out.append(
                Event(
                    kind="greatest_elongation",
                    utc=t.utc_datetime(),
                    bodies=(name,),
                    value_deg=float(v),
                    detail="east" if east else "west",
                )
            )
    return out


def _separation_fn(eph: Ephemeris, a: str, b: str) -> Any:
    earth, ba, bb = eph.kernel["earth"], eph.kernel[kernel_key(a)], eph.kernel[kernel_key(b)]

    def separation_deg(t: Any) -> Any:
        e = earth.at(t)
        return e.observe(ba).apparent().separation_from(e.observe(bb).apparent()).degrees

    # The Moon laps a planet every ~27-30 d; planet pairs change more slowly.
    separation_deg.step_days = 0.5 if MOON in (a, b) else 2.0  # type: ignore[attr-defined]
    return separation_deg


def conjunctions(
    eph: Ephemeris, start: datetime, end: datetime, max_sep_deg: float = 2.0
) -> list[Event]:
    """Closest approaches below ``max_sep_deg`` among the planets and the Moon."""
    t0, t1 = _times(eph, start, end)
    names = [MOON, *PLANETS]
    out = []
    for a, b in combinations(names, 2):
        times, values = find_minima(t0, t1, _separation_fn(eph, a, b))
        out += [
            Event(kind="conjunction", utc=t.utc_datetime(), bodies=(a, b), value_deg=float(v))
            for t, v in zip(times, values, strict=True)
            if float(v) < max_sep_deg
        ]
    return out


def all_events(
    eph: Ephemeris, start: datetime, end: datetime, max_sep_deg: float = 2.0
) -> list[Event]:
    """Every supported event in [start, end), sorted by time."""
    events = (
        moon_phases(eph, start, end)
        + oppositions(eph, start, end)
        + greatest_elongations(eph, start, end)
        + conjunctions(eph, start, end, max_sep_deg)
    )
    return sorted(events, key=lambda e: e.utc)
