"""GET /sky/summary, /sky/planets, /sky/events. Thin: science lives in astra_science.

Calculation endpoints are plain ``def`` so FastAPI runs them in its threadpool.
"""

import uuid
from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from astra_api.core.db import get_session
from astra_api.core.errors import problem_responses
from astra_api.modules.sky import service
from astra_api.modules.sky.schemas import (
    RefractionParam,
    SkyEventsResponse,
    SkyPlanetsResponse,
    SkySummaryResponse,
)
from astra_science.ephemeris import Ephemeris

router = APIRouter(prefix="/sky", tags=["sky"], responses=problem_responses(404, 422, 503))
SessionDep = Annotated[Session, Depends(get_session)]
LocationParam = Annotated[
    uuid.UUID | None, Query(description="Saved location; default location if omitted")
]
Refraction = Annotated[
    RefractionParam, Query(description="Refraction for alt/az: standard (10 C, 1010 mbar)")
]


def _eph(request: Request) -> Ephemeris:
    return service.require_ephemeris(request.app.state.ephemeris)


def _cmap(request: Request) -> Any:
    return request.app.state.constellation_map


@router.get("/summary", response_model=SkySummaryResponse, operation_id="getSkySummary")
def sky_summary(
    request: Request,
    session: SessionDep,
    location_id: LocationParam = None,
    night_date: Annotated[
        date | None,
        Query(alias="date", description="Local date of the evening; default: tonight"),
    ] = None,
    refraction: Refraction = "standard",
) -> SkySummaryResponse:
    eph = _eph(request)
    site = service.resolve_site(session, location_id)
    return service.summary(eph, site, night_date, refraction)


@router.get("/planets", response_model=SkyPlanetsResponse, operation_id="getSkyPlanets")
def sky_planets(
    request: Request,
    session: SessionDep,
    location_id: LocationParam = None,
    at: Annotated[datetime | None, Query(description="UTC instant; default: now")] = None,
    refraction: Refraction = "standard",
) -> SkyPlanetsResponse:
    eph = _eph(request)
    site = service.resolve_site(session, location_id)
    return service.planets(eph, _cmap(request), site, at, refraction)


@router.get("/events", response_model=SkyEventsResponse, operation_id="getSkyEvents")
def sky_events(
    request: Request,
    session: SessionDep,
    location_id: LocationParam = None,
    from_utc: Annotated[datetime | None, Query(alias="from", description="Default: now")] = None,
    to_utc: Annotated[
        datetime | None, Query(alias="to", description="Default: from + 30 days; max 400")
    ] = None,
) -> SkyEventsResponse:
    eph = _eph(request)
    site = service.resolve_site(session, location_id)
    return service.events(eph, site, from_utc, to_utc)
