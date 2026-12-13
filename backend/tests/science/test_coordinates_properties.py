"""Property tests (Hypothesis) and constellation cross-check for coordinates.

- alt in [-90, 90], az in [0, 360) for any star, site and instant, refraction on or off.
- RA/Dec -> unit vector -> RA/Dec round-trips to 1e-9 deg (RA undefined at the poles).
- Angular separation is symmetric, in [0, 180], and agrees with Astropy to 1e-9 deg.
- Constellations agree with Astropy's ``get_constellation`` (both use Roman 1987).
"""

import math
from datetime import UTC, datetime, timedelta

import astropy.units as u
from astropy.coordinates import SkyCoord, get_constellation
from hypothesis import given, settings
from hypothesis import strategies as st

from astra_science.coordinates import (
    STANDARD_REFRACTION,
    Observer,
    StarRecord,
    altaz,
    angular_separation_deg,
    constellation_of,
    constellations_of,
    load_constellation_map,
    radec_to_unit_vector,
    unit_vector_to_radec,
)
from tests.ephemeris_required import require_ephemeris

ra = st.floats(0, 360, exclude_max=True)
dec = st.floats(-90, 90)
lat = st.floats(-89.9, 89.9)
lon = st.floats(-180, 180)
when = st.integers(0, 20 * 365 * 24 * 60).map(
    lambda m: datetime(2015, 1, 1, tzinfo=UTC) + timedelta(minutes=m)
)
CMAP = load_constellation_map()


@settings(max_examples=150, deadline=None)
@given(ra=ra, dec=dec, lat=lat, lon=lon, when=when, refract=st.booleans())
def test_altaz_ranges(
    ra: float, dec: float, lat: float, lon: float, when: datetime, refract: bool
) -> None:
    star = StarRecord(ra, dec, 0.0, 0.0, 0.0, 0.0)
    obs = Observer(lat_deg=lat, lon_deg=lon, elevation_m=0.0)
    pos = altaz(require_ephemeris(), star, when, obs, STANDARD_REFRACTION if refract else None)
    assert -90.0 <= pos.alt_deg <= 90.0
    assert 0.0 <= pos.az_deg < 360.0


@settings(deadline=None)  # CI runners are slower; correctness, not speed, is tested here
@given(ra=ra, dec=st.floats(-89.999, 89.999))
def test_radec_unit_vector_round_trip(ra: float, dec: float) -> None:
    ra2, dec2 = unit_vector_to_radec(radec_to_unit_vector(ra, dec))
    assert abs(dec2 - dec) < 1e-9
    assert angular_separation_deg(ra, dec, ra2, dec2) < 1e-9
    assert 0.0 <= ra2 < 360.0


@settings(deadline=None)
@given(ra1=ra, dec1=dec, ra2=ra, dec2=dec)
def test_separation_symmetric_and_matches_astropy(
    ra1: float, dec1: float, ra2: float, dec2: float
) -> None:
    s = angular_separation_deg(ra1, dec1, ra2, dec2)
    assert abs(s - angular_separation_deg(ra2, dec2, ra1, dec1)) < 1e-12  # float rounding
    assert 0.0 <= s <= 180.0
    ref = SkyCoord(ra1 * u.deg, dec1 * u.deg).separation(SkyCoord(ra2 * u.deg, dec2 * u.deg))
    assert abs(s - float(ref.deg)) < 1e-9


@settings(max_examples=300, deadline=None)
@given(ra=ra, dec=dec)
def test_constellation_matches_astropy(ra: float, dec: float) -> None:
    ours = constellation_of(CMAP, ra, dec)
    theirs = get_constellation(SkyCoord(ra * u.deg, dec * u.deg), short_name=True)
    if ours != theirs:
        # Both precess to B1875 for the Roman (1987) table, with slightly different
        # precession models; only points within 0.01 deg (on the sky) of a boundary may
        # disagree. The RA step is scaled by 1/cos(dec) so it is 0.01 deg on the sky near the
        # poles too (found by Hypothesis at RA = Dec = 80.6875: Cep vs Cam).
        step = 0.01
        dra_step = step / max(math.cos(math.radians(dec)), 1e-3)
        nearby = {
            constellation_of(CMAP, ra + dra, dec + ddec)
            for dra in (-dra_step, 0.0, dra_step)
            for ddec in (-step, 0.0, step)
        }
        assert theirs in nearby, (ra, dec, ours, theirs)


def test_known_constellations() -> None:
    assert constellation_of(CMAP, 101.287, -16.716) == "CMa"  # Sirius
    assert constellation_of(CMAP, 37.955, 89.264) == "UMi"  # Polaris
    assert constellation_of(CMAP, 95.988, -52.696) == "Car"  # Canopus
    assert constellation_of(CMAP, 88.793, 7.407) == "Ori"  # Betelgeuse


@settings(max_examples=20, deadline=None)
@given(st.lists(st.tuples(ra, dec), min_size=1, max_size=50))
def test_vectorised_constellations_match_scalar(points: list[tuple[float, float]]) -> None:
    ras, decs = zip(*points, strict=True)
    many = constellations_of(CMAP, list(ras), list(decs))
    assert many == [constellation_of(CMAP, r, d) for r, d in points]
