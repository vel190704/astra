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
from pathlib import Path
from typing import Any

from skyfield.api import load as _skyfield_load
from skyfield.api import load_file as _skyfield_load_file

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
    timescale: Any  # skyfield.timelib.Timescale

    @property
    def file_name(self) -> str:
        return self.path.name


def load_ephemeris(ephemeris_dir: Path) -> Ephemeris:
    """Load ``de440s.bsp`` from ``ephemeris_dir``.

    The timescale uses Skyfield's bundled leap-second and Delta-T tables
    (``builtin=True``), so nothing is downloaded. Those tables go stale for UT1 in the
    far future; TT/TDB-based quantities (e.g. astrometric RA/Dec) are unaffected.

    Raises:
        EphemerisNotFoundError: if the file is absent.
    """
    path = ephemeris_dir / EPHEMERIS_FILENAME
    if not path.is_file():
        raise EphemerisNotFoundError(
            f"{path} not found. Run `make fetch-data` to download and verify it."
        )
    kernel = _skyfield_load_file(str(path))
    timescale = _skyfield_load.timescale(builtin=True)
    return Ephemeris(name=EPHEMERIS_NAME, path=path, kernel=kernel, timescale=timescale)
