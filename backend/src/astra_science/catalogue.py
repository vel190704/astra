"""Catalogue positions: proper motion to a requested epoch.

Catalogue positions are stored as published (Hipparcos: ICRS at epoch J1991.25; OpenNGC:
ICRS/J2000). :func:`position_at_epoch` moves a position to another epoch by rectilinear
space motion. Hipparcos gives no radial velocities, so the motion is purely tangential and
the result does not depend on the parallax:

    u(t) proportional to u0 + dt (mu_alpha* p + mu_delta q)

with p, q the unit vectors of increasing RA and Dec at the catalogue epoch and dt in
Julian years (TDB). Perspective acceleration from radial motion is therefore ignored
(a few mas over decades for the nearest fast stars such as Barnard's Star).

References:
    ESA (1997), The Hipparcos and Tycho Catalogues, ESA SP-1200, Vol. 1, sect. 1.5.5
    (rigorous propagation; this is its zero-radial-velocity case).
    Urban & Seidelmann (2013), Explanatory Supplement, 3rd ed., sect. 7.2.2.
Validated against Astropy ``SkyCoord.apply_space_motion`` and Skyfield ``Star`` to
<= 0.05 arcsec (tests/science/test_catalogue.py).
"""

import math
from dataclasses import dataclass

import numpy as np

from astra_science.coordinates import StarRecord

J2000_TDB_JD = 2451545.0
HIPPARCOS_EPOCH_TDB_JD = 1721045.0 + 1991.25 * 365.25  # J1991.25, as Skyfield uses
_MAS_TO_RAD = math.pi / (180.0 * 3600.0 * 1000.0)


@dataclass(frozen=True)
class EpochPosition:
    ra_deg: float
    dec_deg: float
    frame: str
    epoch_tdb_jd: float

    @property
    def epoch_label(self) -> str:
        return f"J{2000.0 + (self.epoch_tdb_jd - J2000_TDB_JD) / 365.25:.2f}"


def position_at_epoch(record: StarRecord, epoch_tdb_jd: float) -> EpochPosition:
    """ICRS (barycentric) RA/Dec of ``record`` at another epoch, zero radial velocity."""
    ra, dec = math.radians(record.ra_deg), math.radians(record.dec_deg)
    u0 = np.array([math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)])
    p = np.array([-math.sin(ra), math.cos(ra), 0.0])
    q = np.array([-math.sin(dec) * math.cos(ra), -math.sin(dec) * math.sin(ra), math.cos(dec)])
    dt_yr = (epoch_tdb_jd - record.epoch_tdb_jd) / 365.25
    motion = (record.pm_ra_cosdec_mas_yr * p + record.pm_dec_mas_yr * q) * _MAS_TO_RAD
    u = u0 + dt_yr * motion
    u = u / np.linalg.norm(u)
    ra_t = math.degrees(math.atan2(float(u[1]), float(u[0]))) % 360.0
    dec_t = math.degrees(math.asin(max(-1.0, min(1.0, float(u[2])))))
    return EpochPosition(ra_deg=ra_t, dec_deg=dec_t, frame="ICRS", epoch_tdb_jd=epoch_tdb_jd)
