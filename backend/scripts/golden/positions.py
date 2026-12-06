"""Point-sample golden files: positions, magnitudes and Moon illumination at fixed instants.

- planets_radec.json: geocentric astrometric RA/Dec (quantity 1), Sun, Moon and 7 planets.
- planets_altaz_chennai.json: topocentric apparent azimuth/elevation (quantity 4), AIRLESS,
  at ALTAZ_INSTANTS. Alt/az depends on UT1 (ADR-012), so each row is labelled by its Earth-
  orientation regime: "final" (measured UT1 in both Horizons' EOP file and our IERS file;
  never shifts beyond IERS revisions < 1 ms), "predicted" (inside both prediction windows)
  or "extrapolation" (beyond Horizons' EOP predictions; separate, looser test).
- moon_illumination.json: illuminated fraction of the Moon (quantity 10), geocentric.
"""

import re
from datetime import date
from typing import Any

from astra_science.earth_orientation import build_iers_timescale
from golden.horizons import (
    BODIES,
    CHENNAI,
    GEOCENTRE,
    INSTANTS_UTC,
    fetch_instant,
    instant_iso,
    write_golden,
)


def _geocentric() -> tuple[list[dict[str, Any]], dict[str, str], list[str]]:
    rows: list[dict[str, Any]] = []
    urls: list[str] = []
    header: dict[str, str] = {}
    for target, (name, _, key) in BODIES.items():
        for instant in INSTANTS_UTC:
            got = fetch_instant(target, GEOCENTRE, instant, "1,10")
            r = got.table[0]
            rows.append(
                {
                    "body": name,
                    "skyfield_key": key,
                    "utc": instant_iso(instant),
                    "ra_deg": float(r["RA"]),
                    "dec_deg": float(r["DEC"]),
                    "illumination_pct": float(r["illumination"]),
                }
            )
            urls.append(got.url)
            header = header or got.header
            print(
                f"{name:8s} {instant}  RA {rows[-1]['ra_deg']:.7f}  Dec {rows[-1]['dec_deg']:+.7f}"
            )
    return rows, header, urls


# Four past dates (measured UT1), two inside both prediction windows, one beyond Horizons'.
ALTAZ_INSTANTS = [
    "2025-06-15 16:00",
    "2026-02-10 14:00",
    "2026-08-15 00:00",
    "2026-10-01 18:00",
    "2026-12-20 15:00",
    "2027-02-15 13:00",
    "2027-09-15 00:00",
]
TOLERANCE_ARCSEC = {"final": 1.0, "predicted": 1.0, "extrapolation": 5.0}


def _eop_windows(header: dict[str, str]) -> dict[str, str]:
    """Horizons' EOP file name, e.g. eop.261204.p270302 = issued 2026-12-04, predicts to
    2027-03-02; plus our IERS file's measured/predicted ends."""
    m = re.fullmatch(r"eop\.(\d{6})\.p(\d{6}).*", header["EOP file"])
    if m is None:
        raise SystemExit(f"Cannot parse Horizons EOP file {header['EOP file']!r}")
    as_date = lambda s: date(2000 + int(s[:2]), int(s[2:4]), int(s[4:]))  # noqa: E731
    _, ours = build_iers_timescale()
    return {
        "horizons_eop_file": header["EOP file"],
        "horizons_eop_issued": as_date(m.group(1)).isoformat(),
        "horizons_eop_predicted_until": as_date(m.group(2)).isoformat(),
        "astra_iers_source": ours.source,
        "astra_iers_measured_until": ours.measured_until.isoformat(),
        "astra_iers_predicted_until": ours.predicted_until.isoformat(),
    }


def _regime(day: str, w: dict[str, str]) -> str:
    if day <= w["astra_iers_measured_until"]:
        return "final"
    if day <= min(w["horizons_eop_predicted_until"], w["astra_iers_predicted_until"]):
        return "predicted"
    return "extrapolation"


def _topocentric() -> tuple[list[dict[str, Any]], dict[str, str], list[str]]:
    rows: list[dict[str, Any]] = []
    urls: list[str] = []
    header: dict[str, str] = {}
    for target, (name, _, key) in BODIES.items():
        for instant in ALTAZ_INSTANTS:
            got = fetch_instant(target, CHENNAI, instant, "4")
            r = got.table[0]
            rows.append(
                {
                    "body": name,
                    "skyfield_key": key,
                    "utc": instant_iso(instant),
                    "az_deg": float(r["AZ"]),
                    "alt_deg": float(r["EL"]),
                }
            )
            urls.append(got.url)
            header = header or got.header
            print(
                f"{name:8s} {instant}  Az {rows[-1]['az_deg']:.6f}  Alt {rows[-1]['alt_deg']:+.6f}"
            )
    return rows, header, urls


