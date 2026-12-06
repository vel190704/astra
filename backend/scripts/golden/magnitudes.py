"""planet_magnitudes.json: apparent visual magnitude (Horizons quantity 9, APmag), geocentric.

Queried for the planet CENTRES (199, 299, 499-899): Horizons gives no magnitude for a
system barycentre, which is not a physical body. Our positions use barycentres for
Mars-Neptune (all DE440s has); for magnitude the geometric difference is negligible.
"""

from typing import Any

from golden.horizons import (
    GEOCENTRE,
    INSTANTS_UTC,
    PLANET_CENTRES,
    fetch_instant,
    instant_iso,
    write_golden,
)


def generate() -> None:
    rows: list[dict[str, Any]] = []
    urls: list[str] = []
    header: dict[str, str] = {}
    for target, (name, _, key) in PLANET_CENTRES.items():
        for instant in INSTANTS_UTC:
            got = fetch_instant(target, GEOCENTRE, instant, "9")
            v = got.table[0]["V"]
            if getattr(v, "mask", False):
                raise SystemExit(f"Horizons gave no APmag for {target} at {instant}")
            rows.append(
                {"body": name, "skyfield_key": key, "utc": instant_iso(instant), "v_mag": float(v)}
            )
            urls.append(got.url)
            header = header or got.header
            print(f"{name:8s} {instant}  V {rows[-1]['v_mag']:+.3f}")
    write_golden(
        "planet_magnitudes.json",
        {
            "description": "Apparent visual magnitude of the planets (centres), geocentric",
            "quantity": "Horizons quantity 9 (APmag; Mallama & Hilton 2018 for planets)",
            "skyfield_equivalent": "magnitudelib.planetary_magnitude(earth.at(t).observe(body))",
            "tolerance_mag": 0.05,
            "query": {
                "service": "JPL Horizons API",
                "location": GEOCENTRE,
                "targets": list(PLANET_CENTRES),
                "quantities": "9",
                "extra_precision": True,
                "time_scale": "UTC (Horizons 'UT', JDUT column)",
                "urls": urls,
            },
            "horizons_header": header,
            "rows": rows,
        },
    )


# Mars aspect: the 6 standard instants plus the Ap_Mag V3 test date (2003-08-28).
MARS_INSTANTS = [*INSTANTS_UTC, "2003-08-28 00:00"]


def generate_mars_aspect() -> None:
    """mars_aspect.json: Horizons quantities 14, 15, 18 for Mars (499), geocentric.

    Sub-observer and sub-solar planetodetic longitudes (IAU_MARS, west positive) and the
    geometric heliocentric J2000 ecliptic longitude at light-departure time: the inputs
    of the Mars magnitude corrections (Mallama & Hilton 2018, section 3.4).
    """
    rows: list[dict[str, Any]] = []
    urls: list[str] = []
    header: dict[str, str] = {}
    for instant in MARS_INSTANTS:
        got = fetch_instant("499", GEOCENTRE, instant, "14,15,18")
        r = got.table[0]
        rows.append(
            {
                "utc": instant_iso(instant),
                "sub_earth_lon_w_deg": float(r["PDObsLon"]),
                "sub_sun_lon_w_deg": float(r["PDSunLon"]),
                "helio_ecl_lon_deg": float(r["EclLon"]),
            }
        )
        urls.append(got.url)
        header = header or got.header
        print(instant, rows[-1])
    write_golden(
        "mars_aspect.json",
        {
            "description": "Mars sub-Earth/sub-solar west longitude and heliocentric longitude",
            "quantity": (
                "Horizons 14 and 15 (planetodetic, IAU_MARS, west longitude positive, "
                "light-time corrected) and 18 (geometric heliocentric J2000 ecliptic "
                "longitude at light-departure time)"
            ),
            "tolerance_deg": {"sub_longitude": 0.05, "helio_ecl_lon": 0.001},
            "query": {
                "service": "JPL Horizons API",
                "id": "499",
                "location": GEOCENTRE,
                "quantities": "14,15,18",
                "urls": urls,
            },
            "horizons_header": header,
            "rows": rows,
        },
    )
