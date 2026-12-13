"""Equipment CRUD and derived setups (optics values are the hand-calculated ones)."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

URL = "/api/v1/equipment"
SCOPE = {
    "name": "150/1200 Newtonian",
    "kind": "reflector",
    "aperture_mm": 150,
    "focal_length_mm": 1200,
}
EP25 = {"name": "Plossl 25", "focal_length_mm": 25, "afov_deg": 52}


def _post(client: TestClient, kind: str, body: dict[str, Any]) -> dict[str, Any]:
    resp = client.post(f"{URL}/{kind}", json=body)
    assert resp.status_code == 201, resp.text
    out: dict[str, Any] = resp.json()
    return out


@pytest.mark.parametrize(
    ("kind", "body", "patch"),
    [
        ("telescopes", SCOPE, {"mount": "Dobsonian"}),
        ("eyepieces", EP25, {"afov_deg": 50}),
        ("barlows", {"name": "2x Barlow", "factor": 2}, {"factor": 2.5}),
        ("cameras", {"name": "IMX571", "pixel_um": 3.76, "width_px": 6248, "height_px": 4176},
         {"notes": "cooled"}),
        ("filters", {"name": "UHC", "band": "UHC"}, {"band": "UHC-S"}),
    ],
)  # fmt: skip
def test_crud_round_trip(
    client: TestClient, kind: str, body: dict[str, Any], patch: dict[str, Any]
) -> None:
    item = _post(client, kind, body)
    assert client.get(f"{URL}/{kind}").json()[0]["id"] == item["id"]
    changed = client.patch(f"{URL}/{kind}/{item['id']}", json=patch).json()
    assert all(changed[k] == v for k, v in patch.items())
    assert client.get(f"{URL}/{kind}/{item['id']}").json() == changed
    assert client.delete(f"{URL}/{kind}/{item['id']}").status_code == 204
    assert client.get(f"{URL}/{kind}/{item['id']}").status_code == 404


def test_duplicate_name_is_409(client: TestClient) -> None:
    _post(client, "eyepieces", EP25)
    resp = client.post(f"{URL}/eyepieces", json=EP25)
    assert resp.status_code == 409
    assert "already exists" in resp.json()["detail"]


@pytest.mark.parametrize(
    ("kind", "body"),
    [
        ("telescopes", {**SCOPE, "aperture_mm": 0}),
        ("telescopes", {**SCOPE, "kind": "spyglass"}),
        ("eyepieces", {**EP25, "afov_deg": 130}),
        ("cameras", {"name": "x", "pixel_um": 3.76, "width_px": 0, "height_px": 10}),
    ],
)
def test_invalid_values_are_422(client: TestClient, kind: str, body: dict[str, Any]) -> None:
    assert client.post(f"{URL}/{kind}", json=body).status_code == 422


def test_patch_cannot_null_a_required_field(client: TestClient) -> None:
    scope = _post(client, "telescopes", SCOPE)
    assert (
        client.patch(f"{URL}/telescopes/{scope['id']}", json={"aperture_mm": None}).status_code
        == 422
    )


def test_setups_compute_optics(client: TestClient) -> None:
    scope = _post(client, "telescopes", SCOPE)
    _post(client, "eyepieces", EP25)
    _post(client, "barlows", {"name": "2x Barlow", "factor": 2})
    _post(
        client, "cameras", {"name": "IMX571", "pixel_um": 3.76, "width_px": 6248, "height_px": 4176}
    )
    body = client.get(f"{URL}/setups").json()
    plain = next(v for v in body["visual"] if v["barlow_id"] is None)
    assert plain["data_class"] == "derived"
    assert plain["label"] == "150/1200 Newtonian + Plossl 25"
    assert plain["magnification"] == 48.0
    assert plain["true_fov_deg"] == pytest.approx(1.0833333333333333)
    assert plain["exit_pupil_mm"] == 3.125
    assert plain["focal_ratio"] == 8.0
    assert plain["max_useful_magnification"] == 300.0
    assert plain["warnings"] == []
    barlowed = next(v for v in body["visual"] if v["barlow_id"] is not None)
    assert barlowed["magnification"] == 96.0
    cam = body["imaging"][0]
    assert cam["telescope_id"] == scope["id"]
    assert cam["image_scale_arcsec_per_px"] == pytest.approx(206.26480624709636 * 3.76 / 1200)
