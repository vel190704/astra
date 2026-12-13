"""History filters (object type, nights, equipment, status) over a small journal."""

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from astra_api.modules.catalogue.models import CelestialObject
from astra_api.modules.journal import service as journal_service
from tests.api.test_targets_api import catalogue  # noqa: F401 (fixture)

API = "/api/v1"


def _ok(resp: Any, code: int = 200) -> Any:
    assert resp.status_code == code, resp.text
    return resp.json()


@pytest.fixture
def journal_data(
    client: TestClient,
    db_session: Session,
    catalogue: None,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, str]:
    monkeypatch.setattr(journal_service, "utc_now", lambda: datetime(2026, 12, 10, tzinfo=UTC))
    ids = {
        name: str(
            db_session.scalar(
                select(CelestialObject.id).where(CelestialObject.primary_name == name)
            )
        )
        for name in ("M42", "M45")
    }
    scope = _ok(
        client.post(
            f"{API}/equipment/telescopes",
            json={"name": "80/400", "kind": "refractor", "aperture_mm": 80, "focal_length_mm": 400},
        ),
        201,
    )
    s1 = _ok(client.post(f"{API}/sessions", json={"night_date": "2026-12-01"}), 201)["id"]
    s2 = _ok(client.post(f"{API}/sessions", json={"night_date": "2026-12-05"}), 201)["id"]

    def log(session_id: str, at: str, **target: Any) -> None:
        body = {"session_id": session_id, "status": "logged", "observed_at_utc": at, **target}
        _ok(client.post(f"{API}/observations", json=body), 201)

    log(s1, "2026-12-01T16:00:00Z", object_id=ids["M42"], telescope_id=scope["id"])
    log(s1, "2026-12-01T17:00:00Z", body="jupiter")
    log(s2, "2026-12-05T16:00:00Z", object_id=ids["M45"])
    log(s2, "2026-12-05T17:00:00Z", body="moon")
    _ok(client.post(f"{API}/observations", json={"session_id": s2, "body": "saturn"}), 201)
    return {"scope": scope["id"]}


def _names(client: TestClient, **params: Any) -> list[str]:
    return [o["target"]["name"] for o in _ok(client.get(f"{API}/observations", params=params))]


def test_history_newest_first_logged_only(client: TestClient, journal_data: dict[str, str]) -> None:
    assert _names(client) == ["Moon", "M45", "Jupiter", "M42"]
    assert _names(client, status="planned") == ["Saturn"]
    assert len(_names(client, status="all")) == 5
    rows = _ok(client.get(f"{API}/observations"))
    assert rows[0]["location_name"] == "Chennai"


def test_history_filters(client: TestClient, journal_data: dict[str, str]) -> None:
    assert _names(client, object_type="planet") == ["Jupiter"]
    assert _names(client, object_type="moon") == ["Moon"]
    assert _names(client, night_from="2026-12-02") == ["Moon", "M45"]
    assert _names(client, night_to="2026-12-01") == ["Jupiter", "M42"]
    assert _names(client, telescope_id=journal_data["scope"]) == ["M42"]
    types = _ok(client.get(f"{API}/observations/object-types"))
    assert {"planet", "moon"} <= set(types)
    assert len(types) == len(set(types))
    for t in types:
        if t not in ("planet", "moon", "sun"):
            assert _names(client, object_type=t)  # every listed type finds something
    assert client.get(f"{API}/observations", params={"status": "maybe"}).status_code == 422
