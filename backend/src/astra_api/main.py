"""FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib.metadata import version

import structlog
from fastapi import APIRouter, FastAPI

from astra_api.core.config import Settings, get_settings
from astra_api.core.db import make_engine, make_sessionmaker
from astra_api.core.errors import install_error_handlers
from astra_api.core.logging import RequestIdMiddleware, configure_logging
from astra_api.modules.locations.router import router as locations_router

API_PREFIX = "/api/v1"
APP_VERSION = version("astra")
log = structlog.get_logger()


def build_api_router() -> APIRouter:
    router = APIRouter(prefix=API_PREFIX)
    router.include_router(locations_router)
    return router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(json=settings.log_json)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = settings
        log.info("startup", version=APP_VERSION)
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
    # The engine connects lazily, so creating it here needs no database.
    app.state.sessionmaker = make_sessionmaker(make_engine(settings.database_url))
    app.add_middleware(RequestIdMiddleware)
    install_error_handlers(app)
    app.include_router(build_api_router())
    return app
