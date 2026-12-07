"""GET /sky/map: everything on the sky map transformed to alt/az at one instant.

All vertices (stars, deep-sky objects, constellation lines/borders/labels, Milky Way)
go through ``astra_science.skymap.altaz_many`` (one vectorised call per epoch group).
Stars and DSOs below -2 deg are dropped; polylines are dropped only when every vertex is
below the horizon, so the client can clip segments that cross it. Values are rounded to
0.01 deg (36 arcsec) for drawing. Results are memoised per (site, minute, mag limit,
refraction, catalogue load).
"""

from datetime import UTC, datetime
from functools import lru_cache

import numpy as np

from astra_api.modules.sky import schemas as s
from astra_api.modules.sky import service as sky
from astra_api.modules.sky.catalogue_cache import SkyCatalogue
from astra_science.bodies import PLANETS
from astra_science.coordinates import Observer, Refraction, altaz
from astra_science.ephemeris import Ephemeris
from astra_science.magnitudes import planet_magnitude
from astra_science.skymap import altaz_many, toward
from astra_science.visibility import moon_illumination_pct

MIN_ALT_DEG = -2.0
MOON_RADIUS_KM = 1737.4


def _r(values: np.ndarray, digits: int = 2) -> list[float]:
    return [float(v) for v in np.round(values, digits)]


@lru_cache(maxsize=32)
def _compute(
    eph: Ephemeris,
    cat: SkyCatalogue,
    obs: Observer,
    at: datetime,
    mag_limit: float,
    refr: Refraction | None,
) -> s.SkyMap:
    # Stars (one catalogue epoch), brighter than the limit and above the horizon.
    pick = np.nan_to_num(cat.star_mag, nan=99.0) <= mag_limit
    alt, az = altaz_many(
        eph,
        obs,
        at,
        cat.star_ra[pick],
        cat.star_dec[pick],
        refr,
        cat.star_pm_ra[pick],
        cat.star_pm_dec[pick],
        cat.star_plx[pick],
        cat.star_epoch_tdb_jd,
    )
    up = alt >= MIN_ALT_DEG
    hips = cat.star_hip[pick][up]
    bv = cat.star_bv[pick][up]
    stars = s.MapStars(
        hip=[int(h) for h in hips],
        alt_deg=_r(alt[up]),
        az_deg=_r(az[up]),
        mag=_r(cat.star_mag[pick][up]),
        bv=[None if np.isnan(b) else round(float(b), 2) for b in bv],
        names={str(h): cat.star_names[int(h)] for h in hips if int(h) in cat.star_names},
    )

    # Static J2000 geometry and DSOs in one call (no proper motion at map precision).
    chunks: list[np.ndarray] = [np.array([[d["ra"], d["dec"]] for d in cat.dsos]).reshape(-1, 2)]
    chunks += [p for _, polys in cat.lines for p in polys]
    chunks += cat.borders
    chunks += [np.array([[ra, dec]]) for _, _, ra, dec in cat.labels]
    chunks += [r for _, rings in cat.milky_way for r in rings]
    allpts = np.concatenate(chunks) if chunks else np.empty((0, 2))
    galt, gaz = altaz_many(eph, obs, at, allpts[:, 0], allpts[:, 1], refr)
    pieces = iter(np.split(np.column_stack([gaz, galt]), np.cumsum([len(c) for c in chunks])[:-1]))

    dso_pts = next(pieces)
    keep = [i for i, (_, a) in enumerate(dso_pts) if a >= MIN_ALT_DEG]
    dsos = s.MapDsos(
        id=[cat.dsos[i]["id"] for i in keep],
        name=[cat.dsos[i]["name"] for i in keep],
        type=[cat.dsos[i]["type"] for i in keep],
        mag=[cat.dsos[i]["mag"] for i in keep],
        size_arcmin=[cat.dsos[i]["size_arcmin"] for i in keep],
        alt_deg=[round(float(dso_pts[i][1]), 2) for i in keep],
        az_deg=[round(float(dso_pts[i][0]), 2) for i in keep],
    )

    def flat(poly: np.ndarray) -> list[float] | None:
        if not (poly[:, 1] >= 0).any():
            return None
        return _r(poly.reshape(-1))

    lines = []
    for cid, polys in cat.lines:
        kept = [f for f in (flat(next(pieces)) for _ in polys) if f]
        if kept:
            lines.append(s.MapLine(id=cid, polylines=kept))
    borders = [f for f in (flat(next(pieces)) for _ in cat.borders) if f]
    labels = []
    for cid, name, _, _ in cat.labels:
        a_z, a_l = next(pieces)[0]
        if a_l >= 0:
            labels.append(
                s.MapLabel(
                    id=cid, name=name, alt_deg=round(float(a_l), 2), az_deg=round(float(a_z), 2)
                )
            )
    milky_way = []
    for level, rings in cat.milky_way:
        kept = [f for f in (flat(next(pieces)) for _ in rings) if f]
        if kept:
            milky_way.append(s.MapMilkyWay(level=level, rings=kept))

    planets = []
    for name, key in PLANETS.items():
        p = altaz(eph, key, at, obs, refr)
        planets.append(
            s.MapBody(
                name=name,
                alt_deg=round(p.alt_deg, 4),
                az_deg=round(p.az_deg, 4),
                mag=planet_magnitude(eph, name, at).v_mag,
            )
        )
    sun = altaz(eph, "sun", at, obs, refr)
    moon = altaz(eph, "moon", at, obs, refr)
    limb_az, limb_alt = toward(moon.az_deg, moon.alt_deg, sun.az_deg, sun.alt_deg, 1.0)
    moon_km = (moon.distance_au or 0.0) * 149_597_870.7
    return s.SkyMap(
        at_utc=at,
        mag_limit=mag_limit,
        stars=stars,
        planets=planets,
        sun=s.MapBody(
            name="sun", alt_deg=round(sun.alt_deg, 4), az_deg=round(sun.az_deg, 4), mag=None
        ),
        moon=s.MapMoon(
            alt_deg=round(moon.alt_deg, 4),
            az_deg=round(moon.az_deg, 4),
            illumination_pct=moon_illumination_pct(eph, at, obs),
            angular_diameter_deg=float(np.degrees(2 * np.arcsin(MOON_RADIUS_KM / moon_km))),
            limb_alt_deg=round(limb_alt, 4),
            limb_az_deg=round(limb_az, 4),
        ),
        dsos=dsos,
        constellation_lines=lines,
        constellation_borders=borders,
        constellation_labels=labels,
        milky_way=milky_way,
    )


def sky_map(
    eph: Ephemeris,
    cat: SkyCatalogue,
    site: sky.Site,
    at: datetime | None,
    mag_limit: float,
    refraction: s.RefractionParam,
) -> s.SkyMapResponse:
    refr = sky.refraction_model(refraction)
    at = (at or datetime.now(UTC)).astimezone(UTC).replace(second=0, microsecond=0)
    data = _compute(eph, cat, site.observer, at, mag_limit, refr)
    frame = (
        "topocentric apparent alt/az (azimuth from north through east), "
        f"refraction={sky.describe_refraction(refr)}; stars at their Hipparcos epoch moved "
        "by proper motion; constellation geometry and DSOs J2000 (d3-celestial, OpenNGC); "
        "values rounded to 0.01 deg; instant rounded down to the minute"
    )
    return s.SkyMapResponse(data=data, meta=sky.build_meta(eph, site, frame, refr, at))
