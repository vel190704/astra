"""GET /health reports DB, ephemeris and version."""

import dataclasses
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Connection
from sqlalchemy.orm import sessionmaker

from astra_api.core.config import get_settings
from astra_api.main import APP_VERSION, create_app
from tests.ephemeris_required import require_ephemeris


def test_health_ok(client: TestClient) -> None:
    eo = require_ephemeris().earth_orientation
    body = client.get("/api/v1/health").json()
    earth = body.pop("earth_orientation")
    warnings = body.pop("warnings")
    assert body == {
        "status": "ok",
        "version": APP_VERSION,
        "database": {"ok": True, "error": None},
        "ephemeris": {"loaded": True, "file": "de440s.bsp"},
    }
    assert earth["source"].startswith("IERS finals2000A.all (astropy-iers-data ")
    assert earth["iers_data_date"] == eo.iers_data_date.isoformat()
    assert earth["predicted_until"] == eo.predicted_until.isoformat()
    assert earth["age_days"] == (datetime.now(UTC).date() - eo.iers_data_date).days
    assert earth["stale"] is (earth["age_days"] > 90)
    assert bool(warnings) is earth["stale"]


@pytest.mark.parametrize(("age_days", "stale"), [(90, False), (91, True)])
def test_health_warns_when_iers_data_old(app: FastAPI, age_days: int, stale: bool) -> None:
    with TestClient(app) as c:
        eph = app.state.ephemeris
        old = datetime.now(UTC).date() - timedelta(days=age_days)
        app.state.ephemeris = dataclasses.replace(
            eph, earth_orientation=dataclasses.replace(eph.earth_orientation, measured_until=old)
        )
        body = c.get("/api/v1/health").json()
    assert body["earth_orientation"]["stale"] is stale
    assert body["earth_orientation"]["age_days"] == age_days
    assert body["status"] == "ok"  # stale IERS data is a warning, not a failure
    assert (len(body["warnings"]) == 1) is stale
    if stale:
        assert "astropy-iers-data" in body["warnings"][0]


def test_health_degraded_without_ephemeris(db_connection: Connection, tmp_path: Path) -> None:
    settings = get_settings().model_copy(update={"data_dir": tmp_path})
    app = create_app(settings)
    app.state.sessionmaker = sessionmaker(
        bind=db_connection, join_transaction_mode="create_savepoint"
    )
    with TestClient(app) as c:
        body = c.get("/api/v1/health").json()
    assert body["status"] == "degraded"
    assert body["ephemeris"] == {"loaded": False, "file": None}
    assert body["earth_orientation"] is None
    assert body["database"]["ok"] is True


def test_health_degraded_without_database(tmp_path: Path) -> None:
    settings = get_settings().model_copy(
        update={"data_dir": tmp_path, "database_url": "postgresql+psycopg://x:y@127.0.0.1:1/none"}
    )
    with TestClient(create_app(settings)) as c:
        body = c.get("/api/v1/health").json()
    assert body["status"] == "degraded"
    assert body["database"] == {"ok": False, "error": "OperationalError"}


@pytest.mark.parametrize("path", ["/api/v1/openapi.json", "/api/v1/docs"])
def test_docs_served(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 200
