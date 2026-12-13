"""FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version
from typing import Any

import structlog
from fastapi import APIRouter, FastAPI
from fastapi.middleware.gzip import GZipMiddleware

from astra_api.core.config import Settings, get_settings
from astra_api.core.db import make_engine, make_sessionmaker
from astra_api.core.errors import install_error_handlers, use_problem_media_type
from astra_api.core.logging import RequestIdMiddleware, configure_logging
from astra_api.integrations.open_meteo import OpenMeteo
from astra_api.modules.catalogue.router import router as catalogue_router
from astra_api.modules.equipment.router import router as equipment_router
from astra_api.modules.health.router import router as health_router
from astra_api.modules.journal.router import router as journal_router
from astra_api.modules.locations.router import router as locations_router
from astra_api.modules.sky.router import router as sky_router
from astra_api.modules.sky.service import load_map_catalogue
from astra_science.coordinates import load_constellation_map
from astra_science.ephemeris import EphemerisNotFoundError, load_ephemeris

API_PREFIX = "/api/v1"
APP_VERSION = version("astra")
log = structlog.get_logger()


def build_api_router() -> APIRouter:
    router = APIRouter(prefix=API_PREFIX)
    router.include_router(health_router)
    router.include_router(locations_router)
    router.include_router(sky_router)
    router.include_router(catalogue_router)
    router.include_router(equipment_router)
    router.include_router(journal_router)
    return router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(json=settings.log_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = settings
        app.state.blob_root = settings.resolved_data_dir / "blobs"
        app.state.constellation_map = load_constellation_map()
        try:
            with app.state.sessionmaker() as session:
                app.state.sky_catalogue = load_map_catalogue(session, settings)
            log.info("sky_catalogue_loaded", **app.state.sky_catalogue.counts)
        except Exception as exc:  # start anyway; /sky/map retries and answers 503 until built
            log.warning("sky_catalogue_unavailable", detail=str(exc))
        try:
            app.state.ephemeris = load_ephemeris(settings.ephemeris_dir)
        except EphemerisNotFoundError as exc:
            # Start anyway so /health can report it; sky endpoints answer 503.
            log.warning("ephemeris_missing", detail=str(exc))
        log.info("startup", version=APP_VERSION, ephemeris=app.state.ephemeris is not None)
        yield
        log.info("shutdown")

    app = FastAPI(
        title="ASTRA API",
        version=APP_VERSION,
        lifespan=lifespan,
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.ephemeris = None
    app.state.constellation_map = None
    app.state.sky_catalogue = None
    app.state.weather = OpenMeteo(offline=settings.offline)
    # The engine connects lazily, so creating it here needs no database.
    app.state.sessionmaker = make_sessionmaker(make_engine(settings.database_url))
    app.add_middleware(RequestIdMiddleware)
    # A sky-map step is ~130 kB of JSON, ~50 kB gzipped (measured 2026-12-07, V <= 6).
    app.add_middleware(GZipMiddleware, minimum_size=2048)
    install_error_handlers(app)
    app.include_router(build_api_router())

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            app.openapi_schema = use_problem_media_type(FastAPI.openapi(app))
        return app.openapi_schema

    app.openapi = openapi  # type: ignore[method-assign]
    return app
