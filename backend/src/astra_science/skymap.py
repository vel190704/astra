"""Sky-map geometry: many positions to alt/az at once, GeoJSON sky coordinates, bright limb.

- :func:`altaz_many` reduces arrays of catalogue positions (ICRS at one epoch, with proper
  motion and parallax) to topocentric apparent alt/az in a single vectorised Skyfield call:
  the same chain as :func:`astra_science.coordinates.altaz` (space motion, light-time,
  deflection, aberration, IAU 2006/2000A, Earth rotation with IERS UT1 and polar motion,
  optional Bennett refraction). Validated against the scalar function and Astropy.
- d3-celestial GeoJSON stores sky positions as longitude in [-180, 180] for RA (0..12 h ->
  0..180 deg, 12..24 h -> -180..0 deg) and latitude = Dec, J2000 (d3-celestial data
  readme). :func:`geojson_lon_to_ra_deg` undoes the wrap.
- :func:`toward` gives the point a fixed angle along the great circle from A to B, used
  to draw the Moon's bright limb toward the Sun in any projection.
- :func:`simplify_ring` thins decorative outlines (the Milky Way) with Ramer-Douglas-
  Peucker in a local (lon cos(lat), lat) plane; tolerance in degrees.

References: Rhodes, Skyfield docs ("Stars and other distant objects"); Davenhall & Leggett
(1989) via d3-celestial; Ramer (1972), Douglas & Peucker (1973).
"""

import math
from datetime import datetime
from typing import Any

import numpy as np
from skyfield.api import Star

from astra_science.coordinates import Observer, Refraction, observer_at
from astra_science.ephemeris import Ephemeris
from astra_science.timescales import to_skyfield_time

J2000_TDB_JD = 2451545.0


def altaz_many(
    eph: Ephemeris,
    observer: Observer,
    when_utc: datetime,
    ra_deg: Any,
    dec_deg: Any,
    refraction: Refraction | None,
    pm_ra_cosdec_mas_yr: Any = 0.0,
    pm_dec_mas_yr: Any = 0.0,
    parallax_mas: Any = 0.0,
    epoch_tdb_jd: float = J2000_TDB_JD,
) -> tuple[np.ndarray, np.ndarray]:
    """Topocentric apparent (alt_deg, az_deg) arrays for arrays of ICRS positions.

    All positions share one catalogue epoch. Proper motions and parallaxes may be arrays
    or scalars; NaN is treated as 0.
    """
    ra = np.atleast_1d(np.asarray(ra_deg, dtype=float))
    if ra.size == 0:
        return np.empty(0), np.empty(0)

    def arr(x: Any) -> np.ndarray:
        out: np.ndarray = np.nan_to_num(
            np.broadcast_to(np.asarray(x, dtype=float), ra.shape).copy()
        )
        return out

    star = Star(
        ra_hours=ra / 15.0,
        dec_degrees=np.atleast_1d(np.asarray(dec_deg, dtype=float)),
        ra_mas_per_year=arr(pm_ra_cosdec_mas_yr),
        dec_mas_per_year=arr(pm_dec_mas_yr),
        parallax_mas=arr(parallax_mas),
        epoch=epoch_tdb_jd,
    )
    t = to_skyfield_time(eph.timescale, when_utc)
    app = observer_at(eph, observer).at(t).observe(star).apparent()
    if refraction is None:
        alt, az, _ = app.altaz()
    else:
        alt, az, _ = app.altaz(
            temperature_C=refraction.temperature_c, pressure_mbar=refraction.pressure_mbar
        )
    return np.asarray(alt.degrees, dtype=float), np.asarray(az.degrees, dtype=float) % 360.0


def geojson_lon_to_ra_deg(lon_deg: Any) -> Any:
    """d3-celestial longitude ([-180, 180], RA wrapped) to RA in [0, 360)."""
    return np.mod(np.asarray(lon_deg, dtype=float), 360.0)


def toward(
    lon1_deg: float, lat1_deg: float, lon2_deg: float, lat2_deg: float, step_deg: float
) -> tuple[float, float]:
    """The point ``step_deg`` from point 1 along the great circle to point 2 (lon, lat).

    Spherical linear interpolation of unit vectors; works in any lon/lat system (here
    azimuth/altitude). If the points coincide, point 1 is returned.
    """

    def vec(lon: float, lat: float) -> np.ndarray:
        lo, la = math.radians(lon), math.radians(lat)
        return np.array([math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)])

    a, b = vec(lon1_deg, lat1_deg), vec(lon2_deg, lat2_deg)
    omega = math.acos(max(-1.0, min(1.0, float(np.dot(a, b)))))
    if omega < 1e-12:
        return lon1_deg % 360.0, lat1_deg
    f = math.radians(step_deg) / omega
    p = (math.sin((1 - f) * omega) * a + math.sin(f * omega) * b) / math.sin(omega)
    lon = math.degrees(math.atan2(float(p[1]), float(p[0]))) % 360.0
    lat = math.degrees(math.asin(max(-1.0, min(1.0, float(p[2]) / float(np.linalg.norm(p))))))
    return lon, lat


def simplify_ring(points: list[list[float]], tolerance_deg: float) -> list[list[float]]:
    """Ramer-Douglas-Peucker on [lon, lat] vertices in a local equal-scale plane.

    Endpoints are kept (closed rings stay closed). Decorative use only: shapes move by at
    most ``tolerance_deg``.
    """
    if len(points) < 3:
        return points
    pts = np.asarray(points, dtype=float)
    scale = math.cos(math.radians(float(np.mean(pts[:, 1]))))
    xy = np.column_stack([pts[:, 0] * scale, pts[:, 1]])
    keep = np.zeros(len(pts), dtype=bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        seg = xy[j] - xy[i]
        rel = xy[i + 1 : j] - xy[i]
        length = float(np.hypot(*seg))
        if length == 0:
            dist = np.hypot(rel[:, 0], rel[:, 1])
        else:
            dist = np.abs(seg[0] * rel[:, 1] - seg[1] * rel[:, 0]) / length
        k = int(np.argmax(dist))
        if dist[k] > tolerance_deg:
            keep[i + 1 + k] = True
            stack += [(i, i + 1 + k), (i + 1 + k, j)]
    return [list(map(float, p)) for p in pts[keep]]
