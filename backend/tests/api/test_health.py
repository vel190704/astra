"""GET /health reports DB, ephemeris and version."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection
from sqlalchemy.orm import sessionmaker

from astra_api.core.config import get_settings
from astra_api.main import APP_VERSION, create_app
from tests.ephemeris_required import require_ephemeris


def test_health_ok(client: TestClient) -> None:
    require_ephemeris()
    body = client.get("/api/v1/health").json()
    assert body == {
        "status": "ok",
        "version": APP_VERSION,
        "database": {"ok": True, "error": None},
        "ephemeris": {"loaded": True, "file": "de440s.bsp"},
    }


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
