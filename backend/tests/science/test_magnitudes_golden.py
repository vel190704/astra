"""Planet magnitudes: golden vs Horizons, port checks, and phase-angle ranges.

1. Horizons APmag (quantity 9), planet centres, <= 0.05 mag (planet_magnitudes.json).
   Horizons implements Mallama & Hilton (2018) including the Mars terms, so the residual
   is the geometry plus Horizons' 3-decimal printing (observed <= 0.0022 mag).
2. Port check, Mercury and Venus: with identical (r, delta, alpha) our formulas equal
   Skyfield's private ``_mercury_magnitude`` / ``_venus_magnitude`` to 1e-6 mag. That
   proves the transcription; test 1 proves the geometry. (TEST-ONLY private import.)
3. Port check, Mars: the authors' own test records from Ap_Mag V3 (SourceForge project
   planetary-magnitudes, Ap_Mag_Input_V3.txt, sha256 01793127...) reproduce to 0.001 mag
   (their values are printed to 0.001).
4. Mars aspect (sub-Earth/sub-solar longitude, heliocentric longitude) vs Horizons
   quantities 14, 15, 18 (mars_aspect.json): validates the IAU rotation constants.
5. Outside each formula's phase-angle range the result is None with a reason.
"""

import dataclasses
import itertools
from datetime import UTC, datetime
from typing import Any

import pytest

# TEST-ONLY import of Skyfield private functions, solely for the port check (item 2).
from skyfield.magnitudelib import _mercury_magnitude, _venus_magnitude

from astra_science import magnitudes as mag
from astra_science.magnitudes import (
    _L1_ROTATION,
    MAGNITUDE_UNSUPPORTED,
    _stirling,
    mars_aspect,
    mars_effective_cm_deg,
    mars_v,
    mercury_v,
    planet_geometry,
    planet_magnitude,
    venus_v,
)
from tests.ephemeris_required import require_ephemeris
from tests.science.golden_files import load, utc

MAGS = load("planet_magnitudes.json")
ASPECT = load("mars_aspect.json")


@pytest.mark.parametrize("row", MAGS["rows"], ids=lambda r: f"{r['body']}@{r['utc']}")
def test_magnitude_matches_horizons(row: dict[str, Any]) -> None:
    m = planet_magnitude(require_ephemeris(), row["body"], utc(row["utc"]))
    assert m.v_mag is not None, m.reason
    assert abs(m.v_mag - row["v_mag"]) <= MAGS["tolerance_mag"], f"{m.v_mag:.4f}"


GRID = list(itertools.product([0.31, 0.47, 0.72], [0.55, 1.0, 1.7], [2.0, 30.5, 90.0, 163.69]))


@pytest.mark.parametrize(("r", "d", "a"), GRID)
def test_mercury_port_matches_skyfield_formula(r: float, d: float, a: float) -> None:
    ours = mercury_v(r, d, a)
    assert ours is not None
    assert abs(ours - float(_mercury_magnitude(r, d, a))) < 1e-6


@pytest.mark.parametrize(("r", "d", "a"), [*GRID, (0.72, 0.3, 170.0), (0.72, 0.27, 178.9)])
def test_venus_port_matches_skyfield_formula(r: float, d: float, a: float) -> None:
    ours = venus_v(r, d, a)
    assert ours is not None
    assert abs(ours - float(_venus_magnitude(r, d, a))) < 1e-6


def test_venus_boundary_follows_paper_text() -> None:
    """M&H 2018: Eq. 3 is valid for alpha <= 163.7 deg; Skyfield/Ap_Mag use Eq. 4 there."""
    r, d = 0.72, 0.3
    eq3 = (
        -4.384
        + mag._dist(r, d)
        + sum(c * 163.7**k for k, c in enumerate([0, -1.044e-03, 3.687e-04, -2.814e-06, 8.938e-09]))
    )
    assert venus_v(r, d, 163.7) == pytest.approx(eq3, abs=1e-12)
    assert abs(venus_v(r, d, 163.7) - float(_venus_magnitude(r, d, 163.7))) > 0.005  # type: ignore[operator]


