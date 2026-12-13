"""Tonight's targets: a transparent multiplicative score with a per-factor breakdown.

    S = f_alt(h_max) * f_dark(t_>30) * f_mag(m, m_lim) * f_moon(theta, k) * f_cloud(c)

(PLAN.md, "Tonight's targets".) Any single deal-breaker (never high, too faint, clouded
out) drives the score towards 0. f_alt and f_dark are **geometry** (where the object is);
f_mag, f_moon and f_cloud are **observing conditions** (sky, equipment, Moon, weather).

Every number that shapes the score lives in :class:`ScoringConstants`, with a note saying
whether it comes from PLAN.md or is a design choice. These are heuristics to tune from the
observing journal, not physical laws. The one formula from the literature is the
telescopic limiting magnitude m_lim = NELM + 5 log10(D / 7 mm): the light grasp of aperture
D relative to a 7 mm dark-adapted pupil (PLAN.md calls it "a starting estimate ... treat it
as rough"); real limits also depend on magnification, seeing, experience and the target.

Geometry is sampled every ``step_min`` minutes across the astronomical dark window (Sun
below -18 deg) using the validated vectorised alt/az (astra_science.skymap.altaz_many).
"""

import math
from dataclasses import dataclass, field, fields
from datetime import datetime, timedelta
from typing import Any

import numpy as np

from astra_science import optics
from astra_science.coordinates import Observer, Refraction, altaz, angular_separation_deg
from astra_science.ephemeris import Ephemeris
from astra_science.skymap import altaz_many


def _c(default: Any, doc: str) -> Any:
    return field(default=default, metadata={"doc": doc})


@dataclass(frozen=True)
class ScoringConstants:
    """All tunable constants of the target score, in one place."""

    alt_zero_deg: float = _c(20.0, "f_alt is 0 at or below this peak altitude (PLAN.md).")
    alt_full_deg: float = _c(60.0, "f_alt is 1 at or above this peak altitude (PLAN.md).")
    dark_alt_deg: float = _c(
        30.0, "Altitude counted by f_dark: minutes above it in darkness (PLAN.md)."
    )
    dark_full_min: float = _c(
        120.0, "f_dark reaches 1 after this many minutes above dark_alt_deg (design)."
    )
    pupil_mm: float = _c(7.0, "Dark-adapted pupil in m_lim = NELM + 5 log10(D / pupil) (PLAN.md).")
    default_nelm: float = _c(6.0, "NELM used when the location has none recorded (decided in M2).")
    mag_softness: float = _c(0.5, "Logistic width (mag) of f_mag around zero margin (design).")
    unknown_mag_factor: float = _c(0.5, "f_mag for an object with no catalogue magnitude (design).")
    sb_limit_at_nelm6: float = _c(
        21.0, "Faintest usable surface brightness (mag/arcsec^2) under a NELM-6 sky (design start)."
    )
    sb_limit_per_nelm: float = _c(1.0, "Change of that limit per magnitude of NELM (design).")
    point_size_arcmin: float = _c(1.0, "Objects smaller than this are treated as points (design).")
    size_penalty_per_dex: float = _c(
        2.5, "Magnitudes added per factor 10 in size when no SB is known (design; 5 = pure SB)."
    )
    moon_near_deg: float = _c(
        15.0, "Within this separation the Moon's proximity effect is full (design)."
    )
    moon_far_deg: float = _c(90.0, "Beyond this separation it is zero (design).")
    moon_proximity_weight: float = _c(
        0.6,
        "Share of the Moon penalty set by separation; the rest is general sky glow (design).",
    )
    moon_sensitivity: tuple[tuple[str, float], ...] = _c(
        (
            ("planet", 0.0),
            ("moon", 0.0),
            ("star", 0.1),
            ("double_star", 0.1),
            ("open_cluster", 0.4),
            ("globular_cluster", 0.6),
            ("planetary_nebula", 0.5),
            ("galaxy", 1.0),
            ("nebula", 1.0),
            ("other", 0.6),
        ),
        "How much moonlight hurts each kind of target, 0..1 (design; PLAN.md: planets and "
        "doubles ignore the Moon, nebulae are hit hard).",
    )
    cloud_weight: float = _c(
        1.0, "f_cloud = 1 - weight * mean cloud fraction in darkness (design)."
    )
    limiting_below: float = _c(
        0.95, "A factor below this is named as the limiting one (display only; design)."
    )

    def sensitivity(self, kind: str) -> float:
        table = dict(self.moon_sensitivity)
        return table.get(kind, table["other"])

    def documented(self) -> dict[str, dict[str, Any]]:
        """{name: {value, doc}} for display."""
        return {
            f.name: {"value": getattr(self, f.name), "doc": f.metadata["doc"]} for f in fields(self)
        }


