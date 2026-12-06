"""Time scales, twilight definitions and the observing-night window.

All instants enter and leave as timezone-aware UTC ``datetime``s (ADR-004). Inside, Skyfield
converts UTC to TT with its bundled leap-second table and to TDB with the Fairhead &
Bretagnon series; UT1 (for Earth rotation) uses Skyfield's bundled Delta-T table.

References:
    IERS Conventions (2010), IERS Technical Note 36, ch. 10 (TT, TDB, UTC).
    Urban, S. E. & Seidelmann, P. K. (eds.) (2013), Explanatory Supplement to the
    Astronomical Almanac, 3rd ed., ch. 3 (time scales) and ch. 9 (twilight).
    Rhodes, B., Skyfield documentation, "Dates and Time".
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any

# Solar altitude (deg, of the Sun's centre, geometric, no refraction) at which each twilight
# begins in the morning and ends in the evening (Explanatory Supplement, 3rd ed., 9.4).
TWILIGHT_DEG: dict[str, float] = {"civil": -6.0, "nautical": -12.0, "astronomical": -18.0}


def _require_aware(when: datetime) -> datetime:
    if when.tzinfo is None:
        raise ValueError("datetime must be timezone-aware (UTC)")
    return when.astimezone(UTC)


def to_skyfield_time(ts: Any, when_utc: datetime) -> Any:
    """Convert an aware datetime to a Skyfield ``Time`` (leap seconds from Skyfield's table).

    Args:
        ts: a Skyfield ``Timescale`` (``Ephemeris.timescale``).
        when_utc: timezone-aware datetime; any zone is converted to UTC first.
    """
    return ts.from_datetime(_require_aware(when_utc))


def tt_jd(ts: Any, when_utc: datetime) -> float:
    """Terrestrial Time Julian date: TT = UTC + (TAI - UTC) + 32.184 s (IERS TN36, 10.1)."""
    return float(to_skyfield_time(ts, when_utc).tt)


def tdb_jd(ts: Any, when_utc: datetime) -> float:
    """Barycentric Dynamical Time Julian date. TDB - TT is periodic, below 1.7 ms
    (Fairhead & Bretagnon 1990 series as implemented in Skyfield)."""
    return float(to_skyfield_time(ts, when_utc).tdb)


def mean_noon_utc(lon_deg: float, day: date) -> datetime:
    """Local mean solar noon on ``day``: 12:00 UTC minus east longitude / 15 deg per hour.

    Uses mean, not apparent, solar time (ignores the equation of time, up to ~16 min), which
    is fine for its only purpose: a boundary between observing nights that never falls near
    sunset or sunrise.
    """
    midnight = datetime(day.year, day.month, day.day, tzinfo=UTC)
    return midnight + timedelta(hours=12.0 - lon_deg / 15.0)


def night_window(lon_deg: float, night_date: date) -> tuple[datetime, datetime]:
    """The observing night of ``night_date``: [mean noon on that date, next mean noon).

    ``night_date`` is the local calendar date of the evening. Defining the night by
    longitude alone keeps the science free of time zones (ADR-004); the result is the
    same 24 h window for any civil zone near the site's mean solar time.
    """
    start = mean_noon_utc(lon_deg, night_date)
    return start, start + timedelta(days=1)


def night_window_containing(
    lon_deg: float, when_utc: datetime
) -> tuple[date, tuple[datetime, datetime]]:
    """The night (its date and window) whose mean-noon-to-mean-noon span contains ``when``."""
    when = _require_aware(when_utc)
    local_mean = when + timedelta(hours=lon_deg / 15.0)
    shifted = local_mean - timedelta(hours=12)  # mean noon becomes mean midnight
    night_date = shifted.date()
    return night_date, night_window(lon_deg, night_date)