# Ap_Mag_Input_V3.txt, MARS section: Ob-lon, Sl-lon, hEcl-Lon, r, delta, S-T-O, new_ap_mag
AP_MAG_MARS = [
    ("2003-08-28 Eq.6 bright", 329.27, 330.76, 334.4996, 1.381191244505, 0.37274381097911,
     4.8948, -2.862),
    ("2004-07-19 Eq.6 faint", 76.84, 64.66, 147.3485, 1.664150453905, 2.58995164518460,
     11.5877, 1.788),
]  # fmt: skip


@pytest.mark.parametrize("rec", AP_MAG_MARS, ids=lambda r: r[0])
def test_mars_reproduces_authors_reference_values(rec: tuple[Any, ...]) -> None:
    _, sub_e, sub_s, hecl, r, d, a, expected = rec
    v = mars_v(r, d, a, sub_e, sub_s, hecl)
    assert v is not None
    assert abs(v - expected) <= 0.001


@pytest.mark.parametrize("row", ASPECT["rows"], ids=lambda r: r["utc"])
def test_mars_aspect_matches_horizons(row: dict[str, Any]) -> None:
    eph = require_ephemeris()
    asp = mars_aspect(eph, planet_geometry(eph, "mars", utc(row["utc"])))
    tol = ASPECT["tolerance_deg"]

    def diff(a: float, b: float) -> float:
        return abs((a - b + 180.0) % 360.0 - 180.0)

    assert diff(asp.sub_earth_lon_w, row["sub_earth_lon_w_deg"]) <= tol["sub_longitude"]
    assert diff(asp.sub_sun_lon_w, row["sub_sun_lon_w_deg"]) <= tol["sub_longitude"]
    assert diff(asp.helio_ecl_lon_deg, row["helio_ecl_lon_deg"]) <= tol["helio_ecl_lon"]


@pytest.mark.parametrize(("angle", "index"), [(0.0, 2), (10.0, 3), (350.0, 37), (360.0, 2)])
def test_stirling_returns_table_values_on_grid(angle: float, index: int) -> None:
    assert _stirling(_L1_ROTATION, angle) == pytest.approx(_L1_ROTATION[index], abs=1e-12)


def test_stirling_is_continuous_across_table_steps() -> None:
    for k in range(36):
        a = 10.0 * k
        assert _stirling(_L1_ROTATION, a - 1e-9) == pytest.approx(
            _stirling(_L1_ROTATION, a), abs=1e-6
        )


def test_effective_cm_wraps() -> None:
    assert mars_effective_cm_deg(10.0, 30.0) == 20.0
    assert mars_effective_cm_deg(350.0, 10.0) == 0.0  # mean across 0/360


@pytest.mark.parametrize(
    ("fn", "alpha"),
    [(mercury_v, 1.9), (mercury_v, 170.1), (venus_v, 0.0), (venus_v, 179.0)],
)
def test_out_of_range_is_none(fn: Any, alpha: float) -> None:
    assert fn(0.5, 1.0, alpha) is None


def test_mars_beyond_120_is_none() -> None:
    assert mars_v(1.5, 1.0, 120.1, 0.0, 0.0, 0.0) is None
    assert mars_v(1.5, 1.0, 120.0, 0.0, 0.0, 0.0) is not None


def test_public_result_carries_reason_outside_range(monkeypatch: pytest.MonkeyPatch) -> None:
    eph = require_ephemeris()
    when = datetime(2027, 1, 1, tzinfo=UTC)
    real = planet_geometry(eph, "mercury", when)
    monkeypatch.setattr(
        mag, "planet_geometry", lambda *_: dataclasses.replace(real, phase_angle_deg=175.0)
    )
    m = planet_magnitude(eph, "mercury", when)
    assert m.v_mag is None
    assert m.reason is not None
    assert "175.0 deg outside 2-170 deg" in m.reason


@pytest.mark.parametrize("body", ["sun", "moon", "pluto"])
def test_magnitude_unsupported_bodies(body: str) -> None:
    with pytest.raises(ValueError, match=r"planets only|unknown"):
        planet_magnitude(require_ephemeris(), body, datetime(2027, 1, 1, tzinfo=UTC))
    if body != "pluto":
        assert body in MAGNITUDE_UNSUPPORTED
