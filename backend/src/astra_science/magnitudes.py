"""Apparent visual (V) magnitudes of the planets.

Mercury, Venus and Mars: our own port of Mallama & Hilton (2018), "Computing apparent
planetary magnitudes for The Astronomical Almanac", Astronomy and Computing 25, 10-24
(arXiv:1808.01973), with the geometry taken from the *true* Sun at the moment light left
the planet. (Skyfield's ``planetary_magnitude`` puts the Sun at the Solar System
barycentre, which is up to ~0.01 au off and gives errors up to 0.05 mag for Mercury; see
docs/upstream/skyfield-magnitude-sun-barycentre.md.)
- Mercury, Eq. 2; valid 2 <= alpha <= 170 deg (the observed range; Ap_Mag limits).
- Venus, Eq. 3 for 0 < alpha <= 163.7 deg and Eq. 4 for 163.7 < alpha < 179 deg, as the
  paper states. (Ap_Mag V3 and Skyfield switch at alpha < 163.7; they differ from us only
  at exactly 163.7 deg, by the 0.007 mag discontinuity.)
- Mars, Eq. 6 for alpha <= 50 deg (all geocentric phase angles) and Eq. 7 for
  50 < alpha <= 120 deg, each plus L(lambda_e) and L(Ls): the rotational and orbital
  corrections of Mallama (2007), Icarus 192, 404, Tables 6 and 8, interpolated with
  Stirling's formula to 4th differences (Duncombe 2013, Explanatory Supplement 3rd ed.,
  14.2.4) exactly as described in M&H 2018 section 3.4.
Outside a formula's range the result is ``None`` with a reason; we never extrapolate.

Tables, the effective central meridian rule and Ls = heliocentric ecliptic longitude
- 85 deg are taken from the authors' reference program Ap_Mag V3 (SourceForge project
planetary-magnitudes, Ap_Mag_V3.f90, sha256 79aeb6fb...). Its Stirling routine reads a 4th
first difference that it never computes (loop to 2 instead of 3); we use the complete
formula, which reproduces the authors' published Mars test values (tests).

Jupiter to Neptune: Skyfield's public ``planetary_magnitude`` (same paper, Eqs. 8-14); the
barycentre shortcut changes those by <= 0.002 mag. Skyfield returns NaN for Saturn beyond
alpha 6.5 deg and Neptune before 2000 beyond 1.9 deg; we turn NaN into ``None``.

Mars orientation: IAU WGCCRE 2009 model (Archinal et al. 2011, Celest. Mech. Dyn. Astr.
109, 101, Table 1): alpha0 = 317.68143 - 0.1061 T, delta0 = 52.88650 - 0.0609 T,
W = 176.630 + 350.89198226 d (T in Julian centuries, d in days from J2000 TDB).
Validated against JPL Horizons' IAU_MARS sub-longitudes (tests/science).
"""

import math
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import numpy as np
from skyfield.framelib import ecliptic_J2000_frame
from skyfield.magnitudelib import planetary_magnitude

from astra_science.bodies import MOON, PLANETS, SUN
from astra_science.ephemeris import Ephemeris
from astra_science.timescales import to_skyfield_time

REFERENCE = "Mallama & Hilton (2018), Astron. Comput. 25, 10"
MAGNITUDE_UNSUPPORTED: dict[str, str] = {
    SUN: "No magnitude model: Mallama & Hilton (2018) covers planets only.",
    MOON: "No magnitude model: Mallama & Hilton (2018) covers planets only.",
}

