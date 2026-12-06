"""events_2027.json: Moon phases, oppositions, greatest elongations, conjunctions < 2 deg.

All geocentric, from Horizons series, located by interpolation (see golden.horizons):

- Moon phases (Jan-Mar 2027): apparent ecliptic longitude of date (quantity 31) of the Moon
  minus that of the Sun crosses 0/90/180/270 deg. Hourly samples, cubic interpolation.
- Oppositions (2027, Mars-Neptune): planet minus Sun ecliptic longitude (quantity 31)
  crosses 180 deg. Daily scan, then hourly samples within +/-2 d.
- Greatest elongations (2027, Mercury and Venus): local maxima of the Sun-Observer-Target
  elongation (quantity 23) for the daily scan; then hourly within +/-3 d, with elongation
  computed as the separation of apparent RA/Dec of date (quantity 2) of planet and Sun,
  quartic through 5 samples.
- Conjunctions: local minima < 2 deg of the angular separation between apparent RA/Dec of
  date (quantity 2). Planet pairs over 2027 (daily scan, hourly refine within +/-2 d) and
  Moon-planet pairs over Jan-Mar 2027 (hourly scan, 10-min refine within +/-3 h).
"""

import math
from datetime import timedelta
from itertools import combinations
from typing import Any

import numpy as np
from astropy.time import Time

from golden.horizons import (
    BODIES,
    GEOCENTRE,
    PLANET_IDS,
    Fetched,
    crossings,
    extrema,
    fetch,
    iso_utc,
    write_golden,
)

YEAR = ("2027-01-01 00:00", "2027-12-31 00:00")
QUARTER = ("2027-01-01 00:00", "2027-03-31 00:00")
PHASES = ["new_moon", "first_quarter", "full_moon", "last_quarter"]
URLS: list[str] = []


def _get(target: str, start: str, stop: str, step: str, q: str) -> Fetched:
    got = fetch(target, GEOCENTRE, start, stop, step, q)
    URLS.append(got.url)
    return got


def _around(jd: float, days: float) -> tuple[str, str]:
    t = Time(jd, format="jd", scale="utc").to_datetime()
    fmt = "%Y-%m-%d %H:%M"
    return (
        (t - timedelta(days=days)).replace(second=0, microsecond=0).strftime(fmt),
        (t + timedelta(days=days)).replace(second=0, microsecond=0).strftime(fmt),
    )


def _unwrap_deg(x: np.ndarray) -> np.ndarray:
    return np.degrees(np.unwrap(np.radians(x)))


def _sep_deg(ra1: np.ndarray, d1: np.ndarray, ra2: np.ndarray, d2: np.ndarray) -> np.ndarray:
    ra1, d1, ra2, d2 = (np.radians(v) for v in (ra1, d1, ra2, d2))
    dra = ra2 - ra1
    num = np.hypot(
        np.cos(d2) * np.sin(dra), np.cos(d1) * np.sin(d2) - np.sin(d1) * np.cos(d2) * np.cos(dra)
    )
    den = np.sin(d1) * np.sin(d2) + np.cos(d1) * np.cos(d2) * np.cos(dra)
    return np.degrees(np.arctan2(num, den))


def _level_crossings(
    jd: np.ndarray, y: np.ndarray, step: float, offset: float
) -> list[tuple[float, float]]:
    """Crossings of every level offset + k*step within the range of ``y``."""
    out = []
    k0, k1 = math.floor((y.min() - offset) / step), math.ceil((y.max() - offset) / step)
    for k in range(k0, k1 + 1):
        level = offset + k * step
        out += [(j, level) for j, _ in crossings(jd, y, level)]
    return sorted(out)


def moon_phases() -> list[dict[str, Any]]:
    moon = _get("301", *QUARTER, "1h", "31")
    sun = _get("10", *QUARTER, "1h", "31")
    diff = _unwrap_deg(moon.col("ObsEclLon") - sun.col("ObsEclLon"))
    return [
        {"kind": "moon_phase", "phase": PHASES[round(level / 90) % 4], "utc": iso_utc(j)}
        for j, level in _level_crossings(moon.jd_utc(), diff, 90.0, 0.0)
    ]


