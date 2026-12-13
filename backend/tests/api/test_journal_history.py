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


# ----------------------------------------------------------------- exports


def _jpeg() -> bytes:
    import io

    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (40, 30), (200, 200, 180)).save(out, "JPEG")
    return out.getvalue()


@pytest.fixture
def with_details(
    client: TestClient, journal_data: dict[str, str], app: Any, tmp_path: Any
) -> dict[str, str]:
    """Conditions, notes, conclusions and a photo on the M42 entry."""
    app.state.blob_root = tmp_path
    m42 = next(o for o in _ok(client.get(f"{API}/observations")) if o["target"]["name"] == "M42")
    _ok(
        client.patch(
            f"{API}/sessions/{m42['session_id']}",
            json={"seeing_antoniadi": 2, "sqm_mag_arcsec2": 19.1},
        )
    )
    _ok(
        client.patch(
            f"{API}/observations/{m42['id']}",
            json={"description": "Trapezium, four stars", "conclusions": "Darker site"},
        )
    )
    photo = _ok(
        client.post(
            f"{API}/observations/{m42['id']}/media",
            files={"file": ("m42.jpg", _jpeg())},
            data={"caption": "eyepiece"},
        ),
        201,
    )
    return {"photo": photo["media"][0]["blob"]["sha256"]}


def test_csv_export_with_data_classes(client: TestClient, with_details: dict[str, str]) -> None:
    import io

    import pandas as pd

    resp = client.get(f"{API}/observations/export", params={"format": "csv"})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert 'filename="astra-observations-' in resp.headers["content-disposition"]
    text = resp.text
    assert "# data_class measured: seeing_antoniadi, transparency, nelm, sqm_mag_arcsec2" in text
    assert "# data_class derived: magnification" in text
    assert "# data_class catalogue: target_vmag" in text
    frame = pd.read_csv(io.StringIO(text), comment="#")
    assert list(frame["target"]) == ["Moon", "M45", "Jupiter", "M42"]
    m42 = frame[frame["target"] == "M42"].iloc[0]
    assert m42["seeing_antoniadi"] == 2
    assert m42["seeing_antoniadi_method"] == "visual_estimate"
    assert m42["sqm_mag_arcsec2_method"] == "sqm_meter"
    assert m42["description"] == "Trapezium, four stars"
    assert m42["conclusions"] == "Darker site"
    assert m42["photos_sha256"] == with_details["photo"]
    assert m42["magnification"] != m42["magnification"]  # telescope only: NaN (no eyepiece)
    assert m42["equipment"] == "80/400"
    assert m42["target_frame_epoch"].startswith("ICRS")
    # Filters apply to the export too.
    planets = client.get(f"{API}/observations/export", params={"object_type": "planet"}).text
    assert list(pd.read_csv(io.StringIO(planets), comment="#")["target"]) == ["Jupiter"]


def test_pdf_export(client: TestClient, with_details: dict[str, str], db_session: Session) -> None:
    from astra_api.modules.journal import export
    from astra_api.modules.journal.schemas import HistoryFilter

    resp = client.get(f"{API}/observations/export", params={"format": "pdf"})
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content.startswith(b"%PDF-")

    f = HistoryFilter()
    root = client.app.state.blob_root  # type: ignore[attr-defined]
    html = export.to_html(
        db_session, root, export.rows(db_session, f), f, datetime(2026, 12, 10, tzinfo=UTC)
    )
    assert "Night of 2026-12-01 · Chennai" in html
    assert 'What I saw</div><div class="text">Trapezium, four stars' in html
    assert 'Conclusions</div><div class="text">Darker site' in html
    assert '<span class="dc" title="measured">M</span> visual estimate' in html
    assert with_details["photo"][:12] in html
    assert f"/{with_details['photo'][:2]}/{with_details['photo']}" in html  # embedded from blobs

    from weasyprint import HTML

    pages = HTML(string=html, base_url=str(root)).render().pages
    assert len(pages) >= 1
