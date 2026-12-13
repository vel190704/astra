"""Tonight's weather and targets: catalogue candidates + astra_science.targets scoring.

Candidates: every Messier object and NGC/IC objects with V (or B) <= 9; named stars with
V <= 2.0 (from Chennai realistic naked-eye targets that teach the constellations); the
planets; the Moon. Geometry (altitude on a 10-min grid over the astronomical dark window)
is cached per night; observing conditions (aperture, NELM, Moon, cloud) are applied per
request, so a new forecast or aperture never recomputes positions.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from statistics import fmean
from typing import Any

import numpy as np
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from astra_api.integrations.open_meteo import Forecast, OpenMeteo
from astra_api.modules.catalogue.models import CelestialObject, ObjectAlias
from astra_api.modules.sky import schemas as s
from astra_api.modules.sky import service as sky
from astra_science.bodies import PLANETS
from astra_science.coordinates import Observer, Refraction
from astra_science.ephemeris import Ephemeris
from astra_science.magnitudes import planet_magnitude
from astra_science.targets import (
    DEFAULT_CONSTANTS,
    GROUPS,
    Factor,
    ScoringConstants,
    TargetGeometry,
    body_geometry,
    catalogue_geometry,
    limiting_factor,
    limiting_magnitude,
    moon_kind,
    night_grid,
    rank_key,
    sb_limit,
    score,
    target_group,
)
from astra_science.timescales import night_window
from astra_science.visibility import dark_window, moon_illumination_pct, twilight

STEP_MIN = 10
DSO_MAG_LIMIT = 9.0
STAR_MAG_LIMIT = 2.0
EXCLUDED_DSO_TYPES = ("star", "other", "nova")
DEEP_SKY_SHOWN = 10


def _limiting_label(factor: str, aperture_mm: float) -> str:
    """Plain words for the weakest factor, e.g. "too faint for 7 mm"."""
    return {
        "alt": "too low in the sky",
        "dark": "only briefly high in darkness",
        "mag": f"too faint for {aperture_mm:g} mm",
        "moon": "Moon",
        "cloud": "cloud",
    }.get(factor, factor)


@dataclass(frozen=True)
class Candidate:
    object_id: str
    name: str
    object_type: str
    ra_deg: float
    dec_deg: float
    pm_ra: float
    pm_dec: float
    parallax: float
    epoch_tdb_jd: float
    mag: float | None
    surface_brightness: float | None
    size_arcmin: float | None


def load_candidates(session: Session) -> tuple[Candidate, ...]:
    mag = func.coalesce(CelestialObject.vmag, CelestialObject.bmag)
    named = select(ObjectAlias.object_id).where(ObjectAlias.kind == "proper_name")
    # Ordered, so the same candidates give the same tuple (it is part of the cache key).
    rows = session.scalars(
        select(CelestialObject)
        .order_by(CelestialObject.catalogue_key)
        .where(
            or_(
                (CelestialObject.object_type.not_in(EXCLUDED_DSO_TYPES))
                & (CelestialObject.primary_name.op("~")(r"^M[0-9]+$") | (mag <= DSO_MAG_LIMIT)),
                (CelestialObject.object_type == "star")
                & (CelestialObject.vmag <= STAR_MAG_LIMIT)
                & CelestialObject.id.in_(named),
            )
        )
    )
    return tuple(
        Candidate(
            object_id=str(o.id),
            name=o.primary_name,
            object_type=o.object_type,
            ra_deg=o.ra_deg,
            dec_deg=o.dec_deg,
            pm_ra=o.pm_ra_mas_yr or 0.0,
            pm_dec=o.pm_dec_mas_yr or 0.0,
            parallax=o.parallax_mas or 0.0,
            epoch_tdb_jd=o.epoch_tdb_jd,
            mag=o.vmag if o.vmag is not None else o.bmag,
            surface_brightness=o.surface_brightness,
            size_arcmin=o.size_major_arcmin,
        )
        for o in rows
    )


@dataclass(frozen=True)
class NightGeometry:
    dark: tuple[tuple[datetime, datetime], ...]
    catalogue: tuple[TargetGeometry, ...]  # aligned with the candidates
    bodies: tuple[tuple[str, str, TargetGeometry], ...]  # (name, kind, geometry)
    moon_up_fraction: float
    mid_dark: datetime | None


@lru_cache(maxsize=16)
def _geometry(
    eph: Ephemeris,
    obs: Observer,
    night: date,
    refr: Refraction | None,
    candidates: tuple[Candidate, ...],
    c: ScoringConstants,
) -> NightGeometry:
    window = night_window(obs.lon_deg, night)
    dark = tuple(dark_window(eph, obs, window))
    if not dark:
        return NightGeometry((), (), (), 0.0, None)
    start, end = dark[0][0], dark[-1][1]
    grid = night_grid(eph, obs, start, end, STEP_MIN, refr)
    by_id: dict[str, TargetGeometry] = {}
    for epoch in sorted({cand.epoch_tdb_jd for cand in candidates}):
        group = [cand for cand in candidates if cand.epoch_tdb_jd == epoch]
        arr = {
            k: np.array([getattr(g, k) for g in group])
            for k in ("ra_deg", "dec_deg", "pm_ra", "pm_dec", "parallax")
        }
        geo_group = catalogue_geometry(
            eph,
            obs,
            grid,
            STEP_MIN,
            refr,
            arr["ra_deg"],
            arr["dec_deg"],
            arr["pm_ra"],
            arr["pm_dec"],
            arr["parallax"],
            epoch,
            c,
        )
        by_id.update({cand.object_id: g for cand, g in zip(group, geo_group, strict=True)})
    aligned = tuple(by_id[cand.object_id] for cand in candidates)
    bodies = [
        (n, "planet", body_geometry(eph, obs, grid, STEP_MIN, refr, k, c))
        for n, k in PLANETS.items()
    ]
    bodies.append(("Moon", "moon", body_geometry(eph, obs, grid, STEP_MIN, refr, "moon", c)))
    up = float(np.mean(grid.moon_alt_deg > 0)) if len(grid.moon_alt_deg) else 0.0
    return NightGeometry(dark, aligned, tuple(bodies), up, start + (end - start) / 2)


def weather_summary(
    forecast: Forecast, dark: tuple[tuple[datetime, datetime], ...]
) -> s.WeatherSummary:
    hours = [h for a, b in dark for h in forecast.between(a - timedelta(minutes=59), b)]
    mean = fmean(h.cloud_pct for h in hours) if hours else None
    reason = forecast.reason
    if forecast.available and not hours:
        reason = "the forecast does not cover tonight's darkness"
    return s.WeatherSummary(
        available=forecast.available and bool(hours),
        reason=reason,
        source=forecast.source,
        model=forecast.model,
        model_run_utc=forecast.model_run_utc,
        attribution=forecast.attribution,
        retrieved_at=forecast.retrieved_at,
        mean_cloud_dark_pct=mean,
        hours_in_dark=len(hours),
    )


def _factor(f: Factor) -> s.FactorRead:
    return s.FactorRead(value=f.value, note=f.note, inputs=f.inputs)


def _intervals(dark: tuple[tuple[datetime, datetime], ...]) -> list[s.Interval]:
    return [s.Interval(start_utc=a, end_utc=b) for a, b in dark]


def _night(eph: Ephemeris, site: sky.Site, night: date | None) -> date:
    from astra_science.visibility import current_night

    return night or current_night(eph, site.observer, datetime.now(UTC))


def weather(
    eph: Ephemeris, meteo: OpenMeteo, site: sky.Site, night: date | None
) -> s.SkyWeatherResponse:
    night = _night(eph, site, night)
    obs = site.observer
    window = night_window(obs.lon_deg, night)
    dark = tuple(dark_window(eph, obs, window))
    tw = twilight(eph, obs, window)
    forecast = meteo.forecast(obs.lat_deg, obs.lon_deg)
    lo = (tw.sunset_utc or window[0]) - timedelta(hours=1)
    hi = (tw.sunrise_utc or window[1]) + timedelta(hours=1)
    hours = [s.CloudHour(**vars(h)) for h in forecast.between(lo, hi)]
    data = s.SkyWeather(
        night_date=night,
        dark_window=_intervals(dark),
        summary=weather_summary(forecast, dark),
        hours=hours,
    )
    frame = "hourly forecast at Open-Meteo's nearest grid point; hours in UTC"
    return s.SkyWeatherResponse(data=data, meta=sky.build_meta(eph, site, frame, None, window[1]))


def targets_tonight(
    session: Session,
    eph: Ephemeris,
    meteo: OpenMeteo,
    site: sky.Site,
    night: date | None,
    aperture_mm: float,
    nelm: float | None,
    limit: int,
    c: ScoringConstants = DEFAULT_CONSTANTS,
    equipment: dict[str, Any] | None = None,
) -> s.TargetsTonightResponse:
    night = _night(eph, site, night)
    obs = site.observer
    refr = sky.refraction_model("standard")
    candidates = load_candidates(session)
    geo = _geometry(eph, obs, night, refr, candidates, c)
    used_nelm = nelm if nelm is not None else c.default_nelm
    m_lim = limiting_magnitude(used_nelm, aperture_mm, c)
    k = moon_illumination_pct(eph, geo.mid_dark, obs) / 100 if geo.mid_dark else 0.0
    forecast = meteo.forecast(obs.lat_deg, obs.lon_deg)
    summary = weather_summary(forecast, geo.dark)
    cloud = summary.mean_cloud_dark_pct if summary.available else None

    rows: list[s.TargetRow] = []

    def add(
        object_id: str | None,
        name: str,
        kind: str,
        mag: float | None,
        g: TargetGeometry,
        sb: float | None = None,
        size: float | None = None,
    ) -> None:
        sc = score(
            g, moon_kind(kind), mag, m_lim, used_nelm, k, geo.moon_up_fraction, cloud, sb, size, c
        )
        weakest = limiting_factor(sc, c)
        rows.append(
            s.TargetRow(
                object_id=object_id,
                name=name,
                kind=kind,
                group=target_group(kind),
                mag=mag,
                score=sc.score,
                limiting_factor=weakest[0] if weakest else None,
                limiting_label=_limiting_label(weakest[0], aperture_mm) if weakest else None,
                geometry=s.TargetGeometryRead(
                    max_alt_deg=g.max_alt_deg,
                    best_utc=g.best_utc,
                    minutes_above=g.minutes_above,
                    factors={n: _factor(f) for n, f in sc.geometry.items()},
                ),
                conditions=s.TargetConditionsRead(
                    moon_separation_deg=g.moon_separation_deg,
                    factors={n: _factor(f) for n, f in sc.conditions.items()},
                ),
            )
        )

    for cand, g in zip(candidates, geo.catalogue, strict=True):
        add(
            cand.object_id,
            cand.name,
            cand.object_type,
            cand.mag,
            g,
            cand.surface_brightness,
            cand.size_arcmin,
        )
    for name, kind, g in geo.bodies:
        mag = None
        if kind == "planet" and g.best_utc is not None:
            mag = planet_magnitude(eph, name, g.best_utc).v_mag
        add(None, name.capitalize() if kind == "planet" else name, kind, mag, g)
    groups = []
    for key, title in GROUPS:
        members = sorted(
            (r for r in rows if r.group == key),
            key=lambda r: rank_key(
                r.score, r.geometry.minutes_above, r.geometry.max_alt_deg, r.name
            ),
        )
        if key == "deep_sky":
            shown = members[:DEEP_SKY_SHOWN]  # always the top ones, with their limiting factor
        else:
            shown = [r for r in members if r.score > 0][:limit]
        groups.append(
            s.TargetGroupRead(key=key, title=title, candidates=len(members), targets=shown)
        )
    data = s.TargetsTonight(
        night_date=night,
        dark_window=_intervals(geo.dark),
        aperture_mm=aperture_mm,
        equipment=s.EquipmentUsed(**equipment) if equipment else None,
        nelm=used_nelm,
        nelm_is_default=nelm is None,
        limiting_mag=m_lim,
        sb_limit=sb_limit(used_nelm, c),
        moon_illumination_pct=k * 100,
        moon_up_fraction=geo.moon_up_fraction,
        weather=summary,
        candidates=len(rows),
        groups=groups,
        constants={n: s.ConstantRead(**_const(d)) for n, d in c.documented().items()},
    )
    frame = (
        "geometry: topocentric apparent alt/az with standard refraction on a 10-min grid over "
        "astronomical darkness; conditions: m_lim = NELM + 5 log10(D/7 mm), Moon topocentric "
        "at mid-darkness, Open-Meteo cloud (catalogue data) when available"
    )
    end = geo.dark[-1][1] if geo.dark else night_window(obs.lon_deg, night)[1]
    return s.TargetsTonightResponse(data=data, meta=sky.build_meta(eph, site, frame, refr, end))


def _const(d: dict[str, Any]) -> dict[str, Any]:
    v = d["value"]
    if isinstance(v, tuple):
        v = [list(x) for x in v]
    return {"value": v, "doc": d["doc"]}
