"""Location business rules. Invariant: when any location exists, exactly one is the default.

The database's partial unique index guarantees *at most one* default; this service
guarantees *at least one* by refusing to unset or delete the current default."""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from astra_api.core.errors import ConflictError, NotFoundError
from astra_api.modules.locations.models import Location
from astra_api.modules.locations.schemas import LocationCreate, LocationUpdate


def list_locations(session: Session) -> list[Location]:
    stmt = select(Location).order_by(Location.is_default.desc(), func.lower(Location.name))
    return list(session.scalars(stmt))


def get_location(session: Session, location_id: uuid.UUID) -> Location:
    location = session.get(Location, location_id)
    if location is None:
        raise NotFoundError(f"Location {location_id} not found")
    return location


def get_default_location(session: Session) -> Location:
    location = session.scalar(select(Location).where(Location.is_default))
    if location is None:
        raise NotFoundError("No default location is set; create one first.")
    return location


def create_location(session: Session, data: LocationCreate) -> Location:
    _ensure_name_free(session, data.name)
    is_first = session.scalar(select(func.count()).select_from(Location)) == 0
    location = Location(**data.model_dump())
    if data.is_default or is_first:
        _clear_default(session)
        location.is_default = True
    session.add(location)
    _commit(session)
    session.refresh(location)
    return location


def update_location(session: Session, location_id: uuid.UUID, data: LocationUpdate) -> Location:
    location = get_location(session, location_id)
    changes = data.changes()

    new_name = changes.get("name")
    if new_name is not None and new_name != location.name:
        _ensure_name_free(session, new_name)

    make_default = changes.pop("is_default", None)
    if make_default is False and location.is_default:
        raise ConflictError(
            "This is the default location; set another location as default instead."
        )
    if make_default and not location.is_default:
        _clear_default(session)
        location.is_default = True

    for field, value in changes.items():
        setattr(location, field, value)
    _commit(session)
    session.refresh(location)
    return location


def delete_location(session: Session, location_id: uuid.UUID) -> None:
    location = get_location(session, location_id)
    if location.is_default:
        raise ConflictError("Cannot delete the default location; set another default first.")
    session.delete(location)
    _commit(session)


def _ensure_name_free(session: Session, name: str) -> None:
    if session.scalar(select(Location.id).where(Location.name == name)) is not None:
        raise ConflictError(f"A location named {name!r} already exists.")


def _clear_default(session: Session) -> None:
    session.execute(update(Location).where(Location.is_default).values(is_default=False))


def _commit(session: Session) -> None:
    try:
        session.commit()
    except IntegrityError as exc:  # concurrent writer won a race on name or default
        session.rollback()
        raise ConflictError("The change conflicts with an existing location.") from exc
