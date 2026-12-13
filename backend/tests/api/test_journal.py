"""Journal API: sessions with the start snapshot, observations (exactly one target, frozen
optics, notes apart from conclusions), tonight's plan, and the NELM suggestion.

"Now" is pinned to 2026-12-06 16:00 UTC (21:30 in Chennai: the night of 6 December); Open-Meteo
is mocked."""

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from astra_api.modules.catalogue.models import CelestialObject
from astra_api.modules.journal import service as journal_service
from astra_api.modules.journal.models import Observation
from astra_science.coordinates import Observer, altaz
from astra_science.visibility import moon_illumination_pct
from tests.api.test_targets_api import catalogue, cloudy  # noqa: F401 (fixtures)
from tests.ephemeris_required import require_ephemeris

API = "/api/v1"
NOW = datetime(2026, 12, 6, 16, 0, tzinfo=UTC)
CHENNAI = Observer(lat_deg=13.0827, lon_deg=80.2707, elevation_m=6)


@pytest.fixture
def journal(client: TestClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    require_ephemeris()
    monkeypatch.setattr(journal_service, "utc_now", lambda: NOW)
    return client


def _ok(resp: Any, code: int = 200) -> dict[str, Any]:
    assert resp.status_code == code, resp.text
    body: dict[str, Any] = resp.json()
    return body


def _m42(db_session: Session) -> str:
    obj = db_session.scalar(select(CelestialObject).where(CelestialObject.primary_name == "M42"))
    assert obj is not None
    return str(obj.id)


# ----------------------------------------------------------------- sessions


def test_session_lifecycle_and_snapshot(journal: TestClient, cloudy: None) -> None:  # noqa: F811
    s = _ok(journal.post(f"{API}/sessions", json={}), 201)
    assert s["night_date"] == "2026-12-06"
    assert s["status"] == "planned"
    assert s["snapshot"] is None
    assert journal.post(f"{API}/sessions", json={}).status_code == 409  # one per night

    started = _ok(journal.post(f"{API}/sessions/{s['id']}/start"))
    assert started["status"] == "active"
    assert started["start_utc"] == "2026-12-06T16:00:00Z"
    snap = started["snapshot"]
    eph = require_ephemeris()
    # Each part states its data class and equals the validated science functions.
    assert snap["sun"]["data_class"] == "derived"
    assert snap["sun"]["alt_deg"] == pytest.approx(altaz(eph, "sun", NOW, CHENNAI).alt_deg)
    assert snap["sun"]["alt_deg"] < -18  # 21:30 local: astronomical night
    assert snap["moon"]["illumination_topocentric_pct"] == pytest.approx(
        moon_illumination_pct(eph, NOW, CHENNAI)
    )
    assert snap["moon"]["illumination_geocentric_pct"] == pytest.approx(
        moon_illumination_pct(eph, NOW)
    )
    assert snap["twilight"]["data_class"] == "derived"
    assert snap["twilight"]["dark_window"]
    forecast = snap["forecast"]["summary"]
    assert forecast["data_class"] == "derived"
    assert forecast["source"] == "open-meteo"
    assert forecast["model_run_utc"] == "2026-12-12T18:00:00Z"
    assert forecast["mean_cloud_dark_pct"] == pytest.approx(25.0)
    assert snap["forecast"]["hours"]
    assert snap["ephemeris"] == "DE440s"

    assert journal.post(f"{API}/sessions/{s['id']}/start").status_code == 409
    ended = _ok(journal.post(f"{API}/sessions/{s['id']}/end"))
    assert ended["status"] == "ended"
    assert journal.post(f"{API}/sessions/{s['id']}/end").status_code == 409


def test_offline_snapshot_says_no_forecast(journal: TestClient) -> None:
    s = _ok(journal.post(f"{API}/sessions", json={}), 201)
    snap = _ok(journal.post(f"{API}/sessions/{s['id']}/start"))["snapshot"]
    assert snap["forecast"]["summary"]["available"] is False
    assert "offline" in snap["forecast"]["summary"]["reason"]


def test_only_tonights_session_can_start(journal: TestClient) -> None:
    past = _ok(journal.post(f"{API}/sessions", json={"night_date": "2026-11-20"}), 201)
    resp = journal.post(f"{API}/sessions/{past['id']}/start")
    assert resp.status_code == 409
    assert "not now" in resp.json()["detail"]


def test_conditions_are_measured_and_validated(journal: TestClient) -> None:
    s = _ok(journal.post(f"{API}/sessions", json={}), 201)
    url = f"{API}/sessions/{s['id']}"
    body = {"seeing_antoniadi": 2, "transparency": 4, "nelm": 4.6, "sqm_mag_arcsec2": 18.9}
    got = _ok(journal.patch(url, json=body))["conditions"]
    assert got == {"data_class": "measured", **body}
    assert (
        _ok(journal.patch(url, json={"sqm_mag_arcsec2": None}))["conditions"]["sqm_mag_arcsec2"]
        is None
    )
    for bad in [{"seeing_antoniadi": 6}, {"transparency": 0}, {"nelm": 9}, {"notes": None}]:
        assert journal.patch(url, json=bad).status_code == 422, bad


# ----------------------------------------------------------------- observations


def test_exactly_one_target(journal: TestClient, catalogue: None, db_session: Session) -> None:  # noqa: F811
    sid = _ok(journal.post(f"{API}/sessions", json={}), 201)["id"]
    m42 = _m42(db_session)
    for bad in [{}, {"object_id": m42, "body": "moon"}, {"body": "pluto"}]:
        resp = journal.post(f"{API}/observations", json={"session_id": sid, **bad})
        assert resp.status_code == 422, bad
    # The database enforces it too.
    db_session.add(Observation(session_id=sid, object_id=None, body=None))
    with pytest.raises(IntegrityError, match="exactly_one_target"):
        db_session.flush()


def test_log_with_frozen_optics_and_separate_notes(
    journal: TestClient,
    catalogue: None,  # noqa: F811
    db_session: Session,
) -> None:
    sid = _ok(journal.post(f"{API}/sessions", json={}), 201)["id"]
    scope = _ok(
        journal.post(
            f"{API}/equipment/telescopes",
            json={
                "name": "150/1200",
                "kind": "reflector",
                "aperture_mm": 150,
                "focal_length_mm": 1200,
            },
        ),
        201,
    )
    ep = _ok(
        journal.post(
            f"{API}/equipment/eyepieces",
            json={"name": "25 mm", "focal_length_mm": 25, "afov_deg": 52},
        ),
        201,
    )
    o = _ok(
        journal.post(
            f"{API}/observations",
            json={
                "session_id": sid,
                "object_id": _m42(db_session),
                "status": "logged",
                "telescope_id": scope["id"],
                "eyepiece_id": ep["id"],
                "description": "Trapezium split, nebulosity to the south.",
                "conclusions": "Needs a darker night.",
            },
        ),
        201,
    )
    assert o["observed_at_utc"] == "2026-12-06T16:00:00Z"  # logged without a time: now
    assert o["target"]["name"] == "M42"
    assert o["description"] == "Trapezium split, nebulosity to the south."
    assert o["conclusions"] == "Needs a darker night."
    assert o["optics"]["data_class"] == "derived"
    assert o["optics"]["magnification"] == 48
    assert o["optics"]["exit_pupil_mm"] == 3.125
    assert o["optics"]["inputs"]["eyepiece_focal_mm"] == 25

    # Editing the profile later does not rewrite the logged optics.
    journal.patch(f"{API}/equipment/eyepieces/{ep['id']}", json={"focal_length_mm": 10})
    assert _ok(journal.get(f"{API}/observations/{o['id']}"))["optics"]["magnification"] == 48

    late = journal.patch(
        f"{API}/observations/{o['id']}", json={"observed_at_utc": "2026-12-08T16:00:00Z"}
    )
    assert late.status_code == 422
    assert "outside the night" in late.json()["detail"]


def test_planet_target_and_plan_is_idempotent(journal: TestClient) -> None:
    first = journal.post(f"{API}/observations/plan", json={"body": "jupiter"})
    assert first.status_code == 201
    again = journal.post(f"{API}/observations/plan", json={"body": "jupiter"})
    assert again.status_code == 200
    assert again.json()["id"] == first.json()["id"]
    o = first.json()
    assert o["status"] == "planned"
    assert o["observed_at_utc"] is None
    assert o["target"] == {
        "object_id": None,
        "body": "jupiter",
        "name": "Jupiter",
        "obj_type": "planet",
    }
    sessions = _ok(journal.get(f"{API}/sessions"))
    assert [(x["night_date"], x["planned_count"]) for x in sessions] == [("2026-12-06", 1)]


# ----------------------------------------------------------------- NELM suggestion


def test_nelm_suggestion_needs_three_sessions(journal: TestClient) -> None:
    loc = _ok(journal.get(f"{API}/locations"))[0]
    url = f"{API}/sessions/nelm-suggestion"
    for i, nelm in enumerate([4.2, 4.5]):
        sid = _ok(journal.post(f"{API}/sessions", json={"night_date": f"2026-11-0{i + 1}"}), 201)
        journal.patch(f"{API}/sessions/{sid['id']}", json={"nelm": nelm})
    two = _ok(journal.get(url, params={"location_id": loc["id"]}))
    assert two["sessions_with_nelm"] == 2
    assert two["suggest"] is False
    sid = _ok(journal.post(f"{API}/sessions", json={"night_date": "2026-11-03"}), 201)
    journal.patch(f"{API}/sessions/{sid['id']}", json={"nelm": 4.4})
    three = _ok(journal.get(url, params={"location_id": loc["id"]}))
    assert three["median_nelm"] == pytest.approx(4.4)
    assert three["suggest"] is (loc["nelm"] is None or abs(loc["nelm"] - 4.4) >= 0.1)
    assert _ok(journal.get(f"{API}/locations/{loc['id']}"))["nelm"] == loc["nelm"]  # not applied
