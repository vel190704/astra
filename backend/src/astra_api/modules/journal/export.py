"""Exports of the observation history: CSV (pandas) and PDF (Jinja2 + WeasyPrint).

Both come from the same rows (history.find with the same filters). Every scientific column
has a declared data class (COLUMN_CLASS): catalogue values from the catalogue, derived optics
and snapshot values, and measured (observed) conditions with their method. Personal notes and
conclusions stay separate columns. Photos are referenced by their SHA-256 (the blob store).
"""

import io
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pandas as pd
from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.orm import Session

from astra_api.core import storage
from astra_api.modules.catalogue.models import CelestialObject
from astra_api.modules.journal import history
from astra_api.modules.journal import schemas as s
from astra_api.modules.journal.models import Blob, Observation, ObservationMedia, ObservingSession
from astra_api.modules.locations.models import Location

# Data class of every exported value column (columns not listed are identifiers or text).
COLUMN_CLASS: dict[str, str] = {
    "target_vmag": "catalogue",
    "target_ra_deg": "catalogue",
    "target_dec_deg": "catalogue",
    "magnification": "derived",
    "exit_pupil_mm": "derived",
    "true_fov_deg": "derived",
    "image_scale_arcsec_per_px": "derived",
    "seeing_antoniadi": "measured",
    "transparency": "measured",
    "nelm": "measured",
    "sqm_mag_arcsec2": "measured",
    "sun_alt_deg_at_start": "derived",
    "moon_alt_deg_at_start": "derived",
    "moon_illumination_topocentric_pct": "derived",
    "forecast_cloud_dark_pct": "derived",
}
MEASURED = ("seeing_antoniadi", "transparency", "nelm", "sqm_mag_arcsec2")
TEMPLATES = Path(__file__).parent / "templates"


def _snapshot_values(night: ObservingSession) -> dict[str, Any]:
    snap = night.snapshot or {}
    forecast = (snap.get("forecast") or {}).get("summary") or {}
    return {
        "sun_alt_deg_at_start": (snap.get("sun") or {}).get("alt_deg"),
        "moon_alt_deg_at_start": (snap.get("moon") or {}).get("alt_deg"),
        "moon_illumination_topocentric_pct": (snap.get("moon") or {}).get(
            "illumination_topocentric_pct"
        ),
        "forecast_cloud_dark_pct": forecast.get("mean_cloud_dark_pct")
        if forecast.get("available")
        else None,
        "forecast_note": forecast.get("reason") or snap.get("forecast_absent_reason") or "",
        "snapshot_computed_after_the_night": snap.get("after_the_night") if snap else None,
    }


def _body_type(body: str | None) -> str:
    return body if body in ("moon", "sun") else "planet"


def rows(session: Session, f: s.HistoryFilter) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for o, night in history.find(session, f):
        loc = session.get(Location, night.location_id)
        obj = session.get(CelestialObject, o.object_id) if o.object_id else None
        optics = o.optics or {}
        media = list(
            session.scalars(
                select(ObservationMedia.blob_sha256).where(
                    ObservationMedia.observation_id == o.id, ObservationMedia.role == "raw"
                )
            )
        )
        row: dict[str, Any] = {
            "night_date": night.night_date.isoformat(),
            "location": loc.name if loc else "",
            "observed_at_utc": o.observed_at_utc.isoformat() if o.observed_at_utc else "",
            "status": o.status,
            "kind": o.kind,
            "target": obj.primary_name if obj else (o.body or "").title(),
            "target_type": obj.object_type if obj else _body_type(o.body),
            "target_catalogue_key": obj.catalogue_key if obj else "",
            "target_ra_deg": obj.ra_deg if obj else None,
            "target_dec_deg": obj.dec_deg if obj else None,
            "target_frame_epoch": f"{obj.frame} {obj.epoch}" if obj else "",
            "target_vmag": obj.vmag if obj else None,
            "equipment": optics.get("label", ""),
            "magnification": optics.get("magnification"),
            "exit_pupil_mm": optics.get("exit_pupil_mm"),
            "true_fov_deg": optics.get("true_fov_deg"),
            "image_scale_arcsec_per_px": optics.get("image_scale_arcsec_per_px"),
        }
        for m in MEASURED:
            row[m] = getattr(night, m)
            row[f"{m}_method"] = getattr(night, f"{m}_method") or ""
        row |= _snapshot_values(night)
        row |= {
            "description": o.description,
            "conclusions": o.conclusions,
            "photos_sha256": ";".join(media),
            "observation_id": str(o.id),
            "session_id": str(night.id),
        }
        out.append(row)
    return out


