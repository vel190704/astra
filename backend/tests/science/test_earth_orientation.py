"""Earth orientation: IERS finals2000A parsing, UT1 regimes and the Skyfield timescale (ADR-012).

The expected UT1-UTC values are read straight from rows of the bundled finals2000A.all
(column 59-68, seconds), so the test checks that the timescale reproduces the IERS file.
"""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from astra_science.earth_orientation import (
    EarthOrientation,
    build_iers_timescale,
    bundled_finals_path,
    scan_finals,
)

FINALS = bundled_finals_path()
MJD_EPOCH = date(1858, 11, 17)


def _rows(flag: str) -> list[str]:
    return [
        line
        for line in FINALS.read_text().splitlines()
        if len(line) >= 68 and line[57] == flag and line[58:68].strip()
    ]


def test_bundled_file_has_measured_and_predicted_rows() -> None:
    measured, predicted = scan_finals(FINALS)
    assert measured < predicted
    # IERS Bulletin A predicts about one year ahead of the last measurement.
    assert 300 <= (predicted - measured).days <= 400


@pytest.mark.parametrize("flag", ["I", "P"])
def test_timescale_reproduces_file_dut1(flag: str) -> None:
    ts, _ = build_iers_timescale()
    line = _rows(flag)[-1]
    day = MJD_EPOCH + timedelta(days=int(float(line[7:15])))
    t = ts.utc(day.year, day.month, day.day)
    assert float(t.dut1) == pytest.approx(float(line[58:68]), abs=1e-6)


def test_polar_motion_installed() -> None:
    ts, _ = build_iers_timescale()
    assert ts.polar_motion_table is not None


def test_scan_finals_on_excerpt(tmp_path: Path) -> None:
    excerpt = tmp_path / "finals2000A.all"
    excerpt.write_text("\n".join([_rows("I")[-1], _rows("P")[0], _rows("P")[-1]]) + "\n")
    measured, predicted = scan_finals(excerpt)
    assert measured < predicted


def test_scan_finals_rejects_empty(tmp_path: Path) -> None:
    empty = tmp_path / "finals2000A.all"
    empty.write_text("")
    with pytest.raises(ValueError, match="no measured"):
        scan_finals(empty)


def test_ut1_source_regimes() -> None:
    info = EarthOrientation(
        source="test",
        package_version="0",
        measured_until=date(2026, 11, 12),
        predicted_until=date(2027, 11, 19),
    )
    at = lambda y, m, d: datetime(y, m, d, 23, 59, tzinfo=UTC)  # noqa: E731
    assert info.ut1_source(at(2026, 11, 12)) == "iers-final"
    assert info.ut1_source(at(2026, 11, 13)) == "iers-predicted"
    assert info.ut1_source(at(2027, 11, 19)) == "iers-predicted"
    assert info.ut1_source(at(2027, 11, 20)) == "skyfield-extrapolated"
    assert info.iers_data_date == date(2026, 11, 12)
    assert info.age_days(date(2027, 2, 10)) == 90
