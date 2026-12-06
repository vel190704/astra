"""Earth orientation (UT1-UTC and polar motion) from IERS data, offline (ADR-012).

Topocentric positions depend on Earth's rotation angle, i.e. on UT1. Skyfield's built-in
Delta-T table is frozen at its release and drifted 0.18 s from IERS by late 2026 (about
2.7 arcsec on the sky). We therefore build the Skyfield timescale from the IERS Rapid
Service file ``finals2000A.all`` shipped in the ``astropy-iers-data`` package, and also
install its polar-motion table (x_p, y_p, up to ~0.5 arcsec).

Each row of the file carries a flag for its UT1-UTC value: ``I`` (IERS measured value) or
``P`` (predicted, about one year ahead). Beyond the last row Skyfield falls back to its
long-term Delta-T model. :meth:`EarthOrientation.ut1_source` reports which regime applies.
Measured (``I``) values are later revised by the IERS by well under 1 ms (< 0.015 arcsec).

References:
    IERS Conventions (2010), IERS Technical Note 36, ch. 5 and 10.
    IERS Rapid Service/Prediction Centre, readme for finals2000A (column layout).
    Rhodes, B., Skyfield documentation, "Dates and Time: UT1 and downloading IERS data".
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from importlib.metadata import version
from pathlib import Path
from typing import Any, Literal

import astropy_iers_data
from skyfield.data import iers as _sf_iers
from skyfield.timelib import Timescale

Ut1Source = Literal["iers-final", "iers-predicted", "skyfield-extrapolated"]
FINALS_FILENAME = "finals2000A.all"
MJD_EPOCH = date(1858, 11, 17)


def bundled_finals_path() -> Path:
    """Path of ``finals2000A.all`` inside the installed astropy-iers-data package."""
    return Path(astropy_iers_data.__file__).parent / "data" / FINALS_FILENAME


@dataclass(frozen=True)
class EarthOrientation:
    """What the timescale's UT1 and polar motion are based on."""

    source: str  # e.g. "IERS finals2000A.all (astropy-iers-data 0.2026.11.23.0.35.53)"
    package_version: str
    measured_until: date  # last day with a measured (flag I) UT1-UTC: the data's "as of" date
    predicted_until: date  # last day with any (predicted) UT1-UTC

    @property
    def iers_data_date(self) -> date:
        return self.measured_until

    def ut1_source(self, when_utc: datetime) -> Ut1Source:
        """Regime of UT1 at ``when``: IERS measured, IERS predicted, or Skyfield's model."""
        day = when_utc.astimezone(UTC).date()
        if day <= self.measured_until:
            return "iers-final"
        if day <= self.predicted_until:
            return "iers-predicted"
        return "skyfield-extrapolated"

    def age_days(self, today: date) -> int:
        return (today - self.measured_until).days


def _mjd_to_date(mjd: float) -> date:
    return MJD_EPOCH + timedelta(days=int(mjd))


def scan_finals(path: Path) -> tuple[date, date]:
    """(last measured day, last predicted day) from the UT1 flag column (col. 58, I/P)."""
    measured = predicted = None
    with path.open() as f:
        for line in f:
            if len(line) < 68 or not line[58:68].strip():
                continue
            day = _mjd_to_date(float(line[7:15]))
            flag = line[57]
            if flag == "I":
                measured = day
            elif flag == "P":
                predicted = day
    if measured is None or predicted is None:
        raise ValueError(f"{path}: no measured/predicted UT1-UTC rows found")
    return measured, predicted


def build_iers_timescale(
    path: Path | None = None, *, polar_motion: bool = True
) -> tuple[Any, EarthOrientation]:
    """Skyfield ``Timescale`` with IERS UT1-UTC, leap seconds and (by default) polar motion.

    ``polar_motion=False`` exists only for diagnostics: JPL Horizons' topocentric
    quantity 4 behaves as if polar motion were not applied (tests/science).

    Method: Skyfield's ``parse_x_y_dut1_from_finals_all`` / ``build_timescale_arrays``
    (daily UT1-UTC, interpolated; leap seconds inferred from UT1-UTC jumps) and
    ``install_polar_motion_table``. Validated against JPL Horizons topocentric alt/az
    to <= 1 arcsec and against Astropy to <= 0.05 arcsec (tests/science).
    """
    path = path or bundled_finals_path()
    with path.open("rb") as f:
        data = _sf_iers.parse_x_y_dut1_from_finals_all(f)
    daily_tt, daily_delta_t, leap_dates, leap_offsets = _sf_iers.build_timescale_arrays(
        data["utc_mjd"], data["dut1"]
    )
    ts = Timescale((daily_tt, daily_delta_t), leap_dates, leap_offsets)
    if polar_motion:
        _sf_iers.install_polar_motion_table(ts, data)
    measured, predicted = scan_finals(path)
    pkg = version("astropy-iers-data")
    info = EarthOrientation(
        source=f"IERS {FINALS_FILENAME} (astropy-iers-data {pkg})",
        package_version=pkg,
        measured_until=measured,
        predicted_until=predicted,
    )
    return ts, info