# Mallama (2007) Table 6 (rotation, L1) and Table 8 (orbit, L2), 10-deg steps, as in
# Ap_Mag V3: index i + 2 holds the value at i * 10 deg; indices 0-1 and 39 wrap around.
_L1_ROTATION = (
    0.024, 0.034, 0.036, 0.045, 0.038, 0.023, 0.015, 0.011,
    0.000, -0.012, -0.018, -0.036, -0.044, -0.059, -0.060, -0.055,
    -0.043, -0.041, -0.041, -0.036, -0.036, -0.018, -0.038, -0.011,
    0.002, 0.004, 0.018, 0.019, 0.035, 0.050, 0.035, 0.027,
    0.037, 0.048, 0.025, 0.022, 0.024, 0.034, 0.036, 0.045,
)  # fmt: skip
_L2_ORBIT = (
    -0.030, -0.017, -0.029, -0.017, -0.014, -0.006, -0.018, -0.020,
    -0.014, -0.030, -0.008, -0.040, -0.024, -0.037, -0.036, -0.032,
    0.010, 0.010, -0.001, 0.044, 0.025, -0.004, -0.016, -0.008,
    0.029, -0.054, -0.033, 0.055, 0.017, 0.052, 0.006, 0.087,
    0.006, 0.064, 0.030, 0.019, -0.030, -0.017, -0.029, -0.017,
)  # fmt: skip
LS_OFFSET_DEG = -85.0  # Ap_Mag V3: Ls = heliocentric ecliptic longitude + offset


@dataclass(frozen=True)
class Magnitude:
    """A magnitude result. ``v_mag`` is ``None`` when the model does not apply."""

    v_mag: float | None
    model: str
    reason: str | None = None
    phase_angle_deg: float | None = None
    r_au: float | None = None
    delta_au: float | None = None


# ----------------------------------------------------------------- formulas (pure)


def _dist(r_au: float, delta_au: float) -> float:
    return 5.0 * math.log10(r_au * delta_au)


def mercury_v(r_au: float, delta_au: float, alpha_deg: float) -> float | None:
    """Mallama & Hilton (2018) Eq. 2: sixth-order phase polynomial; 2 <= alpha <= 170."""
    if not 2.0 <= alpha_deg <= 170.0:
        return None
    a = alpha_deg
    phase = (
        6.3280e-02 * a
        - 1.6336e-03 * a**2
        + 3.3644e-05 * a**3
        - 3.4265e-07 * a**4
        + 1.6893e-09 * a**5
        - 3.0334e-12 * a**6
    )
    return -0.613 + _dist(r_au, delta_au) + phase


def venus_v(r_au: float, delta_au: float, alpha_deg: float) -> float | None:
    """Mallama & Hilton (2018) Eq. 3 (0 < alpha <= 163.7) and Eq. 4 (163.7 < alpha < 179)."""
    a = alpha_deg
    if 0.0 < a <= 163.7:
        phase = -1.044e-03 * a + 3.687e-04 * a**2 - 2.814e-06 * a**3 + 8.938e-09 * a**4
        return -4.384 + _dist(r_au, delta_au) + phase
    if 163.7 < a < 179.0:
        return _dist(r_au, delta_au) + 236.05828 - 2.81914e00 * a + 8.39034e-03 * a**2
    return None


def _stirling(table: tuple[float, ...], angle_deg: float) -> float:
    """Stirling's central-difference interpolation to 4th differences in a 10-deg table
    (Duncombe 2013, Explanatory Supplement 3rd ed., 14.2.4; M&H 2018 section 3.4)."""
    angle = angle_deg % 360.0
    zp = int(angle / 10.0)
    p = angle / 10.0 - zp
    f = table[zp : zp + 5]  # values at (zp-2 .. zp+2) * 10 deg
    d1 = [f[i + 1] - f[i] for i in range(4)]
    d2 = [d1[i + 1] - d1[i] for i in range(3)]
    d3 = [d2[i + 1] - d2[i] for i in range(2)]
    d4 = d3[1] - d3[0]
    a4 = d4 / 24.0
    a3 = (d3[0] + d3[1]) / 12.0
    a2 = d2[1] / 2.0 - a4
    a1 = (d1[1] + d1[2]) / 2.0 - a3
    return f[2] + a1 * p + a2 * p**2 + a3 * p**3 + a4 * p**4


