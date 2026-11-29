"""Location CRUD and the exactly-one-default invariant."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, text

URL = "/api/v1/locations"
PUNE = {
    "name": "Pune",
    "lat_deg": 18.52,
    "lon_deg": 73.86,
    "elevation_m": 560,
    "tz": "Asia/Kolkata",
}


def _defaults(client: TestClient) -> list[str]:
    return [x["name"] for x in client.get(URL).json() if x["is_default"]]


def _create(client: TestClient, **overrides: Any) -> dict[str, Any]:
    resp = client.post(URL, json={**PUNE, **overrides})
    assert resp.status_code == 201, resp.text
    body: dict[str, Any] = resp.json()
    return body


def _assert_conflict(resp: Any) -> None:
    assert resp.status_code == 409
    assert resp.headers["content-type"].startswith("application/problem+json")
    assert resp.json()["type"] == "/problems/conflict"


def test_list_contains_seeded_default(client: TestClient) -> None:
    rows = client.get(URL).json()
    assert [r["name"] for r in rows] == ["Chennai"]
    assert rows[0]["is_default"] is True
    assert rows[0]["tz"] == "Asia/Kolkata"


def test_create_get_update_delete(client: TestClient) -> None:
    created = _create(client, bortle=7)
    assert created["is_default"] is False
    assert created["bortle"] == 7

    assert client.get(f"{URL}/{created['id']}").json()["name"] == "Pune"

    patched = client.patch(f"{URL}/{created['id']}", json={"elevation_m": 570, "bortle": None})
    assert patched.status_code == 200
    assert patched.json()["elevation_m"] == 570
    assert patched.json()["bortle"] is None
    assert patched.json()["lat_deg"] == 18.52  # untouched

    assert client.delete(f"{URL}/{created['id']}").status_code == 204
    assert client.get(f"{URL}/{created['id']}").status_code == 404


def test_create_as_default_moves_default(client: TestClient) -> None:
    _create(client, is_default=True)
    assert _defaults(client) == ["Pune"]


def test_patch_sets_default(client: TestClient) -> None:
    pune = _create(client)
    assert client.patch(f"{URL}/{pune['id']}", json={"is_default": True}).status_code == 200
    assert _defaults(client) == ["Pune"]


def test_first_location_becomes_default(client: TestClient, db_connection: Connection) -> None:
    db_connection.execute(text("DELETE FROM location"))
    assert _create(client)["is_default"] is True


def test_cannot_unset_default(client: TestClient) -> None:
    chennai = client.get(URL).json()[0]
    _assert_conflict(client.patch(f"{URL}/{chennai['id']}", json={"is_default": False}))
    assert _defaults(client) == ["Chennai"]


def test_cannot_delete_default(client: TestClient) -> None:
    chennai = client.get(URL).json()[0]
    _assert_conflict(client.delete(f"{URL}/{chennai['id']}"))


def test_duplicate_name_conflicts(client: TestClient) -> None:
    _assert_conflict(client.post(URL, json={**PUNE, "name": "Chennai"}))
    pune = _create(client)
    _assert_conflict(client.patch(f"{URL}/{pune['id']}", json={"name": "Chennai"}))


def test_missing_location_is_404(client: TestClient) -> None:
    resp = client.get(f"{URL}/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404
    assert resp.json()["type"] == "/problems/not-found"


@pytest.mark.parametrize(
    "bad",
    [
        {"lat_deg": 91},
        {"lon_deg": -181},
        {"tz": "Mars/Olympus_Mons"},
        {"bortle": 10},
        {"nelm": -1},
        {"name": "   "},
        {"unexpected": 1},
    ],
)
def test_create_validation(client: TestClient, bad: dict[str, Any]) -> None:
    resp = client.post(URL, json={**PUNE, **bad})
    assert resp.status_code == 422
    assert resp.json()["type"] == "/problems/validation-error"


def test_patch_rejects_null_required_field(client: TestClient) -> None:
    pune = _create(client)
    assert client.patch(f"{URL}/{pune['id']}", json={"lat_deg": None}).status_code == 422
