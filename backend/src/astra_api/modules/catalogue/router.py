"""GET /objects/search, /objects/{id}, /objects/{id}/visibility. Thin router."""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from astra_api.core.db import get_session
from astra_api.core.errors import problem_responses
from astra_api.modules.catalogue import service
from astra_api.modules.catalogue.schemas import (
    ObjectDetail,
    ObjectVisibilityResponse,
    SearchHit,
)
from astra_api.modules.sky import service as sky
from astra_api.modules.sky.schemas import RefractionParam

router = APIRouter(prefix="/objects", tags=["objects"], responses=problem_responses(404, 422))
SessionDep = Annotated[Session, Depends(get_session)]


@router.get("/search", response_model=list[SearchHit], operation_id="searchObjects")
def search_objects(
    session: SessionDep,
    q: Annotated[str, Query(min_length=1, max_length=100, description="Name or designation")],
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
) -> list[SearchHit]:
    return service.search(session, q, limit)


@router.get("/{object_id}", response_model=ObjectDetail, operation_id="getObject")
def get_object(object_id: uuid.UUID, session: SessionDep) -> ObjectDetail:
    return service.detail(session, object_id)


@router.get(
    "/{object_id}/visibility",
    response_model=ObjectVisibilityResponse,
    operation_id="getObjectVisibility",
    responses=problem_responses(503),
)
def get_object_visibility(
    object_id: uuid.UUID,
    request: Request,
    session: SessionDep,
    location_id: Annotated[uuid.UUID | None, Query()] = None,
    night_date: Annotated[date | None, Query(alias="date")] = None,
    refraction: Annotated[RefractionParam, Query()] = "standard",
) -> ObjectVisibilityResponse:
    eph = sky.require_ephemeris(request.app.state.ephemeris)
    site = sky.resolve_site(session, location_id)
    return service.visibility(session, eph, site, object_id, night_date, refraction)
