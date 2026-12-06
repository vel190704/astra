"""Cross-engine test: star alt/az from Skyfield vs Astropy, no refraction, <= 0.05 arcsec.

Both engines get identical inputs, so this tests the two transformation chains (proper
motion, parallax, light deflection, aberration, IAU 2006/2000A precession-nutation, Earth
rotation, polar motion), not the catalogue. The star data are SIMBAD's ICRS J2000 values
(Hipparcos new reduction, van Leeuwen 2007) rounded as shown; verify against SIMBAD if you
need them for anything else.

Both engines read UT1-UTC and polar motion from the same IERS finals2000A.all shipped in
astropy-iers-data (ADR-012), so UT1 itself is not tested here; test_coordinates_golden.py
checks it against JPL Horizons. Observed agreement: 0.001 arcsec. Before ADR-012 (Skyfield's
built-in Delta-T, no polar motion) this test failed at 4.0 arcsec.
"""

from datetime import UTC, datetime

import astropy.units as u
import pytest
from astropy.coordinates import AltAz, Distance, EarthLocation, SkyCoord
from astropy.time import Time

from astra_science.coordinates import Observer, StarRecord, altaz, angular_separation_deg
from tests.ephemeris_required import require_ephemeris

TOLERANCE_ARCSEC = 0.05  # observed 0.001 arcsec with IERS UT1 + polar motion (ADR-012)
CHENNAI = Observer(lat_deg=13.0827, lon_deg=80.2707, elevation_m=6.0)
# name: ra_deg, dec_deg, pm_ra_cosdec_mas_yr, pm_dec_mas_yr, parallax_mas, rv_km_s
STARS = {
    "Sirius": StarRecord(101.28715533, -16.71611586, -546.01, -1223.07, 379.21, -5.50),
    "Polaris": StarRecord(37.95456067, 89.26410897, 44.48, -11.85, 7.54, -16.42),
    "Canopus": StarRecord(95.98795783, -52.69566138, 19.93, 23.24, 10.55, 20.30),
}
INSTANTS = [
    datetime(2026, 1, 20, 18, 0, tzinfo=UTC),
    datetime(2026, 12, 6, 20, 30, tzinfo=UTC),
    datetime(2027, 3, 1, 15, 0, tzinfo=UTC),
]


def _astropy_altaz(star: StarRecord, when: datetime) -> tuple[float, float]:
    coord = SkyCoord(
        ra=star.ra_deg * u.deg,
        dec=star.dec_deg * u.deg,
        distance=Distance(parallax=star.parallax_mas * u.mas),
        pm_ra_cosdec=star.pm_ra_cosdec_mas_yr * u.mas / u.yr,
        pm_dec=star.pm_dec_mas_yr * u.mas / u.yr,
        radial_velocity=star.rv_km_s * u.km / u.s,
        obstime=Time("J2000.0", scale="tt"),
        frame="icrs",
    )
    t = Time(when)
    moved = coord.apply_space_motion(new_obstime=t)
    site = EarthLocation.from_geodetic(
        lon=CHENNAI.lon_deg * u.deg, lat=CHENNAI.lat_deg * u.deg, height=CHENNAI.elevation_m * u.m
    )
    aa = moved.transform_to(AltAz(obstime=t, location=site, pressure=0 * u.hPa))
    return float(aa.alt.deg), float(aa.az.deg)


@pytest.mark.parametrize("when", INSTANTS, ids=lambda w: w.isoformat())
@pytest.mark.parametrize("name", list(STARS))
def test_star_altaz_skyfield_vs_astropy(name: str, when: datetime) -> None:
    star = STARS[name]
    ours = altaz(require_ephemeris(), star, when, CHENNAI, refraction=None)
    alt, az = _astropy_altaz(star, when)
    sep = angular_separation_deg(ours.az_deg, ours.alt_deg, az, alt) * 3600
    assert sep <= TOLERANCE_ARCSEC, f"{name} {when}: {sep:.3f} arcsec"