DEFAULT_CONSTANTS = ScoringConstants()


def moon_kind(object_type: str) -> str:
    """Map catalogue object types onto the Moon-sensitivity classes."""
    if object_type.startswith("galaxy"):
        return "galaxy"
    if object_type in (
        "planet",
        "moon",
        "star",
        "double_star",
        "open_cluster",
        "globular_cluster",
        "planetary_nebula",
    ):
        return object_type
    if object_type == "star_association":
        return "open_cluster"
    if "nebula" in object_type or object_type in ("hii_region", "supernova_remnant"):
        return "nebula"
    return "other"


# ----------------------------------------------------------------- factors


@dataclass(frozen=True)
class Factor:
    value: float
    inputs: dict[str, Any]
    note: str


def _ramp(x: float, x0: float, x1: float) -> float:
    return min(1.0, max(0.0, (x - x0) / (x1 - x0)))


def f_alt(max_alt_deg: float | None, c: ScoringConstants = DEFAULT_CONSTANTS) -> Factor:
    v = 0.0 if max_alt_deg is None else _ramp(max_alt_deg, c.alt_zero_deg, c.alt_full_deg)
    return Factor(
        v,
        {"max_alt_deg": max_alt_deg},
        f"0 below {c.alt_zero_deg:g} deg, 1 from {c.alt_full_deg:g} deg peak altitude in darkness",
    )


def f_dark(minutes_above: float, c: ScoringConstants = DEFAULT_CONSTANTS) -> Factor:
    v = _ramp(minutes_above, 0.0, c.dark_full_min)
    return Factor(
        v,
        {"minutes_above": minutes_above, "alt_deg": c.dark_alt_deg},
        f"minutes above {c.dark_alt_deg:g} deg in darkness; 1 from {c.dark_full_min:g} min",
    )


def limiting_magnitude(
    nelm: float, aperture_mm: float, c: ScoringConstants = DEFAULT_CONSTANTS
) -> float:
    """m_lim = NELM + 5 log10(D / pupil): see astra_science.optics.limiting_magnitude."""
    return optics.limiting_magnitude(nelm, aperture_mm, c.pupil_mm)


def sb_limit(nelm: float, c: ScoringConstants = DEFAULT_CONSTANTS) -> float:
    """Faintest usable surface brightness for the sky. Independent of aperture: a telescope
    cannot raise an extended object's surface brightness above the naked-eye value."""
    return c.sb_limit_at_nelm6 + c.sb_limit_per_nelm * (nelm - 6.0)


def _logistic(margin: float, c: ScoringConstants) -> float:
    return 1.0 / (1.0 + math.exp(-margin / c.mag_softness))


def f_mag(
    mag: float | None,
    m_lim: float,
    nelm: float,
    surface_brightness: float | None = None,
    size_arcmin: float | None = None,
    c: ScoringConstants = DEFAULT_CONSTANTS,
) -> Factor:
    """Logistic in the margin to the limit (0.5 at zero margin). Point sources: m_lim - m.
    Extended objects: the smaller of that and the surface-brightness margin when SB is
    known; otherwise the magnitude is penalised by size."""
    if mag is None:
        return Factor(c.unknown_mag_factor, {"mag": None}, "no catalogue magnitude")
    margin = m_lim - mag
    inputs: dict[str, Any] = {"mag": mag, "m_lim": round(m_lim, 2), "margin_mag": round(margin, 2)}
    note = "point source: margin to the limiting magnitude"
    if surface_brightness is not None:
        sb_margin = sb_limit(nelm, c) - surface_brightness
        inputs |= {
            "surface_brightness": surface_brightness,
            "sb_limit": round(sb_limit(nelm, c), 2),
            "sb_margin": round(sb_margin, 2),
        }
        if sb_margin < margin:
            margin, note = sb_margin, "extended: surface-brightness margin is the tighter one"
    elif size_arcmin is not None and size_arcmin > c.point_size_arcmin:
        penalty = c.size_penalty_per_dex * math.log10(size_arcmin / c.point_size_arcmin)
        margin -= penalty
        inputs |= {"size_arcmin": size_arcmin, "size_penalty_mag": round(penalty, 2)}
        note = "extended, no SB known: magnitude penalised by size"
    inputs["used_margin"] = round(margin, 2)
    return Factor(_logistic(margin, c), inputs, note)


