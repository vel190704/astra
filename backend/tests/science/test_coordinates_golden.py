"""Golden tests: RA/Dec and alt/az vs JPL Horizons.

RA/Dec (planets_radec.json), tolerance 0.01 arcsec
    Horizons quantity 1 (geocentric astrometric, ICRF, light-time only) vs Skyfield
    ``earth.at(t).observe(body).radec()``. Stricter than PLAN.md's 1 arcsec because 1 arcsec
    cannot catch a TT/UTC mix-up (test_jupiter_golden.py). Remaining differences: DE441
    (Horizons) vs DE440s (ours), microarcseconds here. Independent of UT1.

Alt/az from Chennai, no refraction (planets_altaz_chennai.json)
    Horizons quantity 4 (topocentric apparent, AIRLESS) vs Skyfield
    ``(earth + wgs84 site).at(t).observe(body).apparent().altaz()``. Alt/az depends on UT1,
    so each row carries its Earth-orientation regime (ADR-012):
    - "final" (measured UT1 in both EOP sources) and "predicted" (inside both prediction
      windows): <= 1 arcsec.
    - "extrapolation" (beyond Horizons' EOP predictions): <= 5 arcsec, a separate test.
      UT1 predictions a year apart can differ by ~0.3 s (= 4.5 arcsec at the equator).

    Observed: <= 0.46 arcsec in-window. That residual is polar motion: with IERS UT1 but
    no polar motion we match Horizons to <= 0.06 arcsec (test_horizons_residual_is_polar_motion),
    i.e. Horizons' quantity 4 behaves as if polar motion were not applied to the site.
    We keep polar motion (IERS Conventions 2010, ch. 5; Astropy agrees to 0.001 arcsec).
    This is inferred from the residual pattern; confirm in the Horizons manual
    (https://ssd.jpl.nasa.gov/horizons/manual.html, "Earth orientation") before citing it.

Guards (each proves a tolerance can fail):
    - Standard refraction must fail the airless check.
    - Skyfield's built-in Delta-T timescale (0.1-0.3 s off from IERS after 2026-09-13) must
      fail <= 1 arcsec, so the test detects a wrong UT1.
"""

import dataclasses
from functools import cache
from typing import Any

import pytest
from skyfield.api import load as skyfield_load

from astra_science.coordinates import (
    STANDARD_REFRACTION,
    Observer,
    altaz,
    angular_separation_deg,
    astrometric_radec,
)
from astra_science.earth_orientation import build_iers_timescale
from astra_science.ephemeris import Ephemeris
from tests.ephemeris_required import require_ephemeris
from tests.science.golden_files import load, row_id, utc

RADEC = load("planets_radec.json")
ALTAZ = load("planets_altaz_chennai.json")
TOL = ALTAZ["tolerance_arcsec"]
SITE = ALTAZ["site"]
CHENNAI = Observer(
    lat_deg=SITE["lat_deg"], lon_deg=SITE["lon_deg"], elevation_m=SITE["elevation_m"]
)
IN_WINDOW = [r for r in ALTAZ["rows"] if r["eop_regime"] in ("final", "predicted")]
EXTRAPOLATION = [r for r in ALTAZ["rows"] if r["eop_regime"] == "extrapolation"]
BUILTIN_DRIFT_FROM = "2026-09-13"  # Skyfield 1.55 built-in UT1 > 0.1 s from IERS after this


def _altaz_sep_arcsec(eph: Ephemeris, row: dict[str, Any], refraction: Any = None) -> float:
    pos = altaz(eph, row["skyfield_key"], utc(row["utc"]), CHENNAI, refraction=refraction)
    # Alt/az is a spherical system like RA/Dec, so the same great-circle formula applies.
    return angular_separation_deg(pos.az_deg, pos.alt_deg, row["az_deg"], row["alt_deg"]) * 3600


@cache
def _eph_with(variant: str) -> Ephemeris:
    eph = require_ephemeris()
    if variant == "builtin":
        ts = skyfield_load.timescale(builtin=True)
    else:
        ts, _ = build_iers_timescale(polar_motion=False)
    return dataclasses.replace(eph, timescale=ts)