def mars_effective_cm_deg(sub_earth_lon_w: float, sub_sun_lon_w: float) -> float:
    """Effective central meridian of the sunlit disc (west longitude), Ap_Mag V3 rule."""
    eff = (sub_earth_lon_w + sub_sun_lon_w) / 2.0
    if abs(sub_earth_lon_w - sub_sun_lon_w) > 180.0:
        eff += 180.0
    return eff % 360.0


def mars_v(
    r_au: float,
    delta_au: float,
    alpha_deg: float,
    sub_earth_lon_w: float,
    sub_sun_lon_w: float,
    helio_ecl_lon_deg: float,
) -> float | None:
    """Mallama & Hilton (2018) Eq. 6 (alpha <= 50) / Eq. 7 (50 < alpha <= 120) with
    L(lambda_e) and L(Ls) from Mallama (2007) Tables 6 and 8.

    Longitudes are planetographic west (IAU_MARS); ``helio_ecl_lon_deg`` is the
    geometric heliocentric J2000 ecliptic longitude at light-departure time.
    """
    a = alpha_deg
    corr = _stirling(_L1_ROTATION, mars_effective_cm_deg(sub_earth_lon_w, sub_sun_lon_w))
    corr += _stirling(_L2_ORBIT, (helio_ecl_lon_deg + LS_OFFSET_DEG) % 360.0)
    if a <= 50.0:
        return -1.601 + _dist(r_au, delta_au) + 2.267e-02 * a - 1.302e-04 * a**2 + corr
    if a <= 120.0:
        return -0.367 + _dist(r_au, delta_au) - 0.02573 * a + 0.0003445 * a**2 + corr
    return None


# ----------------------------------------------------------------- geometry


@dataclass(frozen=True)
class PlanetGeometry:
    """Geocentric viewing geometry with the true Sun at light-departure time."""

    r_au: float  # Sun-planet distance
    delta_au: float  # Earth-planet distance
    phase_angle_deg: float  # Sun-planet-Earth angle
    sun_to_planet_icrf: Any  # numpy (3,) au
    planet_to_earth_icrf: Any  # numpy (3,) au
    departure: Any  # Skyfield Time when the light left the planet


def _angle_deg(u: Any, v: Any) -> float:
    c = float(np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v)))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def planet_geometry(eph: Ephemeris, name: str, when_utc: datetime) -> PlanetGeometry:
    """r, delta and phase angle from DE440s: planet at t - tau (Skyfield light-time
    iteration) and the Sun at that same instant t - tau, as JPL Horizons does
    ("hEcl-Lon ... at the instant light leaves it")."""
    t = to_skyfield_time(eph.timescale, when_utc)
    earth = eph.kernel["earth"].at(t)
    astrometric = earth.observe(eph.kernel[PLANETS[name]])
    departure = eph.timescale.tt_jd(t.tt - astrometric.light_time)
    earth_to_planet = astrometric.position.au
    planet_bcrs = earth.position.au + earth_to_planet
    sun_to_planet = planet_bcrs - eph.kernel["sun"].at(departure).position.au
    return PlanetGeometry(
        r_au=float(np.linalg.norm(sun_to_planet)),
        delta_au=float(np.linalg.norm(earth_to_planet)),
        phase_angle_deg=_angle_deg(sun_to_planet, earth_to_planet),
        sun_to_planet_icrf=sun_to_planet,
        planet_to_earth_icrf=-earth_to_planet,
        departure=departure,
    )


def _r1(deg: float) -> Any:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[1, 0, 0], [0, c, s], [0, -s, c]])


def _r3(deg: float) -> Any:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])