def oppositions() -> list[dict[str, Any]]:
    out = []
    sun = _get("10", *YEAR, "1d", "31")
    for pid in PLANET_IDS[2:]:
        planet = _get(pid, *YEAR, "1d", "31")
        diff = _unwrap_deg(planet.col("ObsEclLon") - sun.col("ObsEclLon"))
        for j, _ in _level_crossings(planet.jd_utc(), diff, 360.0, 180.0):
            s2 = _get("10", *_around(j, 2), "1h", "31")
            p2 = _get(pid, *_around(j, 2), "1h", "31")
            d2 = _unwrap_deg(p2.col("ObsEclLon") - s2.col("ObsEclLon"))
            fine = _level_crossings(p2.jd_utc(), d2, 360.0, 180.0)
            assert len(fine) == 1, fine
            out.append(
                {"kind": "opposition", "bodies": [BODIES[pid][0]], "utc": iso_utc(fine[0][0])}
            )
    return out


def greatest_elongations() -> list[dict[str, Any]]:
    out = []
    for pid in PLANET_IDS[:2]:
        daily = _get(pid, *YEAR, "1d", "23")
        for j, _ in extrema(daily.jd_utc(), daily.col("elong"), "max"):
            # Quantity 23 is printed to 0.001 deg, too coarse near a flat maximum, so the
            # refined elongation is the separation of apparent RA/Dec (quantity 2, 1e-9 deg).
            fine = _get(pid, *_around(j, 3), "1h", "2,23")
            sun = _get("10", *_around(j, 3), "1h", "2")
            elong = _sep_deg(
                fine.col("RA_app"), fine.col("DEC_app"), sun.col("RA_app"), sun.col("DEC_app")
            )
            ((jf, value),) = [
                e for e in extrema(fine.jd_utc(), elong, "max") if abs(e[0] - j) < 1.5
            ]
            i = int(np.argmin(abs(fine.jd_utc() - jf)))
            side = "east" if str(fine.table["elongFlag"][i]).strip() == "/T" else "west"
            out.append(
                {
                    "kind": "greatest_elongation",
                    "bodies": [BODIES[pid][0]],
                    "utc": iso_utc(jf),
                    "value_deg": value,
                    "side": side,
                }
            )
    return out


def _pair_minima(
    a: str, b: str, span: tuple[str, str], scan: str, refine: str, half_width_d: float
) -> list[dict[str, Any]]:
    fa, fb = _get(a, *span, scan, "2"), _get(b, *span, scan, "2")
    sep = _sep_deg(fa.col("RA_app"), fa.col("DEC_app"), fb.col("RA_app"), fb.col("DEC_app"))
    out = []
    for j, s in extrema(fa.jd_utc(), sep, "min"):
        if s > 2.5:
            continue
        ga, gb = (
            _get(a, *_around(j, half_width_d), refine, "2"),
            _get(b, *_around(j, half_width_d), refine, "2"),
        )
        sep2 = _sep_deg(ga.col("RA_app"), ga.col("DEC_app"), gb.col("RA_app"), gb.col("DEC_app"))
        mins = [e for e in extrema(ga.jd_utc(), sep2, "min") if abs(e[0] - j) < half_width_d / 2]
        ((jf, value),) = mins
        if value < 2.0:
            out.append(
                {
                    "kind": "conjunction",
                    "bodies": [BODIES[a][0], BODIES[b][0]],
                    "utc": iso_utc(jf),
                    "value_deg": value,
                }
            )
    return out


def conjunctions() -> list[dict[str, Any]]:
    out = []
    for a, b in combinations(PLANET_IDS, 2):
        out += _pair_minima(a, b, YEAR, "1d", "1h", 2.0)
    for p in PLANET_IDS:
        out += _pair_minima("301", p, QUARTER, "1h", "10m", 0.125)
    return out


def generate() -> None:
    events = moon_phases() + oppositions() + greatest_elongations() + conjunctions()
    events.sort(key=lambda e: e["utc"])
    for e in events:
        print(e)
    write_golden(
        "events_2027.json",
        {
            "description": "Geocentric Moon phases, oppositions, max elongations, conjunctions",
            "method": __doc__,
            "windows": {"year": YEAR, "moon": QUARTER},
            "tolerances": {
                "moon_phase_s": 60.0,
                "opposition_s": 600.0,
                "greatest_elongation_s": 3600.0,
                "greatest_elongation_deg": 0.01,
                "conjunction_s": 600.0,
                "conjunction_arcsec": 1.0,
            },
            "query": {"service": "JPL Horizons API", "location": GEOCENTRE, "urls": URLS},
            "events": events,
        },
    )
