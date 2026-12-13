"""Target score: exact hand-calculated factor values, constants, and geometry cross-checks.

The factor shapes are design choices (approved in M3), so their tests are exact values. The
geometry reuses altaz_many (validated vs Astropy and Horizons); here it is cross-checked
against the scalar coordinates.altaz on the same grid (1e-6 deg).
"""

import dataclasses
import math
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from astra_science.coordinates import Observer, altaz, angular_separation_deg
from astra_science.targets import (
    DEFAULT_CONSTANTS as C,
)
from astra_science.targets import (
    ScoringConstants,
    TargetGeometry,
    body_geometry,
    catalogue_geometry,
    f_alt,
    f_cloud,
    f_dark,
    f_mag,
    f_moon,
    limiting_magnitude,
    moon_kind,
    night_grid,
    sb_limit,
    score,
)
from tests.ephemeris_required import require_ephemeris

CHENNAI = Observer(13.0827, 80.2707, 6.0)


def test_every_constant_is_documented() -> None:
    docs = C.documented()
    assert len(docs) == len(dataclasses.fields(ScoringConstants))
    assert all(d["doc"].strip() for d in docs.values())
    assert docs["alt_zero_deg"]["value"] == 20.0


@pytest.mark.parametrize(
    ("alt", "value"), [(None, 0), (10, 0), (20, 0), (40, 0.5), (60, 1), (85, 1)]
)
def test_f_alt(alt: float | None, value: float) -> None:
    assert f_alt(alt).value == pytest.approx(value)


@pytest.mark.parametrize(("minutes", "value"), [(0, 0), (60, 0.5), (120, 1), (400, 1)])
def test_f_dark(minutes: float, value: float) -> None:
    assert f_dark(minutes).value == pytest.approx(value)


def test_limiting_magnitude() -> None:
    assert limiting_magnitude(6.0, 7.0) == pytest.approx(6.0)
    assert limiting_magnitude(6.0, 50.0) == pytest.approx(6.0 + 5 * math.log10(50 / 7))  # 10.27
    assert limiting_magnitude(4.0, 3.0) == pytest.approx(4.0)  # below the pupil: no gain


def test_f_mag_point_sources() -> None:
    assert f_mag(6.0, 6.0, 6.0).value == pytest.approx(0.5)  # at the limit
    assert f_mag(0.0, 6.0, 6.0).value == pytest.approx(1 / (1 + math.exp(-12)))
    assert f_mag(7.73, 6.0, 6.0).value < 0.05  # Neptune by eye
    assert f_mag(None, 6.0, 6.0).value == C.unknown_mag_factor


def test_f_mag_extended_objects() -> None:
    # M31-like: V 3.4, SB 23.6 under NELM 4 -> SB margin 19.0 - 23.6 = -4.6 is the tighter one.
    f = f_mag(3.44, 4.0, 4.0, surface_brightness=23.63)
    assert sb_limit(4.0) == pytest.approx(19.0)
    assert f.inputs["used_margin"] == pytest.approx(19.0 - 23.63, abs=0.01)
    assert f.value < 0.001
    # No SB known: 90' wide object penalised by 2.5 * log10(90).
    g = f_mag(4.0, 6.0, 6.0, size_arcmin=90.0)
    assert g.inputs["size_penalty_mag"] == pytest.approx(2.5 * math.log10(90), abs=0.01)
    assert g.value < f_mag(4.0, 6.0, 6.0).value


def test_f_moon() -> None:
    assert f_moon("planet", 1.0, 1.0, 5.0).value == 1.0  # planets ignore the Moon
    assert f_moon("galaxy", 0.0, 1.0, 5.0).value == 1.0  # new Moon
    assert f_moon("galaxy", 1.0, 1.0, 5.0).value == pytest.approx(0.0)  # full, close, all night
    far = f_moon("galaxy", 1.0, 1.0, 120.0).value  # full but far: only general glow
    assert far == pytest.approx(1 - 1.0 * (1 - C.moon_proximity_weight))
    assert f_moon("galaxy", 1.0, 0.5, 120.0).value == pytest.approx(1 - 0.5 * 0.4)
    assert f_moon("open_cluster", 1.0, 1.0, 5.0).value == pytest.approx(1 - 0.4)


def test_f_cloud() -> None:
    none = f_cloud(None)
    assert none.value == 1.0
    assert none.inputs["forecast"] is False
    assert f_cloud(30.0).value == pytest.approx(0.7)
    assert f_cloud(100.0).value == 0.0


