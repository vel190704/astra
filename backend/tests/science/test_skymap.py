"""Sky-map geometry: vectorised alt/az vs the validated scalar path and Astropy; GeoJSON RA;
great-circle step; outline simplification.

Tolerances: vectorised vs scalar coordinates.altaz 1e-6 deg (same chain, so only
floating-point differences); vs Astropy 0.05 arcsec as in test_crossengine_stars.py.
"""

from datetime import UTC, datetime

import astropy.units as u
import numpy as np
import pytest
from astropy.coordinates import AltAz, EarthLocation, SkyCoord
from astropy.time import Time
from hypothesis import given, settings
from hypothesis import strategies as st

from astra_science.catalogue import HIPPARCOS_EPOCH_TDB_JD
from astra_science.coordinates import (
    STANDARD_REFRACTION,
    Observer,
    StarRecord,
    altaz,
    angular_separation_deg,
)
from astra_science.skymap import altaz_many, geojson_lon_to_ra_deg, simplify_ring, toward
from tests.ephemeris_required import require_ephemeris
from tests.fixtures.catalogue_excerpts import hip_dataframe

CHENNAI = Observer(13.0827, 80.2707, 6.0)
WHEN = datetime(2026, 12, 6, 16, 30, tzinfo=UTC)
DF = hip_dataframe().dropna(subset=["ra_degrees"])


@pytest.mark.parametrize("refraction", [None, STANDARD_REFRACTION], ids=["airless", "refracted"])
def test_vectorised_matches_scalar(refraction: object) -> None:
    eph = require_ephemeris()
    alt, az = altaz_many(
        eph, CHENNAI, WHEN, DF["ra_degrees"], DF["dec_degrees"], refraction,  # type: ignore[arg-type]
        DF["ra_mas_per_year"], DF["dec_mas_per_year"], DF["parallax_mas"], HIPPARCOS_EPOCH_TDB_JD,
    )  # fmt: skip
    for i, (_, row) in enumerate(DF.iterrows()):
        rec = StarRecord(
            float(row["ra_degrees"]), float(row["dec_degrees"]), float(row["ra_mas_per_year"]),
            float(row["dec_mas_per_year"]), float(row["parallax_mas"]), 0.0, HIPPARCOS_EPOCH_TDB_JD,
        )  # fmt: skip
        ref = altaz(eph, rec, WHEN, CHENNAI, refraction)  # type: ignore[arg-type]
        assert alt[i] == pytest.approx(ref.alt_deg, abs=1e-6)
        assert angular_separation_deg(az[i], 0, ref.az_deg, 0) < 1e-6


def test_vectorised_matches_astropy() -> None:
    """J2000 points without motion (as constellation-line vertices are)."""
    eph = require_ephemeris()
    ra = np.array([0.0, 83.82, 101.29, 279.23, 350.0])
    dec = np.array([0.0, -5.39, -16.72, 38.78, -60.0])
    alt, az = altaz_many(eph, CHENNAI, WHEN, ra, dec, None)
    site = EarthLocation.from_geodetic(80.2707 * u.deg, 13.0827 * u.deg, 6 * u.m)
    frame = AltAz(obstime=Time(WHEN), location=site, pressure=0 * u.hPa)
    ref = SkyCoord(ra * u.deg, dec * u.deg, frame="icrs").transform_to(frame)
    for i in range(len(ra)):
        sep = angular_separation_deg(az[i], alt[i], ref[i].az.deg, ref[i].alt.deg) * 3600
        assert sep <= 0.05, f"point {i}: {sep:.4f} arcsec"


def test_empty_input() -> None:
    alt, az = altaz_many(require_ephemeris(), CHENNAI, WHEN, [], [], None)
    assert alt.size == az.size == 0


def test_geojson_longitude_to_ra() -> None:
    assert list(geojson_lon_to_ra_deg([0, 90, 180, -180, -90, -0.5])) == [
        0, 90, 180, 180, 270, 359.5,
    ]  # fmt: skip


@settings(max_examples=200, deadline=None)
@given(
    lon1=st.floats(0, 360), lat1=st.floats(-89, 89), lon2=st.floats(0, 360),
    lat2=st.floats(-89, 89), step=st.floats(0.01, 5),
)  # fmt: skip
def test_toward_lies_on_the_great_circle(
    lon1: float, lat1: float, lon2: float, lat2: float, step: float
) -> None:
    total = angular_separation_deg(lon1, lat1, lon2, lat2)
    if total < step + 0.01 or total > 179:
        return  # step must lie strictly between the points; antipodes are ill-defined
    lon, lat = toward(lon1, lat1, lon2, lat2, step)
    assert angular_separation_deg(lon1, lat1, lon, lat) == pytest.approx(step, abs=1e-7)
    assert angular_separation_deg(lon, lat, lon2, lat2) == pytest.approx(total - step, abs=1e-7)


def test_toward_coincident_points() -> None:
    assert toward(10, 20, 10, 20, 1) == (10, 20)


def test_simplify_keeps_shape_within_tolerance() -> None:
    t = np.linspace(0, 2 * np.pi, 400)
    ring = [[float(10 + 5 * np.cos(a)), float(30 + 5 * np.sin(a))] for a in t]
    out = simplify_ring(ring, 0.2)
    assert out[0] == ring[0]
    assert out[-1] == ring[-1]
    assert 10 < len(out) < 100
    # Every original vertex is within ~tolerance of the simplified outline's vertices.
    for p in ring[::17]:
        assert min(angular_separation_deg(p[0], p[1], q[0], q[1]) for q in out) < 1.5


def test_simplify_short_input_unchanged() -> None:
    assert simplify_ring([[0, 0], [1, 1]], 0.5) == [[0, 0], [1, 1]]
