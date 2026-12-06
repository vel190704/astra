"""Altitude curves, phase names and the geometric "visible tonight" rule.

The curve is checked for consistency with coordinates.altaz (itself validated against
Horizons to <= 1 arcsec) and for its Sun zero crossing against the golden sunset.
"""

import itertools
from datetime import UTC, datetime, timedelta

import pytest

from astra_science.coordinates import STANDARD_REFRACTION, Observer, altaz
from astra_science.visibility import (
    SUN_HORIZON_DEG,
    AltitudeSample,
    altitude_curve,
    max_alt_while_dark,
    moon_phase,
    phase_name,
    up_after_dark,
)
from tests.ephemeris_required import require_ephemeris
from tests.science.golden_files import load, utc

RTS = load("sun_moon_rts_twilight_chennai.json")
CHENNAI = Observer(13.0827, 80.2707, 6.0)


def test_curve_samples_every_5_min_and_matches_altaz() -> None:
    eph = require_ephemeris()
    start = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    curve = altitude_curve(eph, CHENNAI, "jupiter barycenter", start, start + timedelta(hours=12))
    assert len(curve) == 12 * 12 + 1
    assert all(b.utc - a.utc == timedelta(minutes=5) for a, b in itertools.pairwise(curve))
    for s in curve[::36]:
        ref = altaz(eph, "jupiter barycenter", s.utc, CHENNAI, refraction=None)
        assert s.alt_deg == pytest.approx(ref.alt_deg, abs=1e-9)
        assert s.az_deg == pytest.approx(ref.az_deg, abs=1e-9)
        assert 0 <= s.az_deg < 360


def test_curve_with_refraction_matches_altaz() -> None:
    eph = require_ephemeris()
    start = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    curve = altitude_curve(eph, CHENNAI, "moon", start, start, refraction=STANDARD_REFRACTION)
    ref = altaz(eph, "moon", start, CHENNAI, STANDARD_REFRACTION)
    assert len(curve) == 1
    assert curve[0].alt_deg == pytest.approx(ref.alt_deg, abs=1e-9)


def test_curve_rejects_bad_step() -> None:
    with pytest.raises(ValueError, match="positive"):
        altitude_curve(require_ephemeris(), CHENNAI, "sun", datetime.now(UTC), datetime.now(UTC), 0)


@pytest.mark.parametrize("row", RTS["rows"], ids=lambda r: r["night_date"])
def test_sun_curve_crosses_horizon_at_golden_sunset(row: dict[str, object]) -> None:
    """Linear interpolation of the 1-min Sun curve through -0.8333 deg vs golden sunset."""
    sunset = utc(row["events"]["sunset"][0])  # type: ignore[index]
    start = sunset - timedelta(minutes=5)
    curve = altitude_curve(
        require_ephemeris(), CHENNAI, "sun", start, start + timedelta(minutes=10), 1
    )
    for a, b in itertools.pairwise(curve):
        if a.alt_deg >= SUN_HORIZON_DEG > b.alt_deg:
            frac = (a.alt_deg - SUN_HORIZON_DEG) / (a.alt_deg - b.alt_deg)
            crossing = a.utc + (b.utc - a.utc) * frac
            assert abs((crossing - sunset).total_seconds()) <= 1.0
            return
    pytest.fail("no crossing")


@pytest.mark.parametrize(
    ("elong", "name"),
    [
        (0, "new moon"),
        (22.4, "new moon"),
        (22.5, "waxing crescent"),
        (90, "first quarter"),
        (135, "waxing gibbous"),
        (180, "full moon"),
        (225, "waning gibbous"),
        (270, "last quarter"),
        (315, "waning crescent"),
        (337.5, "new moon"),
        (359.9, "new moon"),
    ],
)
def test_phase_name(elong: float, name: str) -> None:
    assert phase_name(elong) == name


def test_moon_phase_full_and_new_from_golden_events() -> None:
    events = load("events_2027.json")["events"]
    full = next(e for e in events if e.get("phase") == "full_moon")
    new = next(e for e in events if e.get("phase") == "new_moon")
    ph_full = moon_phase(require_ephemeris(), utc(full["utc"]))
    ph_new = moon_phase(require_ephemeris(), utc(new["utc"]))
    assert ph_full.phase_name == "full moon"
    assert ph_full.elongation_deg == pytest.approx(180.0, abs=0.01)
    assert ph_full.illumination_pct > 99.0
    assert ph_new.phase_name == "new moon"
    assert ph_new.illumination_pct < 1.0


def _curve(alts: list[float]) -> list[AltitudeSample]:
    t0 = datetime(2026, 12, 6, tzinfo=UTC)
    return [AltitudeSample(t0 + timedelta(minutes=5 * i), a, 0.0) for i, a in enumerate(alts)]


@pytest.mark.parametrize(
    ("target", "sun", "expected"),
    [
        ([5, 12, 30], [-1, -7, -20], True),  # up while astronomically dark
        ([30, 12, 5], [10, -10, -20], False),  # high only before darkness
        ([9.9, 9.9], [-30, -30], False),  # never reaches 10 deg
        ([10, 0], [-18, -18], True),  # boundaries are inclusive
        ([40, 40], [-12, -17.9], False),  # nautical twilight is not dark
    ],
)
def test_up_after_dark(target: list[float], sun: list[float], expected: bool) -> None:
    assert up_after_dark(_curve(target), _curve(sun)) is expected


def test_max_alt_while_dark() -> None:
    assert max_alt_while_dark(_curve([5, 12, 30]), _curve([-1, -19, -20])) == 30
    assert max_alt_while_dark(_curve([5, 12]), _curve([-1, -10])) is None  # no darkness