def mars_icrf_to_body(tdb_jd: float) -> Any:
    """Rotation ICRF -> Mars body-fixed: R3(W) R1(90 - delta0) R3(90 + alpha0),
    IAU WGCCRE 2009 (Archinal et al. 2011, Table 1)."""
    d = tdb_jd - 2451545.0
    big_t = d / 36525.0
    alpha0 = 317.68143 - 0.1061 * big_t
    delta0 = 52.88650 - 0.0609 * big_t
    w = (176.630 + 350.89198226 * d) % 360.0
    return _r3(w) @ _r1(90.0 - delta0) @ _r3(90.0 + alpha0)


def _west_longitude(body_vec: Any) -> float:
    east = math.degrees(math.atan2(float(body_vec[1]), float(body_vec[0])))
    return (-east) % 360.0


@dataclass(frozen=True)
class MarsAspect:
    sub_earth_lon_w: float
    sub_sun_lon_w: float
    helio_ecl_lon_deg: float  # geometric heliocentric J2000 ecliptic longitude


def mars_aspect(eph: Ephemeris, geom: PlanetGeometry) -> MarsAspect:
    """Sub-Earth and sub-solar west longitudes and heliocentric ecliptic longitude of Mars,
    all at light-departure time (as Horizons quantities 14, 15 and 18)."""
    rot = mars_icrf_to_body(float(geom.departure.tdb))
    ecl = ecliptic_J2000_frame.rotation_at(geom.departure) @ geom.sun_to_planet_icrf
    return MarsAspect(
        sub_earth_lon_w=_west_longitude(rot @ geom.planet_to_earth_icrf),
        sub_sun_lon_w=_west_longitude(rot @ -geom.sun_to_planet_icrf),
        helio_ecl_lon_deg=math.degrees(math.atan2(float(ecl[1]), float(ecl[0]))) % 360.0,
    )


# ----------------------------------------------------------------- public


def planet_magnitude(eph: Ephemeris, name: str, when_utc: datetime) -> Magnitude:
    """Geocentric apparent V magnitude of a planet (see module docstring for methods).

    Raises:
        ValueError: for a body without a magnitude model (``MAGNITUDE_UNSUPPORTED``).
    """
    if name not in PLANETS:
        raise ValueError(MAGNITUDE_UNSUPPORTED.get(name, f"unknown planet {name!r}"))
    geom = planet_geometry(eph, name, when_utc)
    a = geom.phase_angle_deg

    def result(v: float | None, model: str, reason: str | None = None) -> Magnitude:
        return Magnitude(
            v_mag=v,
            model=model,
            reason=reason,
            phase_angle_deg=a,
            r_au=geom.r_au,
            delta_au=geom.delta_au,
        )

    if name in ("mercury", "venus", "mars"):
        if name == "mercury":
            v, model, rng = mercury_v(geom.r_au, geom.delta_au, a), "Eq. 2", "2-170 deg"
        elif name == "venus":
            v, model = venus_v(geom.r_au, geom.delta_au, a), "Eq. 3/4"
            rng = "0-179 deg"
        else:
            asp = mars_aspect(eph, geom)
            v = mars_v(
                geom.r_au,
                geom.delta_au,
                a,
                asp.sub_earth_lon_w,
                asp.sub_sun_lon_w,
                asp.helio_ecl_lon_deg,
            )
            model, rng = "Eq. 6/7 + Mallama (2007) L(lambda_e), L(Ls)", "0-120 deg"
        reason = None if v is not None else f"phase angle {a:.1f} deg outside {rng}"
        return result(v, f"{REFERENCE}, {model}", reason)
    t = to_skyfield_time(eph.timescale, when_utc)
    mag = float(planetary_magnitude(eph.kernel["earth"].at(t).observe(eph.kernel[PLANETS[name]])))
    model = f"{REFERENCE} via Skyfield planetary_magnitude"
    if math.isnan(mag):
        reason = f"phase angle {a:.1f} deg outside the formula's range (Skyfield gave NaN)"
        return result(None, model, reason)
    return result(mag, model)
