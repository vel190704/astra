"""Positions: astrometric and apparent RA/Dec, topocentric alt/az, separation, constellation.

Frames used (each result states its own):
- astrometric: ICRS axes, light-time corrected only (no aberration, deflection, precession).
  Matches JPL Horizons observer quantity 1.
- apparent of date: adds gravitational deflection and annual aberration, then precession
  and nutation to the true equator and equinox of date (IAU 2006/2000A). Matches
  Horizons quantity 2.
- topocentric alt/az: apparent place seen from a WGS84 site; azimuth from north through
  east. Matches Horizons quantity 4 when refraction is off.

Refraction (optional) is Skyfield's: Bennett (1982) mean refraction scaled by
(P / 1010 mbar) * (283 K / T), applied for -1 deg <= alt <= 89.9 deg; the default is
10 degC and 1010 mbar, as in PLAN.md.

References:
    Rhodes, B., Skyfield documentation, "Positions" and "Altitude and Azimuth".
    Kaplan, G. H. (2005), USNO Circular 179 (IAU 2000/2006 reductions).
    Bennett, G. G. (1982), J. Navigation 35, 255 (refraction).
    Vincenty, T. (1975), Survey Review 23, 88 (separation formula, numerically stable).
    Roman, N. G. (1987), PASP 99, 695 (constellation boundaries, B1875).
"""

import math
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import numpy as np
from skyfield.api import Star, wgs84
from skyfield.api import load_constellation_map as _load_constellation_map
from skyfield.positionlib import position_of_radec

from astra_science.ephemeris import Ephemeris
from astra_science.timescales import to_skyfield_time

ICRS = "ICRS"
J2000_AXES = "J2000.0 (ICRS axes; no precession/nutation applied)"


@dataclass(frozen=True)
class Observer:
    """A site on the WGS84 ellipsoid: geodetic latitude/longitude (east +), height."""

    lat_deg: float
    lon_deg: float
    elevation_m: float = 0.0


@dataclass(frozen=True)
class Refraction:
    """Atmospheric conditions for the refraction model."""

    temperature_c: float = 10.0
    pressure_mbar: float = 1010.0

    def describe(self) -> str:
        return f"standard({self.temperature_c:g}C,{self.pressure_mbar:g}mbar)"


STANDARD_REFRACTION = Refraction()


@dataclass(frozen=True)
class StarRecord:
    """A catalogue object: ICRS position at its catalogue epoch plus space motion.

    ``pm_ra_cosdec_mas_yr`` includes the cos(dec) factor (Hipparcos convention).
    ``epoch_tdb_jd`` is the epoch of the position (default J2000.0; Hipparcos is J1991.25,
    see ``astra_science.catalogue.HIPPARCOS_EPOCH_TDB_JD``).
    """

    ra_deg: float
    dec_deg: float
    pm_ra_cosdec_mas_yr: float
    pm_dec_mas_yr: float
    parallax_mas: float
    rv_km_s: float
    epoch_tdb_jd: float = 2451545.0


@dataclass(frozen=True)
class RaDec:
    ra_deg: float
    dec_deg: float
    distance_au: float | None
    frame: str
    epoch: str


@dataclass(frozen=True)
class AltAz:
    alt_deg: float
    az_deg: float
    distance_au: float | None
    frame: str
    refraction: str


Target = str | StarRecord


def resolve(eph: Ephemeris, target: Target) -> Any:
    """A Skyfield target: an ephemeris body by kernel key, or a catalogue star."""
    if isinstance(target, StarRecord):
        return Star(
            ra_hours=target.ra_deg / 15.0,
            dec_degrees=target.dec_deg,
            ra_mas_per_year=target.pm_ra_cosdec_mas_yr,
            dec_mas_per_year=target.pm_dec_mas_yr,
            parallax_mas=target.parallax_mas,
            radial_km_per_s=target.rv_km_s,
            epoch=target.epoch_tdb_jd,
        )
    return eph.kernel[target]


def observer_at(eph: Ephemeris, observer: Observer | None) -> Any:
    """The Skyfield vector for the geocentre (``None``) or a topocentric WGS84 site."""
    earth = eph.kernel["earth"]
    if observer is None:
        return earth
    return earth + wgs84.latlon(
        observer.lat_deg, observer.lon_deg, elevation_m=observer.elevation_m
    )


def _distance_au(target: Target, distance: Any) -> float | None:
    return None if isinstance(target, StarRecord) else float(distance.au)


def astrometric_radec(
    eph: Ephemeris, target: Target, when_utc: datetime, observer: Observer | None = None
) -> RaDec:
    """Astrometric RA/Dec (ICRS, light-time corrected), geocentric unless ``observer``.

    Method: ``observer.at(t).observe(target).radec()`` (Skyfield light-time iteration).
    Validated against Horizons quantity 1 to <= 0.01 arcsec (test_coordinates_golden.py).
    """
    t = to_skyfield_time(eph.timescale, when_utc)
    ra, dec, dist = observer_at(eph, observer).at(t).observe(resolve(eph, target)).radec()
    return RaDec(
        ra_deg=float(ra.hours) * 15.0,
        dec_deg=float(dec.degrees),
        distance_au=_distance_au(target, dist),
        frame=ICRS,
        epoch=J2000_AXES,
    )


