"""Fetch golden reference values from JPL Horizons (network) and write them to JSON.

Usage:  make golden                    (all files; then REVIEW THE DIFF before committing)
        uv run python scripts/make_golden.py --only rts events

Generators (each writes JSON under tests/science/golden/):
  jupiter    jupiter_radec.json (M1; documented below)
  positions  planets_radec, planets_altaz_chennai, moon_illumination
  magnitudes planet_magnitudes
  mars_aspect mars_aspect
  moon_topo  moon_illumination_chennai
  rts        sun_moon_rts_twilight_chennai
  events     events_2027
The M2 generators live in scripts/golden/ and share golden/horizons.py.

jupiter_radec.json: geocentric astrometric RA/Dec of the Jupiter
system barycentre at 6 fixed UTC instants in 2026-2027.

Choices, and why:
- Target "5" (Jupiter Barycenter), not "599" (Jupiter centre): DE440s only contains the
  barycentre, so this compares like with like.
- Location "500" = geocentre.
- Quantity 1 = astrometric RA/Dec, ICRF, light-time corrected, no aberration/deflection.
- Each instant is requested as a calendar-string range, which Horizons interprets as UT
  (UTC after 1962). The script checks that Horizons labels it "UT" and "JDUT" before writing,
  because a TDB/UTC mix-up (69 s) would shift Jupiter by up to ~0.5 arcsec.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from astroquery.jplhorizons import Horizons

sys.path.insert(0, str(Path(__file__).resolve().parent))
from golden import events, magnitudes, positions, rts

OUT = Path(__file__).resolve().parents[1] / "tests/science/golden/jupiter_radec.json"
TARGET_ID = "5"
LOCATION = "500"
QUANTITIES = "1"
INSTANTS_UTC = [
    "2026-01-15 00:00",
    "2026-04-15 00:00",
    "2026-08-15 00:00",
    "2026-11-15 00:00",
    "2027-03-15 00:00",
    "2027-09-15 00:00",
]
HEADER_KEYS = (
    "Target body name",
    "Center body name",
    "Center-site name",
    "Start time",
    "EOP file",
    "Atmos refraction",
)


def _header(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text[: text.find("$$SOE")].splitlines():
        key, sep, value = line.partition(":")
        if sep and key.strip() in HEADER_KEYS:
            out[key.strip()] = " ".join(value.split())
    return out


def fetch_one(instant: str) -> tuple[dict[str, object], dict[str, str], str]:
    query = Horizons(
        id=TARGET_ID,
        id_type=None,
        location=LOCATION,
        epochs={"start": instant, "stop": f"{instant[:-2]}01", "step": "1m"},
    )
    # cache=False: astroquery caches responses on disk by default; golden values must be live.
    response = query.ephemerides_async(quantities=QUANTITIES, extra_precision=True, cache=False)
    text = response.text
    header = _header(text)
    if not header.get("Start time", "").endswith(" UT") or "JDUT" not in text:
        raise SystemExit(f"Horizons did not label {instant!r} as UT; refusing to write.")
    if not header.get("Target body name", "").startswith("Jupiter Barycenter (5)"):
        raise SystemExit(f"Unexpected target: {header.get('Target body name')!r}")

    # Parse the first data row from the same response whose header was just checked.
    # CSV columns: date (UT), JDUT, solar/lunar presence flags, RA (ICRF), DEC (ICRF).
    first = text[text.index("$$SOE") + 5 :].strip().splitlines()[0]
    fields = [f.strip() for f in first.split(",")]
    utc = datetime.strptime(instant, "%Y-%m-%d %H:%M").replace(tzinfo=UTC)
    if fields[0] != utc.strftime("%Y-%b-%d %H:%M"):
        raise SystemExit(f"Unexpected first row {fields[0]!r} for {instant!r}")
    return (
        {
            "utc": utc.isoformat().replace("+00:00", "Z"),
            "jd_utc": float(fields[1]),
            "ra_deg": float(fields[4]),
            "dec_deg": float(fields[5]),
        },
        header,
        response.url,
    )


def generate_jupiter() -> None:
    rows, headers, urls = [], [], []
    for instant in INSTANTS_UTC:
        row, header, url = fetch_one(instant)
        rows.append(row)
        headers.append(header)
        urls.append(url)
        print(f"{row['utc']}  RA {row['ra_deg']:.9f}  Dec {row['dec_deg']:+.9f}")

    golden = {
        "description": "Geocentric astrometric RA/Dec (ICRF) of the Jupiter system barycentre",
        "data_class": "catalogue",
        "generated_by": "backend/scripts/make_golden.py",
        "retrieved_at_utc": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "software": {
            "astroquery": version("astroquery"),
            "astropy-iers-data": version("astropy-iers-data"),
        },
        "query": {
            "service": "JPL Horizons API",
            "id": TARGET_ID,
            "id_type": None,
            "location": LOCATION,
            "quantities": QUANTITIES,
            "extra_precision": True,
            "epochs": "one {start, stop=start+1m, step=1m} range per instant; first row used",
            "time_scale": "UTC (Horizons 'UT', JDUT column)",
            "urls": urls,
        },
        "horizons_header": headers[0],
        "quantity": (
            "Astrometric RA/Dec w.r.t. the geocentre in the ICRF, compensated for down-leg "
            "light-time; no aberration, no light deflection, no refraction"
        ),
        "skyfield_equivalent": "earth.at(t).observe(eph['jupiter barycenter']).radec()",
        "tolerance_arcsec": 0.01,
        "rows": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(golden, indent=2) + "\n")
    print(f"Wrote {OUT}.")


GENERATORS = {
    "jupiter": generate_jupiter,
    "positions": positions.generate,
    "magnitudes": magnitudes.generate,
    "mars_aspect": magnitudes.generate_mars_aspect,
    "moon_topo": positions.generate_moon_topo,
    "rts": rts.generate,
    "events": events.generate,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", nargs="+", choices=sorted(GENERATORS), default=list(GENERATORS))
    for name in parser.parse_args().only:
        GENERATORS[name]()
    print("Review the diff before committing: git diff backend/tests/science/golden/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
