"""Proper motion to an epoch: rectilinear, zero radial velocity (catalogue.py).

Cross-checked with two independent implementations on real Hipparcos entries (committed
excerpt): Astropy ``apply_space_motion`` (radial velocity 0) and Skyfield ``Star`` observed
from the Solar System barycentre. Tolerance 0.05 arcsec; both should agree to microarcsec.
Barnard's Star (HIP 87937, ~10.4 arcsec/yr) makes errors in the motion obvious.
"""

import dataclasses
import math

import astropy.units as u
import pytest
from astropy.coordinates import Distance, SkyCoord
from astropy.time import Time

from astra_science.catalogue import HIPPARCOS_EPOCH_TDB_JD, J2000_TDB_JD, position_at_epoch
from astra_science.coordinates import StarRecord, angular_separation_deg, resolve
from tests.ephemeris_required import require_ephemeris
from tests.fixtures.catalogue_excerpts import hip_dataframe

TOL_ARCSEC = 0.05
TARGET_EPOCHS = [J2000_TDB_JD, 2461381.0, 2470000.0]  # J2000, 2026-12-06, ~2050
DF = hip_dataframe().dropna(subset=["ra_degrees"])


def _record(hip: int) -> StarRecord:
    row = DF.loc[hip]
    return StarRecord(
        ra_deg=float(row["ra_degrees"]),
        dec_deg=float(row["dec_degrees"]),
        pm_ra_cosdec_mas_yr=float(row["ra_mas_per_year"]),
        pm_dec_mas_yr=float(row["dec_mas_per_year"]),
        parallax_mas=float(row["parallax_mas"]),
        rv_km_s=0.0,
        epoch_tdb_jd=HIPPARCOS_EPOCH_TDB_JD,
    )


def test_hipparcos_epoch_is_j1991_25() -> None:
    assert pytest.approx(2448349.0625) == HIPPARCOS_EPOCH_TDB_JD


@pytest.mark.parametrize("epoch", TARGET_EPOCHS)
@pytest.mark.parametrize("hip", [87937, 32349, 27989, 11767, 30438])
def test_matches_astropy_space_motion(hip: int, epoch: float) -> None:
    rec = _record(hip)
    ours = position_at_epoch(rec, epoch)
    coord = SkyCoord(
        ra=rec.ra_deg * u.deg,
        dec=rec.dec_deg * u.deg,
        distance=Distance(parallax=max(rec.parallax_mas, 1e-3) * u.mas),
        pm_ra_cosdec=rec.pm_ra_cosdec_mas_yr * u.mas / u.yr,
        pm_dec=rec.pm_dec_mas_yr * u.mas / u.yr,
        radial_velocity=0 * u.km / u.s,
        obstime=Time(rec.epoch_tdb_jd, format="jd", scale="tdb"),
        frame="icrs",
    )
    moved = coord.apply_space_motion(new_obstime=Time(epoch, format="jd", scale="tdb"))
    sep = angular_separation_deg(ours.ra_deg, ours.dec_deg, moved.ra.deg, moved.dec.deg) * 3600
    assert sep <= TOL_ARCSEC, f"HIP {hip}: {sep:.6f} arcsec"


@pytest.mark.parametrize("hip", [87937, 32349, 27989])
def test_matches_skyfield_star(hip: int) -> None:
    """Skyfield Star with the Hipparcos epoch, parallax set to 0 so that the astrometric
    direction from Earth equals the barycentric one (no annual parallax; astrometric
    positions carry no aberration). Our propagation does not depend on parallax."""
    eph = require_ephemeris()
    rec = dataclasses.replace(_record(hip), parallax_mas=0.0)
    t = eph.timescale.tdb_jd(2461381.0)
    ra, dec, _ = eph.kernel["earth"].at(t).observe(resolve(eph, rec)).radec()
    ours = position_at_epoch(rec, 2461381.0)
    sep = angular_separation_deg(ours.ra_deg, ours.dec_deg, ra.hours * 15, dec.degrees) * 3600
    assert sep <= TOL_ARCSEC, f"HIP {hip}: {sep:.6f} arcsec"


def test_barnards_star_moves_about_10_arcsec_per_year() -> None:
    rec = _record(87937)
    a = position_at_epoch(rec, rec.epoch_tdb_jd)
    b = position_at_epoch(rec, rec.epoch_tdb_jd + 365.25)
    total_pm = math.hypot(rec.pm_ra_cosdec_mas_yr, rec.pm_dec_mas_yr) / 1000
    moved = angular_separation_deg(a.ra_deg, a.dec_deg, b.ra_deg, b.dec_deg) * 3600
    assert moved == pytest.approx(total_pm, rel=1e-6)
    assert 10 < moved < 11
    assert b.epoch_label == "J1992.25"
