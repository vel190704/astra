"""HTTP routes for observing locations. Thin: validation in schemas, rules in service."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from astra_api.core.db import get_session
from astra_api.core.errors import problem_responses
from astra_api.modules.locations import service
from astra_api.modules.locations.schemas import LocationCreate, LocationRead, LocationUpdate

router = APIRouter(
    prefix="/locations", tags=["locations"], responses=problem_responses(404, 409, 422)
)
SessionDep = Annotated[Session, Depends(get_session)]


@router.get("", response_model=list[LocationRead], operation_id="listLocations")
def list_locations(session: SessionDep) -> list[LocationRead]:
    return [LocationRead.model_validate(x) for x in service.list_locations(session)]


@router.get("/{location_id}", response_model=LocationRead, operation_id="getLocation")
def get_location(location_id: uuid.UUID, session: SessionDep) -> LocationRead:
    return LocationRead.model_validate(service.get_location(session, location_id))


@router.post(
    "",
    response_model=LocationRead,
    status_code=status.HTTP_201_CREATED,
    operation_id="createLocation",
)
def create_location(body: LocationCreate, session: SessionDep) -> LocationRead:
    return LocationRead.model_validate(service.create_location(session, body))


@router.patch("/{location_id}", response_model=LocationRead, operation_id="updateLocation")
def update_location(
    location_id: uuid.UUID, body: LocationUpdate, session: SessionDep
) -> LocationRead:
    return LocationRead.model_validate(service.update_location(session, location_id, body))


@router.delete(
    "/{location_id}", status_code=status.HTTP_204_NO_CONTENT, operation_id="deleteLocation"
)
def delete_location(location_id: uuid.UUID, session: SessionDep) -> Response:
    service.delete_location(session, location_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
