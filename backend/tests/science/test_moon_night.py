"""Topocentric Moon illumination and the observing-night rise/set rule.

Illumination (moon_illumination_chennai.json): Horizons quantity 10 from the Chennai site
and from the geocentre at the same instants. Topocentric <= 0.1 pp (same quantity, same
geometry); geocentric <= 0.5 pp. Five instants were chosen where parallax matters most
(quarter Moon on the horizon, |topo - geo| ~0.86 pp), so the 0.1 pp tolerance bites.

Night rise/set: built only from Skyfield risings/settings/transits, which are validated
against Horizons to <= 5 s (test_visibility_golden.py); these tests check the selection
rule (anchor at sunset; "up at sunset" or next rise, then the set that follows).
"""

import math
from datetime import date, datetime, timedelta
from typing import Any

import pytest

from astra_science.coordinates import Observer, altaz
from astra_science.timescales import night_window
from astra_science.visibility import (
    moon_illumination_pct,
    night_rise_set,
    rise_transit_set,
    twilight,
)
from tests.ephemeris_required import require_ephemeris
from tests.science.golden_files import load, utc

ILLUM = load("moon_illumination_chennai.json")
TOL = ILLUM["tolerance_pct_points"]
RTS = load("sun_moon_rts_twilight_chennai.json")
CHENNAI = Observer(13.0827, 80.2707, 6.0)


@pytest.mark.parametrize("row", ILLUM["rows"], ids=lambda r: r["utc"])
def test_topocentric_illumination_matches_horizons(row: dict[str, Any]) -> None:
    eph = require_ephemeris()
    topo = moon_illumination_pct(eph, utc(row["utc"]), CHENNAI)
    geo = moon_illumination_pct(eph, utc(row["utc"]))
    assert abs(topo - row["topocentric_pct"]) <= TOL["topocentric"]
    assert abs(geo - row["geocentric_pct"]) <= TOL["geocentric"]
    # The parallax effect itself agrees with Horizons' own difference.
    horizons_diff = row["topocentric_pct"] - row["geocentric_pct"]
    assert abs((topo - geo) - horizons_diff) <= TOL["topocentric"]


def test_golden_exercises_large_parallax() -> None:
    biggest = max(abs(r["topocentric_pct"] - r["geocentric_pct"]) for r in ILLUM["rows"])
    assert biggest > 0.8  # the tolerance is tested where it matters


@pytest.mark.parametrize("row", ILLUM["rows"], ids=lambda r: r["utc"])
def test_difference_within_parallax_bound(row: dict[str, Any]) -> None:
    """|topo - geo| <= 0.5 sin(i) HP: 0.5 * 1 * 1.025 deg (perigee) = 0.89 pp at most."""
    eph = require_ephemeris()
    when = utc(row["utc"])
    geo = moon_illumination_pct(eph, when)
    topo = moon_illumination_pct(eph, when, CHENNAI)
    sin_i = math.sqrt(max(0.0, 1 - (2 * geo / 100 - 1) ** 2))
    bound = 0.5 * sin_i * math.radians(1.025) * 100
    assert abs(topo - geo) <= bound + 1e-3


# ----------------------------------------------------------------- night rise/set


def _close(a: datetime | None, b: datetime | None, tol_s: float = 1.0) -> bool:
    """Same event from two searches over different windows (search grids differ)."""
    return (a is None and b is None) or (
        a is not None and b is not None and abs((a - b).total_seconds()) <= tol_s
    )


def _night(row: dict[str, Any]) -> tuple[date, datetime]:
    return date.fromisoformat(row["night_date"]), utc(row["events"]["sunset"][0])


@pytest.mark.parametrize(
    "body", ["moon", "mercury", "venus", "jupiter barycenter", "saturn barycenter"]
)
@pytest.mark.parametrize("row", RTS["rows"], ids=lambda r: r["night_date"])
def test_night_rise_set_rule(row: dict[str, Any], body: str) -> None:
    eph = require_ephemeris()
    night, sunset = _night(row)
    n = night_rise_set(eph, CHENNAI, body, night)
    assert n.sunset_utc is not None
    assert abs((n.sunset_utc - sunset).total_seconds()) <= RTS["tolerance_s"]
    later = rise_transit_set(eph, CHENNAI, body, (sunset, sunset + timedelta(days=3)))
    if n.up_at_sunset:
        assert n.rise_utc is None
        assert n.rose_utc is not None
        assert n.rose_utc < sunset
        assert _close(n.set_utc, later.set_utc)  # first set after sunset
    else:
        assert _close(n.rise_utc, later.rise_utc)  # first rise after sunset
        assert n.rose_utc is None
        assert n.rise_utc is not None
        # Start just after the rise: a search window opening exactly on an event makes
        # Skyfield's interpolation divide by a zero time step.
        start = n.rise_utc + timedelta(minutes=1)
        after_rise = rise_transit_set(eph, CHENNAI, body, (start, start + timedelta(days=2)))
        assert _close(n.set_utc, after_rise.set_utc)  # the set that follows that rise
        assert n.set_utc is not None
        assert n.rise_utc < n.set_utc
    if n.transit_utc is not None:  # transit lies between the shown rise (or sunset) and set
        assert n.set_utc is not None
        assert (n.rise_utc or sunset) < n.transit_utc < n.set_utc
    # Never a set before sunset.
    assert n.set_utc is None or n.set_utc > sunset


@pytest.mark.parametrize("row", RTS["rows"], ids=lambda r: r["night_date"])
def test_moonrise_matches_golden_when_after_sunset(row: dict[str, Any]) -> None:
    """Where Horizons' window holds a moonrise after sunset, it is the night's moonrise."""
    eph = require_ephemeris()
    night, sunset = _night(row)
    rises = [utc(x) for x in row["events"]["moonrise"] if utc(x) > sunset]
    n = night_rise_set(eph, CHENNAI, "moon", night)
    if rises and not n.up_at_sunset:
        assert n.rise_utc is not None
        assert abs((n.rise_utc - rises[0]).total_seconds()) <= RTS["tolerance_s"]


def test_up_at_sunset_agrees_with_altitude() -> None:
    """Up-at-sunset follows the rise/set convention: the body is above its rise horizon."""
    eph = require_ephemeris()
    for row in RTS["rows"]:
        night, sunset = _night(row)
        for body in ("jupiter barycenter", "saturn barycenter", "venus"):
            n = night_rise_set(eph, CHENNAI, body, night)
            alt = altaz(eph, body, sunset, CHENNAI, refraction=None).alt_deg
            assert n.up_at_sunset == (alt > -34.0 / 60.0), (row["night_date"], body, alt)


def test_never_up_in_polar_night_window() -> None:
    eph = require_ephemeris()
    tromso = Observer(69.65, 18.96, 0.0)
    n = night_rise_set(eph, tromso, "sun", date(2026, 12, 21))
    assert n.sunset_utc is None
    assert (
        twilight(eph, tromso, night_window(tromso.lon_deg, date(2026, 12, 21))).sunset_utc is None
    )
    assert n.never_up
    assert not n.always_up