def f_moon(
    kind: str,
    illumination: float,
    up_fraction: float,
    separation_deg: float | None,
    c: ScoringConstants = DEFAULT_CONSTANTS,
) -> Factor:
    """1 - sensitivity * k * up * (proximity_weight * proximity + (1 - proximity_weight)).

    k: lit fraction 0..1; up: fraction of the dark window with the Moon above the horizon;
    proximity: 1 within moon_near_deg, 0 beyond moon_far_deg, linear between."""
    s = c.sensitivity(kind)
    prox = (
        0.0
        if separation_deg is None
        else 1.0 - _ramp(separation_deg, c.moon_near_deg, c.moon_far_deg)
    )
    glow = (
        illumination
        * up_fraction
        * (c.moon_proximity_weight * prox + 1.0 - c.moon_proximity_weight)
    )
    v = max(0.0, 1.0 - s * glow)
    return Factor(
        v,
        {
            "kind": kind,
            "sensitivity": s,
            "illumination": round(illumination, 3),
            "up_fraction": round(up_fraction, 3),
            "separation_deg": None if separation_deg is None else round(separation_deg, 1),
        },
        "moonlight x how much it matters for this kind of object",
    )


def f_cloud(mean_cloud_pct: float | None, c: ScoringConstants = DEFAULT_CONSTANTS) -> Factor:
    if mean_cloud_pct is None:
        return Factor(1.0, {"mean_cloud_pct": None, "forecast": False}, "no forecast: not counted")
    v = max(0.0, 1.0 - c.cloud_weight * mean_cloud_pct / 100.0)
    return Factor(
        v,
        {"mean_cloud_pct": round(mean_cloud_pct, 1), "forecast": True},
        "1 - mean cloud cover during darkness",
    )


# ----------------------------------------------------------------- geometry


@dataclass(frozen=True)
class NightGrid:
    """Sample instants across the dark window and the Moon's track on them."""

    times: tuple[datetime, ...]
    moon_alt_deg: np.ndarray
    moon_az_deg: np.ndarray


@dataclass(frozen=True)
class TargetGeometry:
    max_alt_deg: float | None
    best_utc: datetime | None
    minutes_above: float
    moon_separation_deg: float | None  # at best_utc, topocentric


def night_grid(
    eph: Ephemeris,
    obs: Observer,
    start: datetime,
    end: datetime,
    step_min: int,
    refraction: Refraction | None,
) -> NightGrid:
    n = int((end - start) / timedelta(minutes=step_min)) + 1
    times = tuple(start + timedelta(minutes=step_min * i) for i in range(n))
    moon = [altaz(eph, "moon", t, obs, refraction) for t in times]
    return NightGrid(times, np.array([m.alt_deg for m in moon]), np.array([m.az_deg for m in moon]))


def geometry_from_curves(
    alt: np.ndarray,
    az: np.ndarray,
    grid: NightGrid,
    step_min: int,
    c: ScoringConstants = DEFAULT_CONSTANTS,
) -> list[TargetGeometry]:
    """Per target (columns of the T x N arrays): peak altitude, its time, minutes above
    dark_alt_deg, and the Moon separation at that time."""
    out = []
    for j in range(alt.shape[1]):
        col = alt[:, j]
        i = int(np.argmax(col))
        peak = float(col[i])
        sep = angular_separation_deg(
            float(az[i, j]), peak, float(grid.moon_az_deg[i]), float(grid.moon_alt_deg[i])
        )
        out.append(
            TargetGeometry(
                max_alt_deg=peak,
                best_utc=grid.times[i],
                minutes_above=float((col >= c.dark_alt_deg).sum() * step_min),
                moon_separation_deg=sep,
            )
        )
    return out


