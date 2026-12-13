"""Observation history: one filtered query shared by the list, the CSV and the PDF export."""

from collections.abc import Sequence

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from astra_api.modules.catalogue.models import CelestialObject
from astra_api.modules.journal import schemas as s
from astra_api.modules.journal.models import Observation, ObservingSession
from astra_science.bodies import MOON, PLANETS, SUN

MAX_ROWS = 5000


def _query(f: s.HistoryFilter) -> Select[tuple[Observation, ObservingSession]]:
    q = (
        select(Observation, ObservingSession)
        .join(ObservingSession, ObservingSession.id == Observation.session_id)
        .outerjoin(CelestialObject, CelestialObject.id == Observation.object_id)
    )
    if f.status != "all":
        q = q.where(Observation.status == f.status)
    if f.object_type == "planet":
        q = q.where(Observation.body.in_(tuple(PLANETS)))
    elif f.object_type in (MOON, SUN):
        q = q.where(Observation.body == f.object_type)
    elif f.object_type is not None:
        q = q.where(CelestialObject.object_type == f.object_type)
    if f.night_from is not None:
        q = q.where(ObservingSession.night_date >= f.night_from)
    if f.night_to is not None:
        q = q.where(ObservingSession.night_date <= f.night_to)
    if f.location_id is not None:
        q = q.where(ObservingSession.location_id == f.location_id)
    for col in ("telescope_id", "eyepiece_id", "camera_id"):
        value = getattr(f, col)
        if value is not None:
            q = q.where(getattr(Observation, col) == value)
    return q.order_by(
        ObservingSession.night_date.desc(),
        Observation.observed_at_utc.desc().nulls_last(),
        Observation.created_at.desc(),
    ).limit(MAX_ROWS)


def find(session: Session, f: s.HistoryFilter) -> Sequence[tuple[Observation, ObservingSession]]:
    return [(o, night) for o, night in session.execute(_query(f)).tuples()]


def object_types(session: Session) -> list[str]:
    """Types present in the journal: catalogue types plus planet/moon/sun, sorted."""
    catalogue = session.scalars(
        select(CelestialObject.object_type)
        .join(Observation, Observation.object_id == CelestialObject.id)
        .distinct()
    )
    bodies = session.scalars(
        select(Observation.body).where(Observation.body.is_not(None)).distinct()
    )
    kinds = {"planet" if b in PLANETS else b for b in bodies if b}
    return sorted(set(catalogue) | kinds)
