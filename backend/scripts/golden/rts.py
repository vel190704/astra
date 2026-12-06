"""sun_moon_rts_twilight_chennai.json: rise/set and twilight crossings for 6 nights at Chennai.

Method: Horizons topocentric AIRLESS elevation (quantity 4; plus quantity 13, angular
diameter, for the Moon) sampled every minute across one "night" window, then each threshold
crossing is located with a cubic through the 4 surrounding samples (~0.1 s precision).

The night of date D runs from local mean solar noon on D to the next mean noon
(mean noon = 12:00 UTC - lon/15 h), the same rule as ``astra_science.timescales``.

Thresholds (USNO conventions, https://aa.usno.navy.mil/faq/RST_defs):
- Sun rise/set: centre at -0.8333 deg (16' semi-diameter + 34' refraction).
- Civil / nautical / astronomical twilight: centre at -6 / -12 / -18 deg.
- Moon rise/set: upper limb at -34' (topocentric, so parallax is included), i.e.
  centre elevation + semi-diameter (= quantity 13 / 2) = -0.5667 deg.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from golden.horizons import CHENNAI, crossings, fetch, iso_utc, write_golden

NIGHT_DATES = ["2026-01-15", "2026-04-15", "2026-08-15", "2026-11-15", "2027-03-15", "2027-09-15"]
SUN_LEVELS = {
    "sun": -50.0 / 60.0,
    "civil": -6.0,
    "nautical": -12.0,
    "astronomical": -18.0,
}
MOON_UPPER_LIMB_DEG = -34.0 / 60.0


def mean_noon_utc(date: str, lon_deg: float) -> datetime:
    d = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=UTC)
    return d + timedelta(hours=12) - timedelta(hours=lon_deg / 15.0)


def _fmt(t: datetime) -> str:
    return t.strftime("%Y-%m-%d %H:%M")


def _night(date: str) -> tuple[dict[str, Any], list[str]]:
    start = mean_noon_utc(date, CHENNAI["lon"])
    end = start + timedelta(days=1)
    lo = start.replace(second=0, microsecond=0) - timedelta(minutes=2)
    hi = end.replace(second=0, microsecond=0) + timedelta(minutes=3)
    jd0 = (start - datetime(2000, 1, 1, 12, tzinfo=UTC)).total_seconds() / 86400 + 2451545.0
    jd1 = jd0 + 1.0

    def inside(xs: list[tuple[float, int]], direction: int) -> list[str]:
        return [iso_utc(j) for j, d in xs if d == direction and jd0 <= j < jd1]

    sun = fetch("10", CHENNAI, _fmt(lo), _fmt(hi), "1m", "4")
    moon = fetch("301", CHENNAI, _fmt(lo), _fmt(hi), "1m", "4,13")
    events: dict[str, list[str]] = {}
    sun_el = sun.col("EL")
    for name, level in SUN_LEVELS.items():
        xs = crossings(sun.jd_utc(), sun_el, level)
        rise, sett = ("sunrise", "sunset") if name == "sun" else (f"{name}_dawn", f"{name}_dusk")
        events[rise] = inside(xs, +1)
        events[sett] = inside(xs, -1)
    upper_limb = moon.col("EL") + moon.col("ang_width") / 2.0 / 3600.0
    mx = crossings(moon.jd_utc(), upper_limb, MOON_UPPER_LIMB_DEG)
    events["moonrise"] = inside(mx, +1)
    events["moonset"] = inside(mx, -1)
    print(date, {k: v for k, v in events.items()})
    row = {
        "night_date": date,
        "window_start_utc": iso_utc(jd0),
        "window_end_utc": iso_utc(jd1),
        "events": events,
    }
    return row, [sun.url, moon.url]


def generate() -> None:
    rows, urls = [], []
    for date in NIGHT_DATES:
        row, u = _night(date)
        rows.append(row)
        urls.extend(u)
    write_golden(
        "sun_moon_rts_twilight_chennai.json",
        {
            "description": "Sun/Moon rise and set and twilight at Chennai, 6 nights",
            "method": __doc__,
            "site": {"lon_deg": CHENNAI["lon"], "lat_deg": CHENNAI["lat"], "elevation_m": 6.0},
            "thresholds_deg": {**SUN_LEVELS, "moon_upper_limb": MOON_UPPER_LIMB_DEG},
            "tolerance_s": 60.0,
            "query": {
                "service": "JPL Horizons API",
                "quantities": "4 (Sun), 4,13 (Moon)",
                "step": "1m",
                "refraction": "AIRLESS",
                "urls": urls,
            },
            "rows": rows,
        },
    )
