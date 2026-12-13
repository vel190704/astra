"""Equipment CRUD (one generic implementation for the five kinds) and derived setups."""

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from astra_api.core.db import Base
from astra_api.core.errors import ConflictError, NotFoundError
from astra_api.modules.equipment import schemas as s
from astra_api.modules.equipment.models import Barlow, Camera, Eyepiece, Telescope
from astra_science import optics


def list_all[M: Base](session: Session, model: type[M]) -> list[M]:
    return list(session.scalars(select(model).order_by(func.lower(model.name))))  # type: ignore[attr-defined]


def get[M: Base](session: Session, model: type[M], item_id: uuid.UUID) -> M:
    item = session.get(model, item_id)
    if item is None:
        raise NotFoundError(f"{model.__tablename__} {item_id} not found")
    return item


def create[M: Base](session: Session, model: type[M], data: dict[str, Any]) -> M:
    item = model(**data)
    session.add(item)
    _commit(session, model, data.get("name"))
    session.refresh(item)
    return item


def update[M: Base](
    session: Session, model: type[M], item_id: uuid.UUID, changes: dict[str, Any]
) -> M:
    item = get(session, model, item_id)
    for field, value in changes.items():
        if value is None and field not in ("mount",):
            raise ValueError(f"{field} cannot be null")
        setattr(item, field, value)
    _commit(session, model, changes.get("name"))
    session.refresh(item)
    return item


def delete[M: Base](session: Session, model: type[M], item_id: uuid.UUID) -> None:
    session.delete(get(session, model, item_id))
    _commit(session, model, None)


def _commit(session: Session, model: type[Base], name: str | None) -> None:
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        what = model.__tablename__
        if name is not None:
            raise ConflictError(f"A {what} named {name!r} already exists.") from exc
        raise ConflictError(f"The change conflicts with existing data ({what}).") from exc


def setups(session: Session) -> s.SetupsRead:
    """Every telescope with every eyepiece (no Barlow, then each Barlow) and every camera."""
    telescopes = list_all(session, Telescope)
    eyepieces = list_all(session, Eyepiece)
    barlows: list[Barlow | None] = [None, *list_all(session, Barlow)]
    cameras = list_all(session, Camera)
    visual = []
    for t in telescopes:
        for e in eyepieces:
            for b in barlows:
                factor = b.factor if b else 1.0
                v = optics.visual_setup(
                    t.aperture_mm, t.focal_length_mm, e.focal_length_mm, e.afov_deg, factor
                )
                label = f"{t.name} + {e.name}" + (f" + {b.name}" if b else "")
                visual.append(
                    s.VisualSetupRead(
                        telescope_id=t.id,
                        eyepiece_id=e.id,
                        barlow_id=b.id if b else None,
                        label=label,
                        aperture_mm=t.aperture_mm,
                        magnification=v.magnification,
                        true_fov_deg=v.true_fov_deg,
                        exit_pupil_mm=v.exit_pupil_mm,
                        focal_ratio=v.focal_ratio,
                        max_useful_magnification=v.max_useful_magnification,
                        min_useful_magnification=v.min_useful_magnification,
                        warnings=list(v.warnings),
                    )
                )
    imaging = [
        s.CameraSetupRead(
            telescope_id=t.id,
            camera_id=c.id,
            label=f"{t.name} + {c.name}",
            image_scale_arcsec_per_px=optics.image_scale_arcsec_per_px(
                c.pixel_um, t.focal_length_mm
            ),
            fov_width_deg=optics.sensor_fov_deg(c.width_px, c.pixel_um, t.focal_length_mm),
            fov_height_deg=optics.sensor_fov_deg(c.height_px, c.pixel_um, t.focal_length_mm),
        )
        for t in telescopes
        for c in cameras
    ]
    return s.SetupsRead(visual=visual, imaging=imaging)


def equipment_used(
    session: Session, telescope_id: uuid.UUID, eyepiece_id: uuid.UUID | None
) -> dict[str, Any]:
    """Aperture and optics of a telescope (+ eyepiece), for scoring tonight's targets."""
    t = get(session, Telescope, telescope_id)
    out: dict[str, Any] = {
        "telescope_id": t.id,
        "eyepiece_id": None,
        "label": t.name,
        "aperture_mm": t.aperture_mm,
        "magnification": None,
        "exit_pupil_mm": None,
        "true_fov_deg": None,
    }
    if eyepiece_id is not None:
        e = get(session, Eyepiece, eyepiece_id)
        v = optics.visual_setup(t.aperture_mm, t.focal_length_mm, e.focal_length_mm, e.afov_deg)
        out |= {
            "eyepiece_id": e.id,
            "label": f"{t.name} + {e.name}",
            "magnification": v.magnification,
            "exit_pupil_mm": v.exit_pupil_mm,
            "true_fov_deg": v.true_fov_deg,
        }
    return out