def apparent_radec(
    eph: Ephemeris, target: Target, when_utc: datetime, observer: Observer | None = None
) -> RaDec:
    """Apparent RA/Dec of date (true equator and equinox; deflection and aberration applied).

    Method: ``observe(target).apparent().radec(epoch='date')``, IAU 2006/2000A
    (USNO Circular 179). Same reduction chain as the alt/az validated against Horizons.
    """
    t = to_skyfield_time(eph.timescale, when_utc)
    app = observer_at(eph, observer).at(t).observe(resolve(eph, target)).apparent()
    ra, dec, dist = app.radec(epoch="date")
    return RaDec(
        ra_deg=float(ra.hours) * 15.0,
        dec_deg=float(dec.degrees),
        distance_au=_distance_au(target, dist),
        frame="apparent",
        epoch="of date (true equator and equinox)",
    )


def altaz(
    eph: Ephemeris,
    target: Target,
    when_utc: datetime,
    observer: Observer,
    refraction: Refraction | None = STANDARD_REFRACTION,
) -> AltAz:
    """Topocentric alt/az of a body or star; refraction optional (``None`` = airless).

    Method: Skyfield ``(earth + wgs84 site).at(t).observe(target).apparent().altaz()``.
    Validated vs Horizons quantity 4 (airless) to <= 5 arcsec for Sun, Moon and planets,
    and vs Astropy ``AltAz`` to <= 2 arcsec for stars.
    """
    t = to_skyfield_time(eph.timescale, when_utc)
    app = observer_at(eph, observer).at(t).observe(resolve(eph, target)).apparent()
    if refraction is None:
        alt, az, dist = app.altaz()
        model = "none"
    else:
        alt, az, dist = app.altaz(
            temperature_C=refraction.temperature_c, pressure_mbar=refraction.pressure_mbar
        )
        model = refraction.describe()
    return AltAz(
        alt_deg=float(alt.degrees),
        az_deg=float(az.degrees) % 360.0,
        distance_au=_distance_au(target, dist),
        frame="topocentric alt/az, apparent",
        refraction=model,
    )


def angular_separation_deg(
    ra1_deg: float, dec1_deg: float, ra2_deg: float, dec2_deg: float
) -> float:
    """Great-circle separation between two points on the sphere, in degrees.

    Vincenty's formula (as used by Astropy), accurate at all separations including
    very small and near-antipodal ones. Works for any lon/lat-like pair (RA/Dec, az/alt).
    """
    ra1, dec1, ra2, dec2 = map(math.radians, (ra1_deg, dec1_deg, ra2_deg, dec2_deg))
    dra = ra2 - ra1
    num = math.hypot(
        math.cos(dec2) * math.sin(dra),
        math.cos(dec1) * math.sin(dec2) - math.sin(dec1) * math.cos(dec2) * math.cos(dra),
    )
    den = math.sin(dec1) * math.sin(dec2) + math.cos(dec1) * math.cos(dec2) * math.cos(dra)
    return math.degrees(math.atan2(num, den))


def radec_to_unit_vector(ra_deg: float, dec_deg: float) -> np.ndarray:
    """Spherical to Cartesian unit vector (x toward RA 0, z toward the pole)."""
    ra, dec = math.radians(ra_deg), math.radians(dec_deg)
    return np.array([math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)])


def unit_vector_to_radec(v: np.ndarray) -> tuple[float, float]:
    """Cartesian vector to (RA in [0, 360), Dec) in degrees; inverse of the above."""
    x, y, z = (float(c) for c in v)
    ra = math.degrees(math.atan2(y, x)) % 360.0
    dec = math.degrees(math.atan2(z, math.hypot(x, y)))
    return (0.0 if ra == 360.0 else ra), dec


def load_constellation_map() -> Any:
    """Skyfield's bundled IAU constellation-boundary lookup (Roman 1987). Load once."""
    return _load_constellation_map()


def constellation_of(constellation_map: Any, ra_deg: float, dec_deg: float) -> str:
    """IAU abbreviation (e.g. ``"Ori"``) of the constellation containing an ICRS RA/Dec.

    Method: Skyfield precesses the position to B1875 and looks it up in Roman's (1987)
    boundary table. Cross-checked against Astropy ``get_constellation``.
    """
    return str(constellation_map(position_of_radec(ra_deg / 15.0, dec_deg)))


def constellations_of(constellation_map: Any, ra_deg: Any, dec_deg: Any) -> list[str]:
    """Vectorised :func:`constellation_of` for arrays of ICRS RA/Dec (degrees).

    Same method (Skyfield precesses to B1875 and looks up Roman 1987); one call for many
    positions, e.g. a whole catalogue.
    """
    ra = np.asarray(ra_deg, dtype=float)
    dec = np.asarray(dec_deg, dtype=float)
    if ra.size == 0:
        return []
    names = constellation_map(position_of_radec(ra / 15.0, dec))
    return [str(n) for n in np.atleast_1d(names)]
