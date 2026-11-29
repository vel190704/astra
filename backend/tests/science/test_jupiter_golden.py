"""Golden-file test: Jupiter geocentric astrometric RA/Dec vs JPL Horizons, <= 0.01 arcsec.

Which Skyfield quantity matches Horizons' "astrometric RA/Dec", and why
----------------------------------------------------------------------
Horizons observer quantity 1 is defined (in its own output footer) as "Astrometric right
ascension and declination of the target center with respect to the observing site ... in the
reference frame of the planetary ephemeris (ICRF). Compensated for down-leg light-time delay
aberration." So: ICRF axes, the target where it was when the light left it, and nothing else.
No stellar aberration, no gravitational light deflection, no precession/nutation.

Skyfield's ``earth.at(t).observe(target)`` does exactly that light-time iteration and returns
an ``Astrometric`` position. ``.apparent()`` is the next step, adding deflection and
aberration (about 20 arcsec), so we stop before it. ``.radec()`` with no ``epoch`` returns
ICRS coordinates. Site 500 is the geocentre, matching Skyfield's ``earth``.

Remaining differences: Horizons uses DE441 and we use DE440s; observed agreement is about
1 microarcsecond (the precision of Horizons' printed digits). Both use the Jupiter
barycentre (target 5; the planet centre, 599, is 6-47 mas away on these dates, see
docs/science/sources.md). Both convert UTC to TT with the same leap-second count
(TAI-UTC = 37 s); geocentric astrometric RA/Dec does not depend on UT1 or Delta-T.

Why 0.01 arcsec: a TT/UTC confusion (69.184 s) moves Jupiter 0.25-0.63 arcsec on these dates,
which a 1 arcsec tolerance would miss. ``test_tolerance_catches_tt_utc_mixup`` proves the
tolerance bites.
"""

import json
import math
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from astra_science.ephemeris import geocentric_astrometric_radec
from tests.ephemeris_required import require_ephemeris

GOLDEN = json.loads((Path(__file__).parent / "golden/jupiter_radec.json").read_text())
TOLERANCE_ARCSEC: float = GOLDEN["tolerance_arcsec"]


def angular_separation_arcsec(ra1: float, dec1: float, ra2: float, dec2: float) -> float:
    """Great-circle separation (Vincenty formula, stable at small angles), degrees in."""
    ra1, dec1, ra2, dec2 = map(math.radians, (ra1, dec1, ra2, dec2))
    dra = ra2 - ra1
    num = math.hypot(
        math.cos(dec2) * math.sin(dra),
        math.cos(dec1) * math.sin(dec2) - math.sin(dec1) * math.cos(dec2) * math.cos(dra),
    )
    den = math.sin(dec1) * math.sin(dec2) + math.cos(dec1) * math.cos(dec2) * math.cos(dra)
    return math.degrees(math.atan2(num, den)) * 3600.0


def test_separation_helper() -> None:
    assert angular_separation_arcsec(10, 0, 10, 1 / 3600) == pytest.approx(1.0, rel=1e-9)
    assert angular_separation_arcsec(0, 60, 1 / 3600, 60) == pytest.approx(0.5, rel=1e-6)


def test_golden_file_is_well_formed() -> None:
    assert GOLDEN["query"]["id"] == "5"
    assert GOLDEN["query"]["location"] == "500"
    assert GOLDEN["horizons_header"]["Target body name"].startswith("Jupiter Barycenter (5)")
    assert len(GOLDEN["rows"]) == 6


@pytest.mark.parametrize("row", GOLDEN["rows"], ids=lambda r: r["utc"])
def test_jupiter_matches_horizons(row: dict[str, Any]) -> None:
    eph = require_ephemeris()
    when = datetime.fromisoformat(row["utc"])
    pos = geocentric_astrometric_radec(eph, "jupiter barycenter", when)
    sep = angular_separation_arcsec(pos.ra_deg, pos.dec_deg, row["ra_deg"], row["dec_deg"])
    assert sep <= TOLERANCE_ARCSEC, f"{row['utc']}: {sep:.4f} arcsec"


TT_MINUS_UTC = timedelta(seconds=69.184)  # 32.184 s (TT - TAI) + 37 s (TAI - UTC since 2017)


@pytest.mark.parametrize("row", GOLDEN["rows"], ids=lambda r: r["utc"])
def test_tolerance_catches_tt_utc_mixup(row: dict[str, Any]) -> None:
    """Negative control: reading the instant as TT instead of UTC must FAIL the comparison."""
    eph = require_ephemeris()
    when = datetime.fromisoformat(row["utc"]) + TT_MINUS_UTC
    pos = geocentric_astrometric_radec(eph, "jupiter barycenter", when)
    sep = angular_separation_arcsec(pos.ra_deg, pos.dec_deg, row["ra_deg"], row["dec_deg"])
    assert sep > TOLERANCE_ARCSEC, f"{row['utc']}: a 69 s shift gave only {sep:.4f} arcsec"


def test_naive_datetime_rejected() -> None:
    eph = require_ephemeris()
    with pytest.raises(ValueError, match="timezone-aware"):
        geocentric_astrometric_radec(eph, "jupiter barycenter", datetime(2026, 1, 15))
