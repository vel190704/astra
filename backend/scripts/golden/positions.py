"""Point-sample golden files: positions, magnitudes and Moon illumination at fixed instants.

- planets_radec.json: geocentric astrometric RA/Dec (quantity 1), Sun, Moon and 7 planets.
- planets_altaz_chennai.json: topocentric apparent azimuth/elevation (quantity 4), AIRLESS.
- planet_magnitudes.json: apparent visual magnitude (quantity 9, "APmag"), geocentric.
- moon_illumination.json: illuminated fraction of the Moon (quantity 10), geocentric.
"""

from typing import Any

from golden.horizons import (
    BODIES,
    CHENNAI,
    GEOCENTRE,
    INSTANTS_UTC,
    PLANET_IDS,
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
            got = fetch_instant(target, GEOCENTRE, instant, "1,9,10")
            r = got.table[0]
            rows.append(
                {
                    "body": name,
                    "skyfield_key": key,
                    "utc": instant_iso(instant),
                    "ra_deg": float(r["RA"]),
                    "dec_deg": float(r["DEC"]),
                    "v_mag": None if hasattr(r["V"], "mask") and r["V"].mask else float(r["V"]),
                    "illumination_pct": float(r["illumination"]),
                }
            )
            urls.append(got.url)
            header = header or got.header
            print(
                f"{name:8s} {instant}  RA {rows[-1]['ra_deg']:.7f}  Dec {rows[-1]['dec_deg']:+.7f}"
            )
    return rows, header, urls


def _topocentric() -> tuple[list[dict[str, Any]], dict[str, str], list[str]]:
    rows: list[dict[str, Any]] = []
    urls: list[str] = []
    header: dict[str, str] = {}
    for target, (name, _, key) in BODIES.items():
        for instant in INSTANTS_UTC:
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
        "quantities": "1,9,10",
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
        "planet_magnitudes.json",
        {
            "description": "Apparent visual magnitude of the planets, geocentric",
            "quantity": "Horizons quantity 9 (APmag; Mallama & Hilton 2018 for planets)",
            "skyfield_equivalent": "magnitudelib.planetary_magnitude(earth.at(t).observe(body))",
            "tolerance_mag": 0.05,
            "query": query,
            "horizons_header": geo_header,
            "rows": [
                {k: r[k] for k in ("body", "skyfield_key", "utc", "v_mag")}
                for r in geo
                if r["body"] in {BODIES[i][0] for i in PLANET_IDS}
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
            "tolerance_arcsec": 5.0,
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