def test_moon_kind_mapping() -> None:
    assert moon_kind("galaxy_pair") == "galaxy"
    assert moon_kind("hii_region") == "nebula"
    assert moon_kind("cluster_nebula") == "nebula"
    assert moon_kind("star_association") == "open_cluster"
    assert moon_kind("supernova_remnant") == "nebula"


def test_score_is_the_product_and_splits_geometry_from_conditions() -> None:
    g = TargetGeometry(
        max_alt_deg=50.0, best_utc=None, minutes_above=90.0, moon_separation_deg=60.0
    )
    s = score(g, "open_cluster", 5.0, 6.0, 6.0, 0.5, 0.5, 20.0)
    assert set(s.geometry) == {"alt", "dark"}
    assert set(s.conditions) == {"mag", "moon", "cloud"}
    expected = math.prod(f.value for f in (*s.geometry.values(), *s.conditions.values()))
    assert s.score == pytest.approx(expected)
    zero = score(
        dataclasses.replace(g, max_alt_deg=15.0), "open_cluster", 5.0, 6.0, 6.0, 0, 0, None
    )
    assert zero.score == 0.0  # one deal-breaker zeroes the product


def test_constants_are_tunable() -> None:
    g = TargetGeometry(
        max_alt_deg=40.0, best_utc=None, minutes_above=60.0, moon_separation_deg=None
    )
    lenient = ScoringConstants(alt_zero_deg=10.0, dark_full_min=60.0)
    assert (
        score(g, "star", 1.0, 6.0, 6.0, 0, 0, None, c=lenient).score
        > score(g, "star", 1.0, 6.0, 6.0, 0, 0, None).score
    )


def test_geometry_matches_scalar_altaz() -> None:
    eph = require_ephemeris()
    start = datetime(2026, 12, 6, 13, 30, tzinfo=UTC)
    grid = night_grid(eph, CHENNAI, start, start + timedelta(hours=10), 10, None)
    ra, dec = np.array([88.7929, 279.2347]), np.array([7.4071, 38.7837])  # ~Betelgeuse, ~Vega
    geo = catalogue_geometry(eph, CHENNAI, grid, 10, None, ra, dec)
    from astra_science.coordinates import StarRecord

    for j, g in enumerate(geo):
        rec = StarRecord(float(ra[j]), float(dec[j]), 0, 0, 0, 0)
        alts = [altaz(eph, rec, t, CHENNAI, None).alt_deg for t in grid.times]
        assert g.max_alt_deg == pytest.approx(max(alts), abs=1e-6)
        assert g.best_utc == grid.times[int(np.argmax(alts))]
        assert g.minutes_above == 10 * sum(a >= 30 for a in alts)
    # Betelgeuse (Dec +7.4) culminates ~84 deg up at Chennai during this December night.
    assert 83 < (geo[0].max_alt_deg or 0) < 85


def test_body_geometry_and_moon_separation() -> None:
    eph = require_ephemeris()
    start = datetime(2026, 12, 6, 13, 30, tzinfo=UTC)
    grid = night_grid(eph, CHENNAI, start, start + timedelta(hours=10), 10, None)
    jup = body_geometry(eph, CHENNAI, grid, 10, None, "jupiter barycenter")
    assert jup.best_utc is not None
    m = altaz(eph, "moon", jup.best_utc, CHENNAI, None)
    j = altaz(eph, "jupiter barycenter", jup.best_utc, CHENNAI, None)
    assert jup.moon_separation_deg == pytest.approx(
        angular_separation_deg(j.az_deg, j.alt_deg, m.az_deg, m.alt_deg), abs=1e-6
    )
    assert body_geometry(eph, CHENNAI, grid, 10, None, "moon").moon_separation_deg is None


def test_moon_is_never_too_faint() -> None:
    g = TargetGeometry(
        max_alt_deg=70.0, best_utc=None, minutes_above=200.0, moon_separation_deg=None
    )
    s = score(g, "moon", None, 6.0, 6.0, 1.0, 1.0, None)
    assert s.conditions["mag"].value == 1.0
    assert s.conditions["moon"].value == 1.0


# ----------------------------------------------------------------- grouping, ranking, best time

from astra_science.targets import limiting_factor, rank_key, target_group  # noqa: E402


def test_groups() -> None:
    assert target_group("moon") == target_group("planet") == "solar_system"
    assert target_group("star") == "stars"
    assert target_group("galaxy") == target_group("open_cluster") == "deep_sky"