def test_golden_coverage() -> None:
    bodies = {r["body"] for r in RADEC["rows"]}
    assert bodies == {
        "sun",
        "moon",
        "mercury",
        "venus",
        "mars",
        "jupiter",
        "saturn",
        "uranus",
        "neptune",
    }
    assert len(RADEC["rows"]) == 9 * 6
    assert ALTAZ["horizons_header"]["Atmos refraction"].startswith("NO (AIRLESS)")
    days = {r["utc"][:10]: r["eop_regime"] for r in ALTAZ["rows"]}
    assert list(days.values()).count("final") >= 2  # never shift with IERS updates
    assert "extrapolation" in days.values()


def test_in_window_rows_are_inside_horizons_eop_predictions() -> None:
    end = ALTAZ["earth_orientation"]["horizons_eop_predicted_until"]
    assert all(r["utc"][:10] <= end for r in IN_WINDOW)
    assert all(r["utc"][:10] > end for r in EXTRAPOLATION)


@pytest.mark.parametrize("row", RADEC["rows"], ids=row_id)
def test_radec_matches_horizons(row: dict[str, Any]) -> None:
    pos = astrometric_radec(require_ephemeris(), row["skyfield_key"], utc(row["utc"]))
    sep = angular_separation_deg(pos.ra_deg, pos.dec_deg, row["ra_deg"], row["dec_deg"]) * 3600
    assert sep <= RADEC["tolerance_arcsec"], f"{sep:.5f} arcsec"
    assert pos.frame == "ICRS"


@pytest.mark.parametrize("row", IN_WINDOW, ids=row_id)
def test_altaz_matches_horizons(row: dict[str, Any]) -> None:
    sep = _altaz_sep_arcsec(require_ephemeris(), row)
    assert sep <= TOL[row["eop_regime"]], f"{row['eop_regime']}: {sep:.3f} arcsec"


@pytest.mark.parametrize("row", EXTRAPOLATION, ids=row_id)
def test_altaz_beyond_horizons_eop_window_extrapolation(row: dict[str, Any]) -> None:
    """Labelled extrapolation: both sides predict UT1 beyond Horizons' EOP file."""
    sep = _altaz_sep_arcsec(require_ephemeris(), row)
    assert sep <= TOL["extrapolation"], f"{sep:.3f} arcsec"


@pytest.mark.parametrize("row", IN_WINDOW, ids=row_id)
def test_horizons_residual_is_polar_motion(row: dict[str, Any]) -> None:
    """Diagnostic: with IERS UT1 but without polar motion we match Horizons to 0.1 arcsec."""
    assert _altaz_sep_arcsec(_eph_with("no-polar-motion"), row) <= 0.1


GUARD_ROWS = [r for r in IN_WINDOW if r["utc"][:10] >= BUILTIN_DRIFT_FROM]


def test_guard_rows_exist() -> None:
    assert len(GUARD_ROWS) >= 2 * 9


@pytest.mark.parametrize("row", GUARD_ROWS, ids=row_id)
def test_builtin_skyfield_ut1_fails_1_arcsec(row: dict[str, Any]) -> None:
    """Guard: Skyfield's stale built-in Delta-T must FAIL the 1 arcsec check."""
    sep = _altaz_sep_arcsec(_eph_with("builtin"), row)
    assert sep > TOL[row["eop_regime"]], f"built-in UT1 gave only {sep:.3f} arcsec"


ABOVE_HORIZON = [r for r in IN_WINDOW if r["alt_deg"] > 0]


@pytest.mark.parametrize("row", ABOVE_HORIZON, ids=row_id)
def test_refraction_on_fails_airless_golden(row: dict[str, Any]) -> None:
    """Guard: with standard refraction the 1 arcsec tolerance must be exceeded."""
    eph = require_ephemeris()
    sep = _altaz_sep_arcsec(eph, row, STANDARD_REFRACTION)
    assert sep > TOL[row["eop_regime"]]
    pos = altaz(eph, row["skyfield_key"], utc(row["utc"]), CHENNAI, STANDARD_REFRACTION)
    assert pos.alt_deg > row["alt_deg"]  # refraction always lifts the image
