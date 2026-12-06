"""Shared JPL Horizons access and interpolation for the golden-file generators.

Network-only, used by ``scripts/make_golden.py``; never imported by the app or tests.

Every query asks for UT times ("JDUT"), extra precision, and AIRLESS (no refraction)
quantities, and the parsed header is checked before any value is used. Values between
Horizons' tabulated steps come from local polynomial interpolation (4 points for crossings,
5 for extrema), whose error at the step sizes used is far below each test's tolerance.
"""

import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np
from astropy.time import Time
from astroquery.jplhorizons import Horizons

GOLDEN_DIR = Path(__file__).resolve().parents[2] / "tests/science/golden"
GEOCENTRE = "500"
# Horizons topocentric site: east longitude (deg), geodetic latitude (deg), height (km).
CHENNAI: dict[str, float] = {"lon": 80.2707, "lat": 13.0827, "elevation": 0.006}
INSTANTS_UTC = [
    "2026-01-15 00:00",
    "2026-04-15 00:00",
    "2026-08-15 00:00",
    "2026-11-15 00:00",
    "2027-03-15 00:00",
    "2027-09-15 00:00",
]
# Horizons id -> (display name, Horizons target-name prefix, Skyfield DE440s key).
# Mars-Neptune are system barycentres because DE440s holds nothing else (docs/science/sources.md).
BODIES: dict[str, tuple[str, str, str]] = {
    "10": ("sun", "Sun (10)", "sun"),
    "301": ("moon", "Moon (301)", "moon"),
    "199": ("mercury", "Mercury (199)", "mercury"),
    "299": ("venus", "Venus (299)", "venus"),
    "4": ("mars", "Mars Barycenter (4)", "mars barycenter"),
    "5": ("jupiter", "Jupiter Barycenter (5)", "jupiter barycenter"),
    "6": ("saturn", "Saturn Barycenter (6)", "saturn barycenter"),
    "7": ("uranus", "Uranus Barycenter (7)", "uranus barycenter"),
    "8": ("neptune", "Neptune Barycenter (8)", "neptune barycenter"),
}
PLANET_IDS = ["199", "299", "4", "5", "6", "7", "8"]
# Planet centres, for quantities a barycentre has none of (e.g. APmag, quantity 9).
PLANET_CENTRES: dict[str, tuple[str, str, str]] = {
    "199": BODIES["199"],
    "299": BODIES["299"],
    "499": ("mars", "Mars (499)", "mars barycenter"),
    "599": ("jupiter", "Jupiter (599)", "jupiter barycenter"),
    "699": ("saturn", "Saturn (699)", "saturn barycenter"),
    "799": ("uranus", "Uranus (799)", "uranus barycenter"),
    "899": ("neptune", "Neptune (899)", "neptune barycenter"),
}
HEADER_KEYS = (
    "Target body name",
    "Center body name",
    "Center geodetic",
    "Center-site name",
    "Start time",
    "Step-size",
    "EOP file",
    "Atmos refraction",
)


@dataclass(frozen=True)
class Fetched:
    table: Any  # astropy.table.Table as parsed by astroquery
    header: dict[str, str]
    url: str

    def jd_utc(self) -> np.ndarray:
        return np.asarray(self.table["datetime_jd"], dtype=float)

    def col(self, name: str) -> np.ndarray:
        return np.asarray(self.table[name], dtype=float)