def catalogue_geometry(
    eph: Ephemeris,
    obs: Observer,
    grid: NightGrid,
    step_min: int,
    refraction: Refraction | None,
    ra_deg: Any,
    dec_deg: Any,
    pm_ra: Any = 0.0,
    pm_dec: Any = 0.0,
    parallax: Any = 0.0,
    epoch_tdb_jd: float = 2451545.0,
    c: ScoringConstants = DEFAULT_CONSTANTS,
) -> list[TargetGeometry]:
    """Geometry for many catalogue positions sharing one epoch (one alt/az call per step)."""
    rows = [
        altaz_many(eph, obs, t, ra_deg, dec_deg, refraction, pm_ra, pm_dec, parallax, epoch_tdb_jd)
        for t in grid.times
    ]
    alt = np.array([r[0] for r in rows])
    az = np.array([r[1] for r in rows])
    return geometry_from_curves(alt, az, grid, step_min, c)


def body_geometry(
    eph: Ephemeris,
    obs: Observer,
    grid: NightGrid,
    step_min: int,
    refraction: Refraction | None,
    key: str,
    c: ScoringConstants = DEFAULT_CONSTANTS,
) -> TargetGeometry:
    """Geometry for a Solar System body (planet or the Moon)."""
    pts = [altaz(eph, key, t, obs, refraction) for t in grid.times]
    alt = np.array([[p.alt_deg] for p in pts])
    az = np.array([[p.az_deg] for p in pts])
    g = geometry_from_curves(alt, az, grid, step_min, c)[0]
    if key == "moon":
        return TargetGeometry(g.max_alt_deg, g.best_utc, g.minutes_above, None)
    return g


# ----------------------------------------------------------------- score


@dataclass(frozen=True)
class Score:
    score: float
    geometry: dict[str, Factor]  # alt, dark
    conditions: dict[str, Factor]  # mag, moon, cloud


def score(
    geometry: TargetGeometry,
    kind: str,
    mag: float | None,
    m_lim: float,
    nelm: float,
    moon_illumination: float,
    moon_up_fraction: float,
    mean_cloud_pct: float | None,
    surface_brightness: float | None = None,
    size_arcmin: float | None = None,
    c: ScoringConstants = DEFAULT_CONSTANTS,
) -> Score:
    geo = {"alt": f_alt(geometry.max_alt_deg, c), "dark": f_dark(geometry.minutes_above, c)}
    mag_factor = (
        Factor(1.0, {"mag": None}, "the Moon is never too faint")
        if kind == "moon"
        else f_mag(mag, m_lim, nelm, surface_brightness, size_arcmin, c)
    )
    cond = {
        "mag": mag_factor,
        "moon": f_moon(kind, moon_illumination, moon_up_fraction, geometry.moon_separation_deg, c),
        "cloud": f_cloud(mean_cloud_pct, c),
    }
    total = math.prod(f.value for f in (*geo.values(), *cond.values()))
    return Score(score=total, geometry=geo, conditions=cond)


# ----------------------------------------------------------------- grouping and ranking

GROUPS: tuple[tuple[str, str], ...] = (
    ("solar_system", "Moon & planets"),
    ("stars", "Stars"),
    ("deep_sky", "Deep sky"),
)


def target_group(kind: str) -> str:
    """Display group of a target kind: the Moon and planets, stars, or deep-sky objects."""
    if kind in ("moon", "planet"):
        return "solar_system"
    if kind == "star":
        return "stars"
    return "deep_sky"


def rank_key(
    total: float, minutes_above: float, max_alt_deg: float | None, name: str
) -> tuple[float, float, float, str]:
    """Sort key within a group: higher score first, compared at the displayed precision
    (two decimals), so scores that only differ in invisible digits (the brightness factor is
    a logistic and never exactly 1) count as ties; then more minutes above dark_alt_deg in
    darkness; then higher peak altitude; then name for a stable order."""
    peak = max_alt_deg if max_alt_deg is not None else -90.0
    return (-round(total, 2), -minutes_above, -peak, name)


def limiting_factor(s: Score, c: ScoringConstants = DEFAULT_CONSTANTS) -> tuple[str, float] | None:
    """The weakest factor (name, value) if it is below ``c.limiting_below``, else None.
    When several are equally weak, geometry (alt, dark) comes before conditions."""
    factors = [*s.geometry.items(), *s.conditions.items()]
    name, f = min(factors, key=lambda nf: nf[1].value)
    return None if f.value >= c.limiting_below else (name, f.value)
