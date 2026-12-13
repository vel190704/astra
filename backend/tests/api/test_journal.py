"""Journal API: sessions with the start snapshot, observations (exactly one target, frozen
optics, notes apart from conclusions), tonight's plan, media blobs and the NELM suggestion.

"Now" is pinned to 2026-12-06 16:00 UTC (21:30 in Chennai: the night of 6 December); Open-Meteo
is mocked; blobs go to a temporary directory."""

import io
import stat
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pillow_heif
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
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
def journal(
    client: TestClient, app: FastAPI, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> TestClient:
    require_ephemeris()
    app.state.blob_root = tmp_path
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


def _jpeg(color: tuple[int, int, int] = (200, 10, 10)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (8, 6), color).save(out, "JPEG")
    return out.getvalue()


def _heic() -> bytes:
    out = io.BytesIO()
    pillow_heif.from_pillow(Image.new("RGB", (64, 48), (10, 200, 10))).save(out, quality=80)
    return out.getvalue()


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
    assert snap["after_the_night"] is False
    assert snap["forecast_absent_reason"] is None

    assert journal.post(f"{API}/sessions/{s['id']}/start").status_code == 409
    ended = _ok(journal.post(f"{API}/sessions/{s['id']}/end"))
    assert ended["status"] == "ended"
    assert journal.post(f"{API}/sessions/{s['id']}/end").status_code == 409


def test_offline_snapshot_says_no_forecast(journal: TestClient) -> None:
    s = _ok(journal.post(f"{API}/sessions", json={}), 201)
    snap = _ok(journal.post(f"{API}/sessions/{s['id']}/start"))["snapshot"]
    assert snap["forecast"]["summary"]["available"] is False
    assert "offline" in snap["forecast"]["summary"]["reason"]


def test_past_night_snapshot_is_computed_without_a_forecast(
    journal: TestClient,
    cloudy: None,  # noqa: F811 (a forecast would be available: it must not be used)
) -> None:
    past = _ok(journal.post(f"{API}/sessions", json={"night_date": "2026-11-20"}), 201)
    url = f"{API}/sessions/{past['id']}"
    # "Start now" on a past night's session is refused with what to do instead.
    refused = journal.post(f"{url}/start")
    assert refused.status_code == 409
    assert "give the time the session started" in refused.json()["detail"]
    assert journal.post(f"{url}/start", json={"at_utc": "2026-11-22T16:00:00Z"}).status_code == 422

    at = datetime(2026, 11, 20, 15, 30, tzinfo=UTC)  # 21:00 in Chennai
    started = _ok(journal.post(f"{url}/start", json={"at_utc": "2026-11-20T15:30:00Z"}))
    snap = started["snapshot"]
    assert started["start_utc"] == "2026-11-20T15:30:00Z"
    assert snap["taken_at_utc"] == "2026-11-20T15:30:00Z"
    assert snap["computed_at_utc"] == "2026-12-06T16:00:00Z"
    assert snap["after_the_night"] is True
    assert snap["forecast"] is None
    assert snap["forecast_absent_reason"] == "logged after the night; no forecast archived"
    eph = require_ephemeris()
    assert snap["sun"]["alt_deg"] == pytest.approx(altaz(eph, "sun", at, CHENNAI).alt_deg)
    assert snap["moon"]["illumination_geocentric_pct"] == pytest.approx(
        moon_illumination_pct(eph, at)
    )
    assert snap["moon"]["illumination_topocentric_pct"] == pytest.approx(
        moon_illumination_pct(eph, at, CHENNAI)
    )
    assert snap["twilight"]["dark_window"]

    early = journal.post(f"{url}/end", json={"at_utc": "2026-11-20T15:00:00Z"})
    assert early.status_code == 422  # before the start
    ended = _ok(journal.post(f"{url}/end", json={"at_utc": "2026-11-20T19:00:00Z"}))
    assert ended["end_utc"] == "2026-11-20T19:00:00Z"


def test_past_snapshot_is_deterministic(journal: TestClient) -> None:
    from astra_api.modules.journal.service import take_snapshot
    from astra_api.modules.locations.models import Location

    loc = Location(lat_deg=13.0827, lon_deg=80.2707, elevation_m=6.0)
    at = datetime(2026, 11, 20, 15, 30, tzinfo=UTC)
    eph = require_ephemeris()
    meteo = journal.app.state.weather  # type: ignore[attr-defined]
    one = take_snapshot(eph, meteo, loc, at.date(), at, NOW).model_dump(exclude={"software"})
    two = take_snapshot(eph, meteo, loc, at.date(), at, NOW).model_dump(exclude={"software"})
    assert one == two


def test_future_start_is_refused(journal: TestClient) -> None:
    s = _ok(journal.post(f"{API}/sessions", json={}), 201)
    resp = journal.post(f"{API}/sessions/{s['id']}/start", json={"at_utc": "2026-12-06T18:00:00Z"})
    assert resp.status_code == 422
    assert "in the future" in resp.json()["detail"]


def test_conditions_are_observed_values_with_a_method(journal: TestClient) -> None:
    s = _ok(journal.post(f"{API}/sessions", json={}), 201)
    url = f"{API}/sessions/{s['id']}"
    body = {"seeing_antoniadi": 2, "transparency": 4, "nelm": 4.6, "sqm_mag_arcsec2": 18.9}
    got = _ok(journal.patch(url, json=body))["conditions"]

    def m(value: float, method: str) -> dict[str, Any]:
        return {"data_class": "measured", "value": value, "method": method}

    assert got == {
        "seeing_antoniadi": m(2, "visual_estimate"),
        "transparency": m(4, "visual_estimate"),
        "nelm": m(4.6, "visual_estimate"),
        "sqm_mag_arcsec2": m(18.9, "sqm_meter"),
    }
    # NELM derived from a meter reading, say: the method alone can change...
    got = _ok(journal.patch(url, json={"nelm_method": "instrument"}))["conditions"]
    assert got["nelm"] == m(4.6, "instrument")
    # ...and survives a new value given without a method.
    assert _ok(journal.patch(url, json={"nelm": 4.8}))["conditions"]["nelm"] == m(4.8, "instrument")
    cleared = _ok(journal.patch(url, json={"sqm_mag_arcsec2": None}))["conditions"]
    assert cleared["sqm_mag_arcsec2"] is None
    assert journal.patch(url, json={"sqm_mag_arcsec2_method": "sqm_meter"}).status_code == 422
    for bad in [
        {"seeing_antoniadi": 6},
        {"transparency": 0},
        {"nelm": 9},
        {"notes": None},
        {"nelm_method": "guess"},
    ]:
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

    future = journal.patch(
        f"{API}/observations/{o['id']}", json={"observed_at_utc": "2026-12-06T16:10:00Z"}
    )
    assert future.status_code == 422  # 10 min after "now": not observed yet
    assert "in the future" in future.json()["detail"]
    late = journal.patch(
        f"{API}/observations/{o['id']}", json={"observed_at_utc": "2026-12-05T16:00:00Z"}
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


# ----------------------------------------------------------------- media


def _observation(journal: TestClient) -> str:
    return str(_ok(journal.post(f"{API}/observations/plan", json={"body": "moon"}), 201)["id"])


def test_jpeg_upload_is_an_immutable_display_only_blob(journal: TestClient, tmp_path: Path) -> None:
    oid = _observation(journal)
    url = f"{API}/observations/{oid}/media"
    data = _jpeg()
    o = _ok(journal.post(url, files={"file": ("moon.jpg", data)}, data={"caption": "x"}), 201)
    [m] = o["media"]
    assert m["role"] == "raw"
    assert m["caption"] == "x"
    blob = m["blob"]
    assert blob["mime"] == "image/jpeg"
    assert blob["display_only"] is True
    path = tmp_path / blob["sha256"][:2] / blob["sha256"]
    assert path.read_bytes() == data
    assert stat.S_IMODE(path.stat().st_mode) == 0o444
    got = journal.get(blob["url"])
    assert got.content == data
    assert got.headers["content-type"] == "image/jpeg"
    assert journal.post(url, files={"file": ("again.jpg", data)}).status_code == 409

    # Unlinking keeps the blob; deleting the observation keeps it too.
    after = _ok(journal.delete(f"{url}/{m['id']}"))
    assert after["media"] == []
    assert path.exists()


def test_heic_gets_a_linked_jpeg_display_copy(journal: TestClient) -> None:
    oid = _observation(journal)
    o = _ok(
        journal.post(f"{API}/observations/{oid}/media", files={"file": ("IMG_0001.HEIC", _heic())}),
        201,
    )
    raw, display = sorted(o["media"], key=lambda m: m["role"], reverse=True)
    assert raw["role"] == "raw"
    assert raw["blob"]["mime"] == "image/heic"
    assert display["role"] == "display"
    assert display["blob"]["mime"] == "image/jpeg"
    assert display["blob"]["original_filename"] == "IMG_0001.jpg"
    assert display["blob"]["derived_from_sha256"] == raw["blob"]["sha256"]
    with Image.open(io.BytesIO(journal.get(display["blob"]["url"]).content)) as img:
        assert img.size == (64, 48)
    # Unlinking the original removes its display copy's link as well.
    assert _ok(journal.delete(f"{API}/observations/{oid}/media/{raw['id']}"))["media"] == []


def test_unsupported_and_unknown_files(journal: TestClient) -> None:
    oid = _observation(journal)
    resp = journal.post(f"{API}/observations/{oid}/media", files={"file": ("a.jpg", b"GIF89a")})
    assert resp.status_code == 415  # the name says JPEG; the bytes say GIF
    assert journal.get(f"{API}/blobs/{'0' * 64}").status_code == 404
    assert journal.get(f"{API}/blobs/..%2F..%2Fetc").status_code == 404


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
