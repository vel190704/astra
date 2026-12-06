"""Golden and cross-engine tests for visibility.

Rise/set and twilight vs Horizons (sun_moon_rts_twilight_chennai.json), <= 5 s
    Golden times are crossings of Horizons' 1-min airless topocentric elevation at the
    USNO thresholds (scripts/golden/rts.py). Observed agreement ~0.05 s; the golden
    interpolation itself is good to ~0.1 s. A 0.3 s UT1 error (e.g. the 2027-09-15
    extrapolated night) would move these by ~0.3 s. Tightened from PLAN.md's 60 s, which
    at Chennai barely separated the Sun's upper-limb (-0.8333 deg) and centre (-0.5667 deg)
    conventions: the Sun sets almost vertically here, so 16' of horizon is only 66-71 s.
    Guard: the point-source horizon for the Sun must fail (sunset and sunrise).

Moon illumination vs Horizons quantity 10 (moon_illumination.json), <= 0.5 pp.

Transits vs Astropy (cross-engine), |hour angle| <= 1 s of time
    Astropy reads the same DE440s kernel through ``solar_system_ephemeris`` and computes the
    apparent hour angle in its HADec frame at our transit instant.
"""

import dataclasses
from datetime import date, datetime, timedelta
from typing import Any

import astropy.units as u
import pytest
from astropy.coordinates import EarthLocation, HADec, get_body, solar_system_ephemeris
from astropy.time import Time
from skyfield import almanac

from astra_science.coordinates import Observer, altaz, observer_at
from astra_science.timescales import TWILIGHT_DEG
from astra_science.visibility import (
    POINT_HORIZON_DEG,
    SUN_HORIZON_DEG,
    current_night,
    dark_window,
    moon_phase,
    moon_upper_limb_up,
    rise_transit_set,
    twilight,
)
from tests.ephemeris_required import require_ephemeris
from tests.science.golden_files import load, utc

RTS = load("sun_moon_rts_twilight_chennai.json")
ILLUM = load("moon_illumination.json")
SITE = RTS["site"]
CHENNAI = Observer(
    lat_deg=SITE["lat_deg"], lon_deg=SITE["lon_deg"], elevation_m=SITE["elevation_m"]
)
TOL_S: float = RTS["tolerance_s"]
NIGHTS = RTS["rows"]


def _window(row: dict[str, Any]) -> tuple[datetime, datetime]:
    return utc(row["window_start_utc"]), utc(row["window_end_utc"])


def _check(ours: datetime | None, golden: list[str], label: str) -> None:
    assert len(golden) <= 1, "golden window holds at most one event of each kind"
    if not golden:
        assert ours is None, f"{label}: we found {ours}, Horizons none"
        return
    assert ours is not None, f"{label}: missing"
    err = abs((ours - utc(golden[0])).total_seconds())
    assert err <= TOL_S, f"{label}: {err:.2f} s"


def test_thresholds_match_golden() -> None:
    th = RTS["thresholds_deg"]
    assert th["sun"] == pytest.approx(SUN_HORIZON_DEG)
    for name, deg in TWILIGHT_DEG.items():
        assert th[name] == deg


@pytest.mark.parametrize("row", NIGHTS, ids=lambda r: r["night_date"])
def test_sun_and_twilight_match_horizons(row: dict[str, Any]) -> None:
    tw = twilight(require_ephemeris(), CHENNAI, _window(row))
    ev = row["events"]
    _check(tw.sunset_utc, ev["sunset"], "sunset")
    _check(tw.sunrise_utc, ev["sunrise"], "sunrise")
    for name in TWILIGHT_DEG:
        _check(tw.dusk_utc[name], ev[f"{name}_dusk"], f"{name} dusk")
        _check(tw.dawn_utc[name], ev[f"{name}_dawn"], f"{name} dawn")


@pytest.mark.parametrize("row", NIGHTS, ids=lambda r: r["night_date"])
def test_moonrise_moonset_match_horizons(row: dict[str, Any]) -> None:
    rts = rise_transit_set(require_ephemeris(), CHENNAI, "moon", _window(row))
    _check(rts.rise_utc, row["events"]["moonrise"], "moonrise")
    _check(rts.set_utc, row["events"]["moonset"], "moonset")


@pytest.mark.parametrize("row", NIGHTS, ids=lambda r: r["night_date"])
def test_sun_rise_set_via_rise_transit_set(row: dict[str, Any]) -> None:
    rts = rise_transit_set(require_ephemeris(), CHENNAI, "sun", _window(row))
    _check(rts.set_utc, row["events"]["sunset"], "sunset")
    _check(rts.rise_utc, row["events"]["sunrise"], "sunrise")


@pytest.mark.parametrize("row", NIGHTS, ids=lambda r: r["night_date"])
def test_wrong_sun_horizon_fails(row: dict[str, Any]) -> None:
    """Guard: Sun's centre at -0.5667 deg (no semi-diameter) must FAIL the 5 s tolerance."""
    eph = require_ephemeris()
    ts = eph.timescale
    w = _window(row)
    args = (observer_at(eph, CHENNAI), eph.kernel["sun"], ts.from_datetime(w[0]))
    for finder, key in ((almanac.find_settings, "sunset"), (almanac.find_risings, "sunrise")):
        t, _ = finder(*args, ts.from_datetime(w[1]), horizon_degrees=POINT_HORIZON_DEG)
        wrong = t[0].utc_datetime()
        assert abs((wrong - utc(row["events"][key][0])).total_seconds()) > TOL_S, key


