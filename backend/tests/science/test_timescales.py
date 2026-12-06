"""timescales: UTC <-> TT/TDB, twilight thresholds and the night window.

References for the expected values:
- TT - UTC = 32.184 s + (TAI - UTC); TAI - UTC = 37 s since 2017-01-01 (IERS Bulletin C).
- TDB - TT is periodic, |TDB - TT| < 1.7 ms (Fairhead & Bretagnon 1990; IAU 2006 B3).
- Night window: mean solar noon = 12:00 UTC - lon/15 h, the same rule as the golden
  generator scripts/golden/rts.py, so the expected window is read from that golden file.
"""

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from astra_science.timescales import (
    TWILIGHT_DEG,
    night_window,
    night_window_containing,
    tdb_jd,
    to_skyfield_time,
    tt_jd,
)
from tests.ephemeris_required import require_ephemeris

RTS = json.loads((Path(__file__).parent / "golden/sun_moon_rts_twilight_chennai.json").read_text())
CHENNAI_LON = RTS["site"]["lon_deg"]
DAY_S = 86400.0


def test_twilight_thresholds() -> None:
    assert TWILIGHT_DEG == {"civil": -6.0, "nautical": -12.0, "astronomical": -18.0}


def test_tt_minus_utc_is_69_184_s() -> None:
    ts = require_ephemeris().timescale
    when = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    utc_jd = 2461381.0  # 2026-12-06 12:00 UTC as a UTC Julian date
    assert (tt_jd(ts, when) - utc_jd) * DAY_S == pytest.approx(69.184, abs=1e-4)


def test_tdb_minus_tt_is_below_2_ms() -> None:
    ts = require_ephemeris().timescale
    when = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    assert abs(tdb_jd(ts, when) - tt_jd(ts, when)) * DAY_S < 1.7e-3


def test_to_skyfield_time_round_trips() -> None:
    ts = require_ephemeris().timescale
    when = datetime(2026, 12, 6, 14, 30, 15, 250000, tzinfo=UTC)
    back = to_skyfield_time(ts, when).utc_datetime()
    assert abs((back - when).total_seconds()) < 1e-4


def test_naive_datetime_rejected() -> None:
    ts = require_ephemeris().timescale
    with pytest.raises(ValueError, match="timezone-aware"):
        to_skyfield_time(ts, datetime(2026, 12, 6))


@pytest.mark.parametrize("row", RTS["rows"], ids=lambda r: r["night_date"])
def test_night_window_matches_golden_generator(row: dict[str, str]) -> None:
    start, end = night_window(CHENNAI_LON, date.fromisoformat(row["night_date"]))
    expected = datetime.fromisoformat(row["window_start_utc"])
    assert abs((start - expected).total_seconds()) < 0.01
    assert end - start == timedelta(days=1)


def test_night_window_chennai_starts_06_38_55_utc() -> None:
    start, _ = night_window(80.2707, date(2026, 12, 6))
    # 80.2707 deg / 15 = 5.351380 h = 5 h 21 m 4.97 s before 12:00 UTC
    assert start == datetime(2026, 12, 6, 6, 38, 55, 32000, tzinfo=UTC)


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (datetime(2026, 12, 6, 14, 0, tzinfo=UTC), date(2026, 12, 6)),  # evening in Chennai
        (datetime(2026, 12, 6, 2, 0, tzinfo=UTC), date(2026, 12, 5)),  # before dawn
        (datetime(2026, 12, 6, 6, 38, 56, tzinfo=UTC), date(2026, 12, 6)),  # just after noon
    ],
)
def test_night_window_containing(now: datetime, expected: date) -> None:
    night_date, (start, end) = night_window_containing(80.2707, now)
    assert night_date == expected
    assert start <= now < end
