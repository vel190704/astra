"""GET /health — database reachability, ephemeris state and app version."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from astra_api.core.db import get_session
from astra_api.modules.health.schemas import DatabaseStatus, EphemerisStatus, Health

router = APIRouter(tags=["health"])


@router.get("/health", response_model=Health, operation_id="getHealth")
def health(request: Request, session: Annotated[Session, Depends(get_session)]) -> Health:
    try:
        session.execute(text("SELECT 1"))
        database = DatabaseStatus(ok=True)
    except SQLAlchemyError as exc:
        database = DatabaseStatus(ok=False, error=type(exc).__name__)

    eph = request.app.state.ephemeris
    ephemeris = EphemerisStatus(loaded=eph is not None, file=eph.file_name if eph else None)
    status = "ok" if database.ok and ephemeris.loaded else "degraded"
    return Health(
        status=status, version=request.app.version, database=database, ephemeris=ephemeris
    )