def test_tie_break_order() -> None:
    rows = [
        # (name, score, minutes above 30 deg, peak altitude)
        ("Saturn", 1.0, 240.0, 70.0),
        ("Jupiter", 1.0, 420.0, 76.0),
        ("Mars", 1.0, 420.0, 81.0),  # same score and minutes as Jupiter, higher peak
        ("Venus", 0.4, 600.0, 89.0),  # most time and highest, but a lower score
        ("Mercury", 1.0, 240.0, 70.0),  # exact tie with Saturn: name decides
        ("Neptune", 0.0, 0.0, None),  # type: ignore[list-item]
    ]
    ranked = sorted(rows, key=lambda r: rank_key(r[1], r[2], r[3], r[0]))
    assert [r[0] for r in ranked] == ["Mars", "Jupiter", "Mercury", "Saturn", "Venus", "Neptune"]


def test_scores_equal_at_displayed_precision_are_ties() -> None:
    """f_mag is a logistic: 'saturated' scores differ only in invisible digits (seen on the
    real catalogue: Sirius 0.99999, Rigel 0.99998). Those must fall through to minutes."""
    rows = [
        ("Sirius", 0.9999931, 420.0, 60.0),
        ("Rigel", 0.9999822, 460.0, 69.0),
        ("Aldebaran", 0.9999650, 500.0, 86.0),
        ("Canopus", 0.94, 600.0, 40.0),  # visibly lower score: still after the tie group
    ]
    ranked = sorted(rows, key=lambda r: rank_key(r[1], r[2], r[3], r[0]))
    assert [r[0] for r in ranked] == ["Aldebaran", "Rigel", "Sirius", "Canopus"]


def test_limiting_factor() -> None:
    g = TargetGeometry(
        max_alt_deg=70.0, best_utc=None, minutes_above=300.0, moon_separation_deg=10.0
    )
    faint = score(g, "galaxy", 9.0, 6.0, 6.0, 0.0, 0.0, None)
    assert limiting_factor(faint) == ("mag", faint.conditions["mag"].value)
    moonlit = score(g, "galaxy", 3.0, 10.0, 6.0, 1.0, 1.0, None)
    assert limiting_factor(moonlit) is not None
    assert limiting_factor(moonlit)[0] == "moon"  # type: ignore[index]
    perfect = score(g, "planet", -2.0, 6.0, 6.0, 1.0, 1.0, None)
    assert limiting_factor(perfect) is None  # all ~1 (planets ignore the Moon; f_mag 0.9999999)


def test_best_time_is_the_sample_of_peak_altitude_in_darkness() -> None:
    """A synthetic grid: best_utc is the instant of the highest sample; minutes_above
    counts samples at or above 30 deg times the step; the Moon separation is taken at
    the best instant."""
    from astra_science.targets import NightGrid, geometry_from_curves

    start = datetime(2026, 12, 6, 13, 30, tzinfo=UTC)
    times = tuple(start + timedelta(minutes=10 * i) for i in range(7))
    grid = NightGrid(times, np.array([-10.0] * 7), np.array([0.0] * 7))
    alt = np.array([[10.0], [25.0], [31.0], [48.0], [52.0], [40.0], [29.0]])
    az = np.array([[90.0]] * 7)
    (g,) = geometry_from_curves(alt, az, grid, 10)
    assert g.best_utc == times[4]
    assert g.max_alt_deg == 52.0
    assert g.minutes_above == 40.0  # 31, 48, 52, 40
    assert g.moon_separation_deg == pytest.approx(angular_separation_deg(90.0, 52.0, 0.0, -10.0))


def test_best_time_after_midnight_for_a_morning_object() -> None:
    """Real case: a star that culminates before dawn peaks late in the dark window."""
    eph = require_ephemeris()
    start = datetime(2026, 12, 6, 13, 30, tzinfo=UTC)  # 19:00 IST
    grid = night_grid(eph, CHENNAI, start, start + timedelta(hours=10), 10, None)
    # Arcturus-like position (RA ~213.9, Dec ~+19.2) rises after midnight in December.
    (g,) = catalogue_geometry(eph, CHENNAI, grid, 10, None, np.array([213.9]), np.array([19.2]))
    assert g.best_utc == grid.times[-1]  # still climbing at the end of darkness
    assert g.best_utc.astimezone(UTC).hour == 23  # 04:30 IST next morning