def generate() -> None:
    geo, geo_header, geo_urls = _geocentric()
    query = {
        "service": "JPL Horizons API",
        "location": GEOCENTRE,
        "quantities": "1,10",
        "extra_precision": True,
        "epochs": "one {start, stop=start+1m, step=1m} range per instant; first row used",
        "time_scale": "UTC (Horizons 'UT', JDUT column)",
        "urls": geo_urls,
    }
    write_golden(
        "planets_radec.json",
        {
            "description": "Geocentric astrometric RA/Dec (ICRF), Sun, Moon and 7 planets",
            "quantity": (
                "Horizons quantity 1: astrometric RA/Dec w.r.t. the geocentre in the ICRF, "
                "down-leg light-time only; no aberration, deflection or refraction"
            ),
            "skyfield_equivalent": "earth.at(t).observe(body).radec()",
            "tolerance_arcsec": 0.01,
            "query": query,
            "horizons_header": geo_header,
            "rows": [
                {k: r[k] for k in ("body", "skyfield_key", "utc", "ra_deg", "dec_deg")} for r in geo
            ],
        },
    )
    write_golden(
        "moon_illumination.json",
        {
            "description": "Illuminated fraction of the Moon's disc, geocentric",
            "quantity": "Horizons quantity 10 (Illu%), observer = geocentre",
            "skyfield_equivalent": "skyfield.almanac.fraction_illuminated(eph, 'moon', t) * 100",
            "tolerance_pct_points": 0.5,
            "query": query,
            "horizons_header": geo_header,
            "rows": [
                {k: r[k] for k in ("utc", "illumination_pct")} for r in geo if r["body"] == "moon"
            ],
        },
    )

    topo, topo_header, topo_urls = _topocentric()
    windows = _eop_windows(topo_header)
    for row in topo:
        row["eop_regime"] = _regime(row["utc"][:10], windows)
    write_golden(
        "planets_altaz_chennai.json",
        {
            "description": "Topocentric apparent azimuth/elevation from Chennai, no refraction",
            "quantity": (
                "Horizons quantity 4: apparent AZ/EL (light-time, deflection, aberration; "
                "azimuth from north through east), AIRLESS"
            ),
            "site": {"lon_deg": CHENNAI["lon"], "lat_deg": CHENNAI["lat"], "elevation_m": 6.0},
            "skyfield_equivalent": "(earth + wgs84.latlon()).at(t).observe(b).apparent().altaz()",
            "tolerance_arcsec": TOLERANCE_ARCSEC,
            "earth_orientation": windows,
            "query": {
                "service": "JPL Horizons API",
                "location": "coord@399 (geodetic) " + str(CHENNAI),
                "quantities": "4",
                "extra_precision": True,
                "time_scale": "UTC (Horizons 'UT', JDUT column)",
                "urls": topo_urls,
            },
            "horizons_header": topo_header,
            "rows": topo,
        },
    )


# Instants where lunar parallax changes the illuminated fraction most: quarter Moon near the
# Chennai horizon (|topo - geo| ~0.86 pp), plus a thin crescent with the Moon 50 deg below
# the horizon. Chosen by a 10-min scan of 2026-2027; the values themselves are Horizons'.
MOON_TOPO_EXTRA = [
    "2026-06-13 16:20",
    "2026-09-04 06:30",
    "2026-11-01 18:20",
    "2027-04-14 07:00",
    "2027-10-22 18:30",
]


def generate_moon_topo() -> None:
    """moon_illumination_chennai.json: Horizons quantity 10 seen from the Chennai site and
    from the geocentre at the same instants (so the parallax effect itself is tested)."""
    rows: list[dict[str, Any]] = []
    urls: list[str] = []
    header: dict[str, str] = {}
    for instant in [*INSTANTS_UTC, *MOON_TOPO_EXTRA]:
        topo = fetch_instant("301", CHENNAI, instant, "10")
        geo = fetch_instant("301", GEOCENTRE, instant, "10")
        rows.append(
            {
                "utc": instant_iso(instant),
                "topocentric_pct": float(topo.table[0]["illumination"]),
                "geocentric_pct": float(geo.table[0]["illumination"]),
            }
        )
        urls += [topo.url, geo.url]
        header = header or topo.header
        print(instant, rows[-1])
    write_golden(
        "moon_illumination_chennai.json",
        {
            "description": "Moon illuminated fraction from the Chennai site and the geocentre",
            "quantity": "Horizons quantity 10 (Illu%), observer = Chennai site and 500",
            "site": {"lon_deg": CHENNAI["lon"], "lat_deg": CHENNAI["lat"], "elevation_m": 6.0},
            "tolerance_pct_points": {"topocentric": 0.1, "geocentric": 0.5},
            "query": {"service": "JPL Horizons API", "quantities": "10", "urls": urls},
            "horizons_header": header,
            "rows": rows,
        },
    )
