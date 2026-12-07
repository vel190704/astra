"""Search and object pages. Positions use astra_science (proper motion, visibility)."""

import uuid
from datetime import UTC, date, datetime
from functools import lru_cache

from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from astra_api.core.errors import NotFoundError
from astra_api.modules.catalogue import schemas as s
from astra_api.modules.catalogue.models import CatalogueSource, CelestialObject
from astra_api.modules.sky import service as sky
from astra_api.modules.sky.schemas import AltitudePoint, RefractionParam
from astra_science.catalogue import position_at_epoch
from astra_science.coordinates import Observer, Refraction, StarRecord
from astra_science.designations import normalize
from astra_science.ephemeris import Ephemeris
from astra_science.timescales import night_window
from astra_science.visibility import (
    NightRiseSet,
    altitude_curve,
    current_night,
    max_alt_while_dark,
    night_rise_set,
)

UP_AFTER_DARK_MIN_ALT_DEG = 10.0
_SEARCH_SQL = text(
    """
    WITH hits AS (
        SELECT a.object_id, a.alias,
               CASE WHEN a.alias_norm = :q THEN 1.0
                    WHEN a.alias_norm LIKE :prefix THEN 0.9
                    ELSE similarity(a.alias_norm, :q) END AS score
        FROM object_alias a
        WHERE a.alias_norm = :q OR a.alias_norm LIKE :prefix OR a.alias_norm % :q
    ), best AS (
        SELECT DISTINCT ON (object_id) object_id, alias, score
        FROM hits ORDER BY object_id, score DESC, length(alias)
    )
    SELECT o.id, o.primary_name, o.object_type, o.constellation, o.vmag,
           best.alias AS matched_alias, best.score
    FROM best JOIN celestial_object o ON o.id = best.object_id
    ORDER BY best.score DESC, o.vmag ASC NULLS LAST, o.primary_name
    LIMIT :limit
    """
)


def search(session: Session, query: str, limit: int) -> list[s.SearchHit]:
    """Exact normalised match (score 1), then prefix (0.9), then pg_trgm similarity."""
    q = normalize(query)
    if not q:
        return []
    rows = session.execute(_SEARCH_SQL, {"q": q, "prefix": f"{q}%", "limit": limit})
    return [s.SearchHit.model_validate(dict(r._mapping)) for r in rows]


def _get(session: Session, object_id: uuid.UUID) -> CelestialObject:
    obj = session.scalar(
        select(CelestialObject)
        .where(CelestialObject.id == object_id)
        .options(selectinload(CelestialObject.aliases), selectinload(CelestialObject.source))
    )
    if obj is None:
        raise NotFoundError(f"Object {object_id} not found")
    return obj


def star_record(obj: CelestialObject) -> StarRecord:
    """The object as a StarRecord at its catalogue epoch (zero radial velocity)."""
    return StarRecord(
        ra_deg=obj.ra_deg,
        dec_deg=obj.dec_deg,
        pm_ra_cosdec_mas_yr=obj.pm_ra_mas_yr or 0.0,
        pm_dec_mas_yr=obj.pm_dec_mas_yr or 0.0,
        parallax_mas=obj.parallax_mas or 0.0,
        rv_km_s=0.0,
        epoch_tdb_jd=obj.epoch_tdb_jd,
    )


def detail(session: Session, object_id: uuid.UUID, now: datetime | None = None) -> s.ObjectDetail:
    obj = _get(session, object_id)
    now = now or datetime.now(UTC)
    jd_now = 2440587.5 + now.timestamp() / 86400.0  # UTC JD; TDB differs by ~69 s (negligible)
    pos = position_at_epoch(star_record(obj), jd_now)
    keys = sorted({a.source_key for a in obj.aliases})
    alias_sources = session.scalars(select(CatalogueSource).where(CatalogueSource.key.in_(keys)))
    return s.ObjectDetail(
        **{
            k: getattr(obj, k)
            for k in s.ObjectDetail.model_fields
            if hasattr(obj, k) and k not in ("aliases", "source", "data_class")
        },
        aliases=[s.AliasRead.model_validate(a) for a in obj.aliases],
        source=s.SourceRead.model_validate(obj.source),
        alias_sources=[s.SourceRead.model_validate(x) for x in alias_sources],
        position_now=s.EpochPosition(
            ra_deg=pos.ra_deg,
            dec_deg=pos.dec_deg,
            epoch=pos.epoch_label,
            method="rectilinear proper motion, zero radial velocity (astra_science.catalogue)",
        ),
    )


@lru_cache(maxsize=128)
def _visibility(
    eph: Ephemeris, rec: StarRecord, obs: Observer, night: date, refr: Refraction | None
) -> tuple[list[AltitudePoint], list[AltitudePoint], NightRiseSet, float | None]:
    window = night_window(obs.lon_deg, night)
    curve = altitude_curve(eph, obs, rec, *window, 5, refr)
    sun = altitude_curve(eph, obs, "sun", *window, 5, refr)
    rts = night_rise_set(eph, obs, rec, night)
    best = max_alt_while_dark(curve, sun)
    return (
        [AltitudePoint(utc=p.utc, alt_deg=p.alt_deg) for p in curve],
        [AltitudePoint(utc=p.utc, alt_deg=p.alt_deg) for p in sun],
        rts,
        best,
    )


def visibility(
    session: Session,
    eph: Ephemeris,
    site: sky.Site,
    object_id: uuid.UUID,
    night: date | None,
    refraction: RefractionParam,
) -> s.ObjectVisibilityResponse:
    obj = _get(session, object_id)
    refr = sky.refraction_model(refraction)
    night = night or current_night(eph, site.observer, datetime.now(UTC))
    window = night_window(site.observer.lon_deg, night)
    curve, sun, rts, best = _visibility(eph, star_record(obj), site.observer, night, refr)
    data = s.ObjectVisibility(
        object_id=obj.id,
        primary_name=obj.primary_name,
        night_date=night,
        window_start_utc=window[0],
        window_end_utc=window[1],
        altitude_curve=curve,
        sun_altitude_curve=sun,
        up_at_sunset=rts.up_at_sunset,
        rose_utc=rts.rose_utc,
        rise_utc=rts.rise_utc,
        transit_utc=rts.transit_utc,
        set_utc=rts.set_utc,
        transit_alt_deg=rts.transit_alt_deg,
        always_up=rts.always_up,
        never_up=rts.never_up,
        max_alt_dark_deg=best,
        up_after_dark=best is not None and best >= UP_AFTER_DARK_MIN_ALT_DEG,
    )
    frame = (
        f"catalogue ICRS position ({obj.epoch}) moved by proper motion; topocentric apparent "
        f"alt/az, refraction={sky.describe_refraction(refr)}; rise/set from the night's sunset"
    )
    return s.ObjectVisibilityResponse(
        data=data, meta=sky.build_meta(eph, site, frame, refr, window[1])
    )
