"""The sky map's static data, loaded once (app lifespan) and kept in memory.

- Stars with ``map_visible`` (Hipparcos V <= 6.5) and deep-sky objects worth drawing
  (every Messier object, plus NGC/IC with V or B <= 10) from the catalogue tables.
- d3-celestial GeoJSON: constellation lines, boundary segments, label positions (J2000).
- The Milky Way outline (5 brightness levels), simplified with RDP at
  ``MILKY_WAY_TOLERANCE_DEG``: decorative only, and it cuts ~30k vertices to a few
  thousand so every slider step stays light.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from astra_api.modules.catalogue.models import CelestialObject, ObjectAlias
from astra_science.skymap import geojson_lon_to_ra_deg, simplify_ring

MILKY_WAY_TOLERANCE_DEG = 0.3
DSO_MAG_LIMIT = 10.0
LABEL_MAG_LIMIT = 2.5  # stars bright enough to get their name drawn


@dataclass(frozen=True)
class GeometryPaths:
    lines: Path
    borders: Path
    constellations: Path
    milky_way: Path

    @classmethod
    def in_dir(cls, directory: Path) -> "GeometryPaths":
        return cls(
            lines=directory / "constellations.lines.json",
            borders=directory / "constellations.borders.json",
            constellations=directory / "constellations.json",
            milky_way=directory / "mw.json",
        )


@dataclass(frozen=True, eq=False)  # hashed by identity: one cache entry set per load
class SkyCatalogue:
    star_hip: np.ndarray
    star_ra: np.ndarray
    star_dec: np.ndarray
    star_pm_ra: np.ndarray
    star_pm_dec: np.ndarray
    star_plx: np.ndarray
    star_mag: np.ndarray
    star_bv: np.ndarray
    star_epoch_tdb_jd: float
    star_names: dict[int, str]  # proper names of stars bright enough to label
    dsos: list[dict[str, Any]]  # id, name, type, mag, size_arcmin, ra, dec
    lines: list[tuple[str, list[np.ndarray]]]  # (IAU id, polylines as (n, 2) [ra, dec])
    borders: list[np.ndarray]
    labels: list[tuple[str, str, float, float]]  # id, name, ra, dec
    milky_way: list[tuple[int, list[np.ndarray]]]  # (level 1..5, rings)
    counts: dict[str, int] = field(default_factory=dict)


def _read(path: Path) -> Any:
    data = json.loads(path.read_text(encoding="utf-8"))
    data.pop("_attribution", None)
    return data


def _polylines(geometry: dict[str, Any]) -> list[np.ndarray]:
    coords = geometry["coordinates"]
    kind = geometry["type"]
    if kind == "LineString":
        rings = [coords]
    elif kind in ("MultiLineString", "Polygon"):
        rings = coords
    elif kind == "MultiPolygon":
        rings = [r for poly in coords for r in poly]
    else:
        raise ValueError(f"unsupported geometry {kind}")
    out = []
    for ring in rings:
        arr = np.asarray(ring, dtype=float)
        out.append(np.column_stack([geojson_lon_to_ra_deg(arr[:, 0]), arr[:, 1]]))
    return out


def load_sky_catalogue(session: Session, geometry: GeometryPaths) -> SkyCatalogue:
    stars = session.execute(
        select(
            CelestialObject.hip,
            CelestialObject.ra_deg,
            CelestialObject.dec_deg,
            CelestialObject.pm_ra_mas_yr,
            CelestialObject.pm_dec_mas_yr,
            CelestialObject.parallax_mas,
            CelestialObject.vmag,
            CelestialObject.b_v,
            CelestialObject.epoch_tdb_jd,
            CelestialObject.primary_name,
        )
        .where(CelestialObject.map_visible, CelestialObject.object_type == "star")
        .order_by(CelestialObject.vmag)
    ).all()
    epochs = {r.epoch_tdb_jd for r in stars}
    if len(epochs) > 1:
        raise ValueError(f"map stars must share one epoch, got {sorted(epochs)}")
    proper = set(
        session.scalars(
            select(ObjectAlias.alias).where(ObjectAlias.kind == "proper_name").distinct()
        )
    )
    names = {
        int(r.hip): r.primary_name
        for r in stars
        if r.vmag is not None and r.vmag <= LABEL_MAG_LIMIT and r.primary_name in proper
    }
    mag = func.coalesce(CelestialObject.vmag, CelestialObject.bmag)
    dso_rows = session.execute(
        select(CelestialObject).where(
            CelestialObject.object_type != "star",
            or_(CelestialObject.primary_name.op("~")(r"^M[0-9]+$"), mag <= DSO_MAG_LIMIT),
        )
    ).scalars()
    dsos = [
        {
            "id": str(o.id),
            "name": o.primary_name,
            "type": o.object_type,
            "mag": o.vmag if o.vmag is not None else o.bmag,
            "size_arcmin": o.size_major_arcmin,
            "ra": o.ra_deg,
            "dec": o.dec_deg,
        }
        for o in dso_rows
    ]

    def col(name: str) -> np.ndarray:
        return np.array(
            [getattr(r, name) if getattr(r, name) is not None else np.nan for r in stars],
            dtype=float,
        )

    lines = [(f["id"], _polylines(f["geometry"])) for f in _read(geometry.lines)["features"]]
    borders = [p for f in _read(geometry.borders)["features"] for p in _polylines(f["geometry"])]
    labels = [
        (
            f["id"],
            f["properties"]["name"],
            float(geojson_lon_to_ra_deg(f["geometry"]["coordinates"][0])),
            float(f["geometry"]["coordinates"][1]),
        )
        for f in _read(geometry.constellations)["features"]
    ]
    milky_way = []
    raw_mw = 0
    for f in _read(geometry.milky_way)["features"]:
        level = int(str(f["id"]).removeprefix("ol"))
        rings = _polylines(f["geometry"])
        raw_mw += sum(len(r) for r in rings)
        simplified = [np.asarray(simplify_ring(r.tolist(), MILKY_WAY_TOLERANCE_DEG)) for r in rings]
        milky_way.append((level, simplified))
    return SkyCatalogue(
        star_hip=col("hip").astype(int) if stars else np.empty(0, dtype=int),
        star_ra=col("ra_deg"),
        star_dec=col("dec_deg"),
        star_pm_ra=col("pm_ra_mas_yr"),
        star_pm_dec=col("pm_dec_mas_yr"),
        star_plx=col("parallax_mas"),
        star_mag=col("vmag"),
        star_bv=col("b_v"),
        star_epoch_tdb_jd=next(iter(epochs)) if epochs else 2451545.0,
        star_names=names,
        dsos=dsos,
        lines=lines,
        borders=borders,
        labels=labels,
        milky_way=milky_way,
        counts={
            "stars": len(stars),
            "dsos": len(dsos),
            "milky_way_vertices_raw": raw_mw,
            "milky_way_vertices": sum(len(r) for _, rings in milky_way for r in rings),
        },
    )
