"""Catalogue ingest: parse the pinned source files and load them into Postgres.

Parsing is pure (files -> plain rows); loading upserts by ``catalogue_key`` so object ids
stay stable across rebuilds (M4 journal entries will reference them). Each alias records
which source it came from. Used by ``scripts/build_catalogue.py`` and by the tests (on the
committed excerpts).

Sources and formats:
- Hipparcos hip_main.dat (ESA 1997, VizieR I/239): '|'-separated; astrometry via Skyfield's
  ``hipparcos.load_dataframe``; B-V (bytes 246-251) and SpType (436-447) per the ReadMe.
- IAU-CSN.txt (WGSN): left columns at their header positions, the rest as tokens read from
  the right (one row has an empty component column).
- OpenNGC NGC.csv / addendum.csv: ';'-separated; 'Dup' rows become aliases of their
  target, 'NonEx' rows are skipped.
- d3-celestial starnames.json (Bayer, Flamsteed, HD by HIP) and constellations.json
  (IAU abbreviation -> genitive).
"""

import csv
import io
import json
import re
import uuid
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from skyfield.data import hipparcos
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from astra_api.modules.catalogue.models import CatalogueSource, CelestialObject, ObjectAlias
from astra_science.catalogue import HIPPARCOS_EPOCH_TDB_JD, J2000_TDB_JD
from astra_science.coordinates import constellations_of, load_constellation_map
from astra_science.designations import bayer_aliases, flamsteed_aliases, normalize

MAP_MAG_LIMIT = 6.5
OPENNGC_TYPES = {
    "*": "star", "**": "double_star", "*Ass": "star_association", "OCl": "open_cluster",
    "GCl": "globular_cluster", "Cl+N": "cluster_nebula", "G": "galaxy",
    "GPair": "galaxy_pair", "GTrpl": "galaxy_triplet", "GGroup": "galaxy_group",
    "PN": "planetary_nebula", "HII": "hii_region", "DrkN": "dark_nebula",
    "EmN": "emission_nebula", "Neb": "nebula", "RfN": "reflection_nebula",
    "SNR": "supernova_remnant", "Nova": "nova", "Other": "other",
}  # fmt: skip


@dataclass
class ObjectRow:
    catalogue_key: str
    source_key: str
    primary_name: str
    object_type: str
    ra_deg: float
    dec_deg: float
    epoch: str
    epoch_tdb_jd: float
    source_type: str | None = None
    pm_ra_mas_yr: float | None = None
    pm_dec_mas_yr: float | None = None
    parallax_mas: float | None = None
    vmag: float | None = None
    bmag: float | None = None
    b_v: float | None = None
    sp_type: str | None = None
    size_major_arcmin: float | None = None
    size_minor_arcmin: float | None = None
    position_angle_deg: float | None = None
    surface_brightness: float | None = None
    constellation: str | None = None
    hip: int | None = None
    map_visible: bool = False
    extra: dict[str, Any] = field(default_factory=dict)
    aliases: list[tuple[str, str, str]] = field(default_factory=list)  # (alias, kind, source)

    def add_alias(self, alias: str, kind: str, source: str) -> None:
        alias = " ".join(alias.replace("\u2009", " ").split())
        if alias and normalize(alias):
            self.aliases.append((alias, kind, source))


@dataclass
class Report:
    stars: int = 0
    stars_without_astrometry: int = 0
    dsos: int = 0
    dso_duplicates_as_aliases: int = 0
    dso_nonexistent_skipped: int = 0
    aliases: int = 0
    unmatched_dup_targets: list[str] = field(default_factory=list)


# ----------------------------------------------------------------- readers


def _lines_without_comments(path: Path) -> Iterator[str]:
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.startswith("#"):
                yield line


def _num(text: str) -> float | None:
    text = text.strip()
    return float(text) if text else None


def read_hipparcos(path: Path) -> tuple[Any, dict[int, tuple[float | None, str | None]]]:
    """Skyfield's dataframe (astrometry, V) plus {HIP: (B-V, SpType)} from byte columns."""
    raw = "".join(_lines_without_comments(path))
    df = hipparcos.load_dataframe(io.BytesIO(raw.encode()))
    extra: dict[int, tuple[float | None, str | None]] = {}
    for line in raw.splitlines():
        hip = int(line.split("|")[1])
        sp = line[435:447].strip() if len(line) > 435 else ""
        extra[hip] = (_num(line[245:251]) if len(line) > 250 else None, sp or None)
    return df, extra


