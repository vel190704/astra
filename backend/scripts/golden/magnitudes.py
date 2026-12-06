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