@pytest.mark.parametrize("row", ILLUM["rows"], ids=lambda r: r["utc"])
def test_moon_illumination_matches_horizons(row: dict[str, Any]) -> None:
    ph = moon_phase(require_ephemeris(), utc(row["utc"]))
    assert abs(ph.illumination_pct - row["illumination_pct"]) <= ILLUM["tolerance_pct_points"]


SITE_ASTROPY = EarthLocation.from_geodetic(
    lon=CHENNAI.lon_deg * u.deg, lat=CHENNAI.lat_deg * u.deg, height=CHENNAI.elevation_m * u.m
)


@pytest.mark.parametrize(
    "body", [("sun", "sun"), ("moon", "moon"), ("jupiter barycenter", "jupiter")]
)
@pytest.mark.parametrize("row", NIGHTS, ids=lambda r: r["night_date"])
def test_transit_hour_angle_zero_in_astropy(row: dict[str, Any], body: tuple[str, str]) -> None:
    eph = require_ephemeris()
    rts = rise_transit_set(eph, CHENNAI, body[0], _window(row))
    assert rts.transit_utc is not None
    t = Time(rts.transit_utc)
    with solar_system_ephemeris.set(str(eph.path)):
        pos = get_body(body[1], t, SITE_ASTROPY)
    ha = pos.transform_to(HADec(obstime=t, location=SITE_ASTROPY, pressure=0 * u.hPa)).ha
    ha_s = float(ha.wrap_at(12 * u.hourangle).to(u.hourangle).value) * 3600.0
    assert abs(ha_s) <= 1.0, f"{body[0]}: HA {ha_s:.3f} s"
    # Transit = meridian passage (HA 0), not maximum altitude: the Moon's declination
    # changes fast enough (up to ~0.004 deg/min) that it can keep climbing after transit.
    alt_t = altaz(eph, body[0], rts.transit_utc, CHENNAI, None).alt_deg
    assert rts.transit_alt_deg == pytest.approx(alt_t, abs=1e-9)


@pytest.mark.parametrize("row", NIGHTS, ids=lambda r: r["night_date"])
def test_dark_window_is_astronomical_dusk_to_dawn(row: dict[str, Any]) -> None:
    (start, end), *rest = dark_window(require_ephemeris(), CHENNAI, _window(row))
    assert rest == []
    _check(start, row["events"]["astronomical_dusk"], "dark start")
    _check(end, row["events"]["astronomical_dawn"], "dark end")


@pytest.mark.parametrize("row", NIGHTS, ids=lambda r: r["night_date"])
def test_dark_window_moon_down_matches_golden_moon_times(row: dict[str, Any]) -> None:
    eph = require_ephemeris()
    full = dark_window(eph, CHENNAI, _window(row))[0]
    parts = dark_window(eph, CHENNAI, _window(row), require_moon_down=True)
    moon_edges = [utc(x) for k in ("moonrise", "moonset") for x in row["events"][k]]
    for a, b in parts:
        assert full[0] <= a < b <= full[1]
        mid = a + (b - a) / 2
        assert not moon_upper_limb_up(eph, CHENNAI, mid)
        for edge in (a, b):  # each boundary is darkness or a golden moonrise/moonset
            if edge not in full:
                assert any(abs((edge - m).total_seconds()) <= TOL_S for m in moon_edges)


def test_dark_window_empty_when_no_darkness() -> None:
    eph = require_ephemeris()
    # Tromsø near midsummer: the Sun never reaches -18 deg.
    tromso = dataclasses.replace(CHENNAI, lat_deg=69.65, lon_deg=18.96, elevation_m=0)
    start = datetime.fromisoformat("2026-06-21T10:44:00+00:00")
    assert dark_window(eph, tromso, (start, start + timedelta(days=1))) == []


@pytest.mark.parametrize("row", NIGHTS, ids=lambda r: r["night_date"])
def test_current_night_rolls_over_at_sunrise(row: dict[str, Any]) -> None:
    """Before the morning sunrise it is still the previous evening's night; from sunrise on
    the dashboard shows the coming night (the mean-noon window is only the search range)."""
    eph = require_ephemeris()
    night = date.fromisoformat(row["night_date"])
    sunrise = utc(row["events"]["sunrise"][0])
    sunset = utc(row["events"]["sunset"][0])
    assert current_night(eph, CHENNAI, sunset + timedelta(hours=1)) == night
    assert current_night(eph, CHENNAI, sunrise - timedelta(seconds=TOL_S)) == night
    assert current_night(eph, CHENNAI, sunrise + timedelta(seconds=TOL_S)) == night + timedelta(1)
    # Mid-morning, before local mean noon: already the coming night.
    assert current_night(eph, CHENNAI, sunrise + timedelta(hours=3)) == night + timedelta(1)


def test_current_night_without_sunrise_falls_back_to_noon_rule() -> None:
    eph = require_ephemeris()
    tromso = dataclasses.replace(CHENNAI, lat_deg=69.65, lon_deg=18.96, elevation_m=0)
    # Polar night: no sunrise in the window, so the mean-noon rule decides.
    morning = datetime.fromisoformat("2026-12-21T08:00:00+00:00")
    assert current_night(eph, tromso, morning) == date(2026, 12, 20)