@dataclass(frozen=True)
class CsnRow:
    name: str
    designation: str
    id_abbr: str  # "alf", "tet01", "80" or "_"
    id_display: str  # Greek letter (+ index), a Flamsteed number, or "_"
    con: str
    hip: int


def read_iau_csn(path: Path) -> dict[int, CsnRow]:
    """IAU-CSN rows with a HIP number, keyed by HIP."""
    out: dict[int, CsnRow] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith(("#", "$")):
            continue
        tokens = line[49:].split()
        if tokens[-1] == "*":
            tokens = tokens[:-1]
        hip_token = tokens[-5]  # ... HIP HD RA Dec Date
        if hip_token == "_":
            continue
        id_abbr, id_display, con = tokens[0], tokens[1], tokens[2]
        out[int(hip_token)] = CsnRow(
            name=line[18:36].strip(),
            designation=line[36:49].strip(),
            id_abbr=id_abbr,
            id_display=id_display,
            con=con,
            hip=int(hip_token),
        )
    return out


def read_json(path: Path) -> Any:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data.pop("_attribution", None)
    return data


def read_genitives(path: Path) -> dict[str, str]:
    return {f["id"]: f["properties"]["gen"] for f in read_json(path)["features"]}


def read_openngc(*paths: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for path in paths:
        rows += list(csv.DictReader(_lines_without_comments(path), delimiter=";"))
    return rows


# ----------------------------------------------------------------- builders


def _sexagesimal(text: str, hours: bool) -> float:
    sign = -1.0 if text.strip().startswith("-") else 1.0
    d, m, s = (abs(float(x)) for x in text.strip().lstrip("+-").split(":"))
    value = sign * (d + m / 60 + s / 3600)
    return value * 15.0 if hours else value


def _designation(name: str) -> str:
    """'NGC0224' -> 'NGC 224', 'IC0434' -> 'IC 434', 'Mel022' -> 'Mel 22', 'M040' -> 'M40'."""
    m = re.fullmatch(r"([A-Za-z]+)0*(\d+)(.*)", name)
    if not m:
        return name
    prefix, number, rest = m.groups()
    sep = "" if prefix == "M" else " "
    return f"{prefix}{sep}{number}{rest}"


def build_stars(
    hip_path: Path,
    csn_path: Path,
    starnames_path: Path,
    constellations_path: Path,
    report: Report,
) -> list[ObjectRow]:
    df, extra = read_hipparcos(hip_path)
    csn = read_iau_csn(csn_path)
    d3 = read_json(starnames_path)
    genitive = read_genitives(constellations_path)
    have = df["ra_degrees"].notna()
    report.stars_without_astrometry += int((~have).sum())
    df = df[have]
    cons = constellations_of(
        load_constellation_map(), df["ra_degrees"].to_numpy(), df["dec_degrees"].to_numpy()
    )
    rows: list[ObjectRow] = []
    for (hip, rec), con in zip(df.iterrows(), cons, strict=True):
        hip = int(hip)
        b_v, sp = extra.get(hip, (None, None))
        names = d3.get(str(hip), {})
        iau = csn.get(hip)
        row = ObjectRow(
            catalogue_key=f"hip:{hip}",
            source_key="hipparcos",
            primary_name=f"HIP {hip}",
            object_type="star",
            ra_deg=float(rec["ra_degrees"]),
            dec_deg=float(rec["dec_degrees"]),
            epoch="J1991.25",
            epoch_tdb_jd=HIPPARCOS_EPOCH_TDB_JD,
            pm_ra_mas_yr=_finite(rec["ra_mas_per_year"]),
            pm_dec_mas_yr=_finite(rec["dec_mas_per_year"]),
            parallax_mas=_finite(rec["parallax_mas"]),
            vmag=_finite(rec["magnitude"]),
            b_v=b_v,
            sp_type=sp,
            constellation=con,
            hip=hip,
        )
        row.map_visible = row.vmag is not None and row.vmag <= MAP_MAG_LIMIT
        row.add_alias(f"HIP {hip}", "hip", "hipparcos")
        star_con = names.get("c") or (iau.con if iau else con)
        gen = genitive.get(star_con)
        if iau:
            row.add_alias(iau.name, "proper_name", "iau_csn")
            if iau.id_display != "_":
                kind = "flamsteed" if iau.id_display.isdigit() else "bayer"
                for alias in bayer_aliases(iau.id_display, iau.con, genitive.get(iau.con)):
                    row.add_alias(alias, kind, "iau_csn")
                row.add_alias(f"{iau.id_abbr} {iau.con}", kind, "iau_csn")
        if names.get("name"):
            row.add_alias(names["name"], "proper_name", "d3_starnames")
        if names.get("bayer"):
            for alias in bayer_aliases(names["bayer"], star_con, gen):
                row.add_alias(alias, "bayer", "d3_starnames")
        if names.get("flam"):
            for alias in flamsteed_aliases(names["flam"], star_con, gen):
                row.add_alias(alias, "flamsteed", "d3_starnames")
        if names.get("hd"):
            row.add_alias(names["hd"], "hd", "d3_starnames")
        row.primary_name = _star_primary_name(row, iau, names, star_con)
        rows.append(row)
    report.stars += len(rows)
    return rows


def _finite(value: Any) -> float | None:
    v = float(value)
    return v if np.isfinite(v) else None


def _star_primary_name(row: ObjectRow, iau: CsnRow | None, names: dict[str, str], con: str) -> str:
    if iau:
        return iau.name
    if names.get("name"):
        return str(names["name"])
    if names.get("bayer"):
        return f"{names['bayer']} {con}"
    if names.get("flam"):
        return f"{names['flam']} {con}"
    return row.primary_name


def build_dsos(ngc_path: Path, addendum_path: Path, report: Report) -> list[ObjectRow]:
    rows: dict[str, ObjectRow] = {}
    by_number: dict[str, str] = {}  # "ngc224", "ic434", "m31" -> catalogue_key
    duplicates: list[dict[str, str]] = []
    for src, path in (("openngc", ngc_path), ("openngc_addendum", addendum_path)):
        for rec in read_openngc(path):
            if rec["Type"] == "NonEx":
                report.dso_nonexistent_skipped += 1
                continue
            if rec["Type"] == "Dup":
                duplicates.append({**rec, "_source": src})
                continue
            row = _dso_row(rec, src)
            rows[row.catalogue_key] = row
            for key in _dso_numbers(rec):
                by_number[key] = row.catalogue_key
    for dup in duplicates:
        targets = [by_number.get(k) for k in _dso_numbers(dup, include_own=False)]
        target = next((t for t in targets if t), None)
        if target is None:
            report.unmatched_dup_targets.append(dup["Name"])
            continue
        rows[target].add_alias(_designation(dup["Name"]), "duplicate", dup["_source"])
        report.dso_duplicates_as_aliases += 1
    report.dsos += len(rows)
    return list(rows.values())


def _dso_numbers(rec: dict[str, str], include_own: bool = True) -> list[str]:
    out = [normalize(rec["Name"])] if include_own else []
    if rec.get("M"):
        out.append(f"m{int(rec['M'])}")
    if rec.get("NGC"):
        out += [f"ngc{int(n)}" for n in re.findall(r"\d+", rec["NGC"])]
    if rec.get("IC"):
        out += [f"ic{int(n)}" for n in re.findall(r"\d+", rec["IC"])]
    return out


def _dso_row(rec: dict[str, str], source: str) -> ObjectRow:
    name = _designation(rec["Name"])
    messier = f"M{int(rec['M'])}" if rec.get("M") else None
    row = ObjectRow(
        catalogue_key=f"openngc:{rec['Name']}",
        source_key=source,
        primary_name=messier or name,
        object_type=OPENNGC_TYPES.get(rec["Type"], "other"),
        source_type=rec["Type"],
        ra_deg=_sexagesimal(rec["RA"], hours=True) % 360.0,
        dec_deg=_sexagesimal(rec["Dec"], hours=False),
        epoch="J2000.0",
        epoch_tdb_jd=J2000_TDB_JD,
        pm_ra_mas_yr=_num(rec.get("Pm-RA", "")),
        pm_dec_mas_yr=_num(rec.get("Pm-Dec", "")),
        parallax_mas=_num(rec.get("Pax", "")),
        vmag=_num(rec.get("V-Mag", "")),
        bmag=_num(rec.get("B-Mag", "")),
        size_major_arcmin=_num(rec.get("MajAx", "")),
        size_minor_arcmin=_num(rec.get("MinAx", "")),
        position_angle_deg=_num(rec.get("PosAng", "")),
        surface_brightness=_num(rec.get("SurfBr", "")),
        constellation=rec.get("Const") or None,
        extra={k: rec[k] for k in ("Hubble", "NED notes", "OpenNGC notes") if rec.get(k)},
    )
    if messier:
        row.add_alias(messier, "messier", source)
    if not re.fullmatch(r"M\d+", rec["Name"]):  # Messier rows already have their alias
        row.add_alias(name, name.split()[0].lower(), source)
    if rec.get("NGC"):
        for n in re.findall(r"\d+", rec["NGC"]):
            row.add_alias(f"NGC {int(n)}", "ngc", source)
    if rec.get("IC"):
        for n in re.findall(r"\d+", rec["IC"]):
            row.add_alias(f"IC {int(n)}", "ic", source)
    for common in filter(None, (c.strip() for c in rec.get("Common names", "").split(","))):
        row.add_alias(common, "common_name", source)
    for ident in filter(None, (c.strip() for c in rec.get("Identifiers", "").split(","))):
        row.add_alias(ident, "identifier", source)
    return row


# ----------------------------------------------------------------- loader


def load(session: Session, sources: Iterable[Any], rows: list[ObjectRow], report: Report) -> None:
    """Upsert sources, objects (by catalogue_key) and replace their aliases. No commit."""
    for src in sources:
        src_values = {k: getattr(src, k) for k in (
            "key", "title", "url", "sha256", "filename", "licence", "licence_url",
            "attribution", "version", "notes")}  # fmt: skip
        src_stmt = insert(CatalogueSource).values(**src_values)
        session.execute(src_stmt.on_conflict_do_update(index_elements=["key"], set_=src_values))
    columns = [c.name for c in CelestialObject.__table__.columns if c.name not in (
        "id", "created_at", "updated_at", "frame", "data_class")]  # fmt: skip
    ids: dict[str, uuid.UUID] = {}
    for chunk in _chunks(rows, 2000):
        obj_values = [{c: getattr(r, c) for c in columns} for r in chunk]
        obj_stmt = insert(CelestialObject).values(obj_values)
        upsert = obj_stmt.on_conflict_do_update(
            index_elements=["catalogue_key"],
            set_={c: obj_stmt.excluded[c] for c in columns if c != "catalogue_key"},
        ).returning(CelestialObject.id, CelestialObject.catalogue_key)
        ids.update({key: oid for oid, key in session.execute(upsert)})
    for chunk in _chunks(list(ids.values()), 5000):
        session.execute(delete(ObjectAlias).where(ObjectAlias.object_id.in_(chunk)))
    alias_rows = []
    for r in rows:
        seen: set[str] = set()
        for alias, kind, source in r.aliases:
            norm = normalize(alias)
            if norm in seen:
                continue
            seen.add(norm)
            alias_rows.append(
                {
                    "object_id": ids[r.catalogue_key],
                    "alias": alias[:120],
                    "alias_norm": norm[:120],
                    "kind": kind,
                    "source_key": source,
                }
            )
    for chunk in _chunks(alias_rows, 5000):
        session.execute(insert(ObjectAlias).values(chunk))
    report.aliases += len(alias_rows)


def stale_keys(session: Session, keep: set[str]) -> list[str]:
    """Catalogue keys in the database that this build no longer produces."""
    existing = session.scalars(select(CelestialObject.catalogue_key)).all()
    return sorted(set(existing) - keep)


def _chunks(items: list[Any], size: int) -> Iterator[list[Any]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]
