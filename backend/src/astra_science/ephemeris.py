"""Solar System ephemeris access (Skyfield + JPL DE440s).

The ephemeris is a local SPICE kernel, ``<ephemeris_dir>/de440s.bsp``, fetched once by
``backend/scripts/fetch_ephemeris.py`` with a pinned SHA-256. This module only ever reads
that file; it never downloads anything. Load it once (e.g. in the app lifespan) and pass the
returned :class:`Ephemeris` to the functions that need it.

References:
    Park, R. S. et al. (2021), "The JPL Planetary and Lunar Ephemerides DE440 and DE441",
    AJ 161, 105, doi:10.3847/1538-3881/abd414.
    Rhodes, B. (2019), Skyfield: High precision research-grade positions, ASCL 1907.024.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from skyfield.api import load_file as _skyfield_load_file

from astra_science.earth_orientation import EarthOrientation, build_iers_timescale

EPHEMERIS_FILENAME = "de440s.bsp"
EPHEMERIS_NAME = "DE440s"


class EphemerisNotFoundError(FileNotFoundError):
    """The ephemeris file is missing; run ``make fetch-data``."""


@dataclass(frozen=True)
class Ephemeris:
    """A loaded JPL kernel plus a Skyfield timescale built without network access."""

    name: str
    path: Path
    kernel: Any  # skyfield.jpllib.SpiceKernel (Skyfield ships no type stubs)
    timescale: Any  # skyfield.timelib.Timescale, IERS UT1 + polar motion (ADR-012)
    earth_orientation: EarthOrientation

    @property
    def file_name(self) -> str:
        return self.path.name


def load_ephemeris(ephemeris_dir: Path, iers_finals: Path | None = None) -> Ephemeris:
    """Load ``de440s.bsp`` from ``ephemeris_dir`` and an IERS-based timescale.

    The timescale is built from IERS ``finals2000A.all`` (default: the copy bundled in
    astropy-iers-data), giving measured/predicted UT1-UTC and polar motion offline
    (ADR-012). Skyfield's own built-in Delta-T table is not used: it was 0.18 s off by
    late 2026. TT/TDB-based quantities (e.g. astrometric RA/Dec) do not depend on UT1.

    Raises:
        EphemerisNotFoundError: if the file is absent.
    """
    path = ephemeris_dir / EPHEMERIS_FILENAME
    if not path.is_file():
        raise EphemerisNotFoundError(
            f"{path} not found. Run `make fetch-data` to download and verify it."
        )
    kernel = _skyfield_load_file(str(path))
    timescale, earth_orientation = build_iers_timescale(iers_finals)
    return Ephemeris(
        name=EPHEMERIS_NAME,
        path=path,
        kernel=kernel,
        timescale=timescale,
        earth_orientation=earth_orientation,
    )


@dataclass(frozen=True)
class AstrometricRaDec:
    """Astrometric position: ICRS axes, light-time corrected, no aberration or deflection."""

    ra_deg: float
    dec_deg: float
    distance_au: float
    frame: str = "ICRS"
    epoch: str = "J2000.0 (ICRS axes; no precession/nutation applied)"


def geocentric_astrometric_radec(eph: Ephemeris, body: str, when_utc: datetime) -> AstrometricRaDec:
    """Geocentric astrometric RA/Dec of a body in the ephemeris at a UTC instant.

    Method: Skyfield ``earth.at(t).observe(target)`` iterates the down-leg light time
    (target position at t - tau) and returns an ``Astrometric`` position; ``.radec()`` with
    no ``epoch`` gives ICRS coordinates. We deliberately stop before ``.apparent()``, which
    would add gravitational deflection and annual aberration. This matches JPL Horizons
    observer quantity 1 ("Astrometric RA & DEC ... in the reference frame of the planetary
    ephemeris (ICRF). Compensated for down-leg light-time delay aberration"), site 500.

    Validated against Horizons to <= 0.01 arcsec (tests/science/test_jupiter_golden.py).

    Args:
        eph: loaded ephemeris.
        body: a target name in the kernel, e.g. ``"jupiter barycenter"``. For Mars to
            Pluto, DE440s holds only system barycentres, not planet centres.
        when_utc: a timezone-aware datetime; converted to UTC.
    """
    if when_utc.tzinfo is None:
        raise ValueError("when_utc must be timezone-aware (UTC)")
    t = eph.timescale.from_datetime(when_utc.astimezone(UTC))
    ra, dec, distance = eph.kernel["earth"].at(t).observe(eph.kernel[body]).radec()
    return AstrometricRaDec(
        ra_deg=float(ra.hours) * 15.0, dec_deg=float(dec.degrees), distance_au=float(distance.au)
    )
