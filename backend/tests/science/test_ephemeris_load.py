"""Loading DE440s: present file loads offline; absent file raises, never downloads."""

from pathlib import Path

import pytest
from astropy.time import Time

from astra_science.ephemeris import EphemerisNotFoundError, load_ephemeris
from tests.ephemeris_required import require_ephemeris


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(EphemerisNotFoundError, match="make fetch-data"):
        load_ephemeris(tmp_path)
    assert list(tmp_path.iterdir()) == []  # nothing was downloaded


def test_loads_de440s_with_expected_bodies() -> None:
    eph = require_ephemeris()
    assert eph.file_name == "de440s.bsp"
    assert eph.name == "DE440s"
    for body in ("sun", "moon", "earth", "jupiter barycenter"):
        assert body in eph.kernel


def test_utc_to_tt_matches_astropy() -> None:
    """Cross-engine: Skyfield's builtin timescale vs Astropy for UTC -> TT (JD).

    Tolerance 1e-9 d (~0.1 ms). Both use bundled leap-second tables; a mismatch means one
    of them has a stale or different table (TT - UTC is 69.184 s while TAI - UTC = 37 s).
    """
    eph = require_ephemeris()
    for ymdhms in ((2026, 11, 29, 0, 0, 0), (2027, 6, 30, 12, 0, 0)):
        sky_tt_jd = eph.timescale.utc(*ymdhms).tt  # Skyfield's own UTC -> TT
        iso = "{:04d}-{:02d}-{:02d}T{:02d}:{:02d}:{:02d}".format(*ymdhms)
        astropy_tt_jd = Time(iso, scale="utc").tt.jd
        assert abs(sky_tt_jd - astropy_tt_jd) < 1e-9