def _filters_text(f: s.HistoryFilter) -> str:
    parts = [f"{k}={v}" for k, v in f.model_dump(mode="json").items() if v is not None]
    return ", ".join(parts)


def to_csv(records: list[dict[str, Any]], f: s.HistoryFilter, now: datetime) -> str:
    """CSV with a commented preamble (read with ``pd.read_csv(path, comment="#")``)."""
    classes: dict[str, list[str]] = {}
    for col, dc in COLUMN_CLASS.items():
        classes.setdefault(dc, []).append(col)
    preamble = [
        "# ASTRA observation export",
        f"# generated_at_utc: {now.isoformat()}",
        f"# astra: {version('astra')}",
        f"# filters: {_filters_text(f)}",
        "# times: UTC (ISO 8601); target RA/Dec: catalogue frame and epoch (target_frame_epoch)",
        *(f"# data_class {dc}: {', '.join(cols)}" for dc, cols in classes.items()),
        "# measured = observed by an instrument or by the observer; *_method says how",
        "# description = personal visual notes; conclusions are separate",
    ]
    columns = list(records[0]) if records else ["night_date", "target"]
    frame = pd.DataFrame.from_records(records, columns=columns)
    buf = io.StringIO()
    buf.write("\n".join(preamble) + "\n")
    frame.to_csv(buf, index=False, lineterminator="\n")
    return buf.getvalue()


def _photos(session: Session, root: Path, o: Observation) -> list[dict[str, str]]:
    """Displayable photos (display copies, or raw images a PDF can embed) as file URIs."""
    rows_ = session.execute(
        select(ObservationMedia, Blob)
        .join(Blob, Blob.sha256 == ObservationMedia.blob_sha256)
        .where(ObservationMedia.observation_id == o.id)
    ).tuples()
    media = list(rows_)
    copied = {b.derived_from_sha256 for _, b in media if b.derived_from_sha256}
    out = []
    for m, b in media:
        if b.sha256 in copied or b.mime == "image/heic":
            continue
        path = storage.blob_path(root, b.sha256)
        if path.exists():
            out.append({"uri": path.as_uri(), "caption": m.caption, "sha256": b.sha256})
    return out


def to_html(
    session: Session, root: Path, records: list[dict[str, Any]], f: s.HistoryFilter, now: datetime
) -> str:
    """The PDF's HTML: one section per night (conditions and snapshot), then each observation
    with its values badged by data class, notes and conclusions apart, and photos."""
    nights: dict[str, dict[str, Any]] = {}
    for r in records:
        night = nights.setdefault(r["session_id"], {"first": r, "observations": []})
        o = session.get(Observation, r["observation_id"])
        night["observations"].append({**r, "photos": _photos(session, root, o) if o else []})
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape())
    return env.get_template("journal_export.html.j2").render(
        nights=list(nights.values()),
        classes=COLUMN_CLASS,
        filters=_filters_text(f),
        generated=now.strftime("%Y-%m-%d %H:%M UTC"),
        astra_version=version("astra"),
        count=len(records),
    )


def to_pdf(
    session: Session, root: Path, records: list[dict[str, Any]], f: s.HistoryFilter, now: datetime
) -> bytes:
    """A4 PDF of ``to_html`` rendered by WeasyPrint (photos embedded from the blob store)."""
    from weasyprint import HTML  # imported lazily: it loads Pango through cffi

    html = to_html(session, root, records, f, now)
    pdf: bytes = HTML(string=html, base_url=str(root)).write_pdf()
    return pdf


def utc_now() -> datetime:
    return datetime.now(UTC)