def _header(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text[: text.find("$$SOE")].splitlines():
        key, sep, value = line.partition(":")
        if sep and key.strip() in HEADER_KEYS:
            out[key.strip()] = " ".join(value.split())
    return out


def fetch(
    target: str,
    location: str | dict[str, float],
    start: str,
    stop: str,
    step: str,
    quantities: str,
) -> Fetched:
    """One Horizons observer-table query, with header checks. Times are UT calendar strings."""
    query = Horizons(
        id=target,
        id_type=None,
        location=location,
        epochs={"start": start, "stop": stop, "step": step},
    )
    # cache=False: astroquery caches on disk by default; golden values must be live.
    response = query.ephemerides_async(
        quantities=quantities, extra_precision=True, refraction=False, cache=False
    )
    text = response.text
    header = _header(text)
    if not header.get("Start time", "").endswith(" UT") or "JDUT" not in text:
        raise SystemExit(f"Horizons did not label {start!r} as UT; refusing to write.")
    expected = {**BODIES, **PLANET_CENTRES}[target][1]
    if not header.get("Target body name", "").startswith(expected):
        raise SystemExit(f"Unexpected target {header.get('Target body name')!r} for {target}")
    if not header.get("Atmos refraction", "").startswith("NO (AIRLESS)"):
        raise SystemExit(f"Refraction not off: {header.get('Atmos refraction')!r}")
    table = query._parse_result(response)  # astroquery's own parser for the same response
    return Fetched(table=table, header=header, url=response.url)


def fetch_instant(target: str, location: str | dict[str, float], instant: str, q: str) -> Fetched:
    """A single-row query at an exact UT minute (start, start+1m; first row is used)."""
    utc = datetime.strptime(instant, "%Y-%m-%d %H:%M").replace(tzinfo=UTC)
    stop = (utc + timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M")
    got = fetch(target, location, instant, stop, "1m", q)
    if not str(got.table["datetime_str"][0]).startswith(utc.strftime("%Y-%b-%d %H:%M")):
        raise SystemExit(f"Unexpected first row {got.table['datetime_str'][0]!r} for {instant!r}")
    return got


def iso_utc(jd_utc: float) -> str:
    """Julian date (UTC) to ISO-8601 with Z, millisecond precision."""
    t = Time(jd_utc, format="jd", scale="utc")
    return str(t.isot) + "Z"


def instant_iso(instant: str) -> str:
    utc = datetime.strptime(instant, "%Y-%m-%d %H:%M").replace(tzinfo=UTC)
    return utc.isoformat().replace("+00:00", "Z")


def crossings(jd: np.ndarray, y: np.ndarray, level: float) -> list[tuple[float, int]]:
    """Times where ``y`` crosses ``level``: a cubic through the 4 surrounding samples.

    Returns (jd, direction), direction +1 for rising through ``level`` and -1 for falling.
    """
    out: list[tuple[float, int]] = []
    d = y - level
    for i in np.nonzero(np.sign(d[:-1]) * np.sign(d[1:]) < 0)[0]:
        lo, hi = max(i - 1, 0), min(i + 3, len(jd))
        x0 = jd[i]
        coeffs = np.polyfit(jd[lo:hi] - x0, d[lo:hi], hi - lo - 1)
        h = jd[i + 1] - x0
        roots = [r.real for r in np.roots(coeffs) if abs(r.imag) < 1e-12 and 0 <= r.real <= h]
        if len(roots) != 1:
            raise SystemExit(f"Ambiguous crossing near JD {x0}")
        out.append((x0 + roots[0], 1 if d[i + 1] > d[i] else -1))
    return out


def extrema(jd: np.ndarray, y: np.ndarray, kind: str) -> list[tuple[float, float]]:
    """Local maxima (kind='max') or minima ('min') refined with a quartic through 5 samples.

    Returns (jd, value) per interior extremum.
    """
    sign = 1.0 if kind == "max" else -1.0
    s = sign * y
    out: list[tuple[float, float]] = []
    for i in range(2, len(y) - 2):
        if s[i] >= s[i - 1] and s[i] > s[i + 1]:
            x0 = jd[i]
            coeffs = np.polyfit(jd[i - 2 : i + 3] - x0, y[i - 2 : i + 3], 4)
            dcoeffs = np.polyder(coeffs)
            h0, h1 = jd[i - 1] - x0, jd[i + 1] - x0
            roots = [
                r.real for r in np.roots(dcoeffs) if abs(r.imag) < 1e-12 and h0 <= r.real <= h1
            ]
            if not roots:
                raise SystemExit(f"No extremum root near JD {x0}")
            best = max(roots, key=lambda r: sign * np.polyval(coeffs, r))
            out.append((x0 + best, float(np.polyval(coeffs, best))))
    return out


def write_golden(name: str, payload: dict[str, Any]) -> Path:
    payload = {
        "generated_by": "backend/scripts/make_golden.py",
        "retrieved_at_utc": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "software": {
            "astroquery": version("astroquery"),
            "astropy": version("astropy"),
            "astropy-iers-data": version("astropy-iers-data"),
        },
        "data_class": "catalogue",
        **payload,
    }
    path = GOLDEN_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n")
    print(f"Wrote {path}")
    return path
