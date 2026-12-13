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
from astra_api.integrations.open_meteo import OpenMeteo
from astra_api.modules.equipment import service as equipment_service
from astra_api.modules.sky import map_service, service, targets_service
from astra_api.modules.sky.catalogue_cache import SkyCatalogue
from astra_api.modules.sky.schemas import (
    RefractionParam,
    SkyEventsResponse,
    SkyMapResponse,
    SkyPlanetsResponse,
    SkySummaryResponse,
    SkyWeatherResponse,
    TargetsTonightResponse,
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


def _sky_catalogue(request: Request, session: Session) -> SkyCatalogue:
    """The map catalogue loaded at startup, or loaded now if it was built since."""
    cat: SkyCatalogue | None = request.app.state.sky_catalogue
    if cat is None:
        cat = service.load_map_catalogue(session, request.app.state.settings)
        request.app.state.sky_catalogue = cat
    return cat


@router.get("/map", response_model=SkyMapResponse, operation_id="getSkyMap")
def sky_map(
    request: Request,
    session: SessionDep,
    location_id: LocationParam = None,
    at: Annotated[datetime | None, Query(description="UTC instant; default: now")] = None,
    mag_limit: Annotated[
        float, Query(ge=0, le=6.5, description="Faintest star drawn (V); catalogue goes to 6.5")
    ] = 6.0,
    refraction: Refraction = "standard",
) -> SkyMapResponse:
    eph = _eph(request)
    cat = _sky_catalogue(request, session)
    site = service.resolve_site(session, location_id)
    return map_service.sky_map(eph, cat, site, at, mag_limit, refraction)


def _weather(request: Request) -> OpenMeteo:
    meteo: OpenMeteo = request.app.state.weather
    return meteo


NightDate = Annotated[
    date | None, Query(alias="date", description="Local date of the evening; default: tonight")
]


@router.get("/weather", response_model=SkyWeatherResponse, operation_id="getSkyWeather")
def sky_weather(
    request: Request,
    session: SessionDep,
    location_id: LocationParam = None,
    night_date: NightDate = None,
) -> SkyWeatherResponse:
    eph = _eph(request)
    site = service.resolve_site(session, location_id)
    return targets_service.weather(eph, _weather(request), site, night_date)


@router.get(
    "/targets/tonight", response_model=TargetsTonightResponse, operation_id="getTargetsTonight"
)
def targets_tonight(
    request: Request,
    session: SessionDep,
    location_id: LocationParam = None,
    night_date: NightDate = None,
    aperture_mm: Annotated[
        float, Query(ge=1, le=2000, description="Aperture; 7 = naked eye, 50 = binoculars")
    ] = 7.0,
    limit: Annotated[int, Query(ge=1, le=200)] = 20,
    telescope_id: Annotated[
        uuid.UUID | None,
        Query(description="Score for this telescope's aperture (overrides aperture_mm)"),
    ] = None,
    eyepiece_id: Annotated[
        uuid.UUID | None, Query(description="Shown with its optics; does not change the score")
    ] = None,
) -> TargetsTonightResponse:
    eph = _eph(request)
    site = service.resolve_site(session, location_id)
    equipment = (
        equipment_service.equipment_used(session, telescope_id, eyepiece_id)
        if telescope_id is not None
        else None
    )
    if equipment is not None:
        aperture_mm = equipment["aperture_mm"]
    return targets_service.targets_tonight(
        session,
        eph,
        _weather(request),
        site,
        night_date,
        aperture_mm,
        site.nelm,
        limit,
        equipment=equipment,
    )
