"""/sky endpoints: envelope, defaults, errors, caching, and end-to-end agreement with golden."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection
from sqlalchemy.orm import sessionmaker

from astra_api.core.config import get_settings
from astra_api.main import create_app
from astra_api.modules.sky import service
from astra_science.coordinates import STANDARD_REFRACTION, Observer, altaz
from tests.ephemeris_required import require_ephemeris
from tests.science.golden_files import load, utc

URL = "/api/v1/sky"
RTS = load("sun_moon_rts_twilight_chennai.json")


def _get(client: TestClient, path: str, **params: Any) -> dict[str, Any]:
    require_ephemeris()
    resp = client.get(f"{URL}/{path}", params=params)
    assert resp.status_code == 200, resp.text
    body: dict[str, Any] = resp.json()
    return body


def _check_meta(meta: dict[str, Any]) -> None:
    assert meta["data_class"] == "derived"
    assert meta["ephemeris"] == "DE440s"
    assert meta["location"]["name"] == "Chennai"
    assert meta["location"]["lat_deg"] == pytest.approx(13.0827)
    assert meta["ut1_source"] in {"iers-final", "iers-predicted", "skyfield-extrapolated"}
    assert (
        meta["iers_data_date"] == require_ephemeris().earth_orientation.iers_data_date.isoformat()
    )
    assert set(meta["software"]) >= {"astra", "skyfield", "astropy", "astropy-iers-data"}
    assert meta["computed_at"].endswith("Z") or "+00:00" in meta["computed_at"]


@pytest.mark.parametrize("row", RTS["rows"], ids=lambda r: r["night_date"])
def test_summary_matches_golden_end_to_end(client: TestClient, row: dict[str, Any]) -> None:
    body = _get(client, "summary", date=row["night_date"])
    _check_meta(body["meta"])
    d = body["data"]
    assert d["window_start_utc"].startswith(row["window_start_utc"][:16])
    ev = row["events"]
    for ours, key in [
        (d["sun"]["sunset_utc"], "sunset"),
        (d["sun"]["sunrise_utc"], "sunrise"),
        (d["sun"]["astronomical"]["dusk_utc"], "astronomical_dusk"),
    ]:
        assert abs((utc(ours) - utc(ev[key][0])).total_seconds()) <= RTS["tolerance_s"]
    # Moon: anchored at sunset (test_moon_night.py pins the rule). A golden moonrise after
    # sunset is the night's moonrise; the set shown is never before sunset.
    moon, sunset = d["moon"], utc(ev["sunset"][0])
    later_rises = [utc(x) for x in ev["moonrise"] if utc(x) > sunset]
    if moon["up_at_sunset"]:
        assert moon["rise_utc"] is None
        assert utc(moon["rose_utc"]) < sunset
    elif later_rises:
        assert abs((utc(moon["rise_utc"]) - later_rises[0]).total_seconds()) <= RTS["tolerance_s"]
    assert utc(moon["set_utc"]) > max(sunset, utc(moon["rise_utc"] or ev["sunset"][0]))
    assert abs(moon["illumination_topocentric_pct"] - moon["illumination_geocentric_pct"]) < 0.9


def test_summary_ut1_regime_follows_date(client: TestClient) -> None:
    eo = require_ephemeris().earth_orientation
    past = _get(client, "summary", date="2026-01-15")["meta"]
    assert past["ut1_source"] == "iers-final"
    later = eo.predicted_until.replace(year=eo.predicted_until.year + 1).isoformat()
    assert _get(client, "summary", date=later)["meta"]["ut1_source"] == "skyfield-extrapolated"


def test_summary_refraction_param(client: TestClient) -> None:
    std = _get(client, "summary", date="2026-12-06")
    off = _get(client, "summary", date="2026-12-06", refraction="none")
    assert std["meta"]["refraction"] == "standard(10C,1010mbar)"
    assert off["meta"]["refraction"] == "none"
    # Same rise/set (conventions include refraction); different altitude curve.
    assert std["data"]["sun"]["sunset_utc"] == off["data"]["sun"]["sunset_utc"]
    assert std["data"]["sun"]["altitude_curve"] != off["data"]["sun"]["altitude_curve"]


def test_planets_alt_az_match_science(client: TestClient) -> None:
    at = "2026-12-06T15:00:00Z"
    body = _get(client, "planets", at=at)
    _check_meta(body["meta"])
    rows = body["data"]["planets"]
    assert [r["name"] for r in rows] == [
        "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune",
    ]  # fmt: skip
    eph = require_ephemeris()
    chennai = Observer(13.0827, 80.2707, 6.0)
    for r in rows:
        ref = altaz(eph, r["ephemeris_body"], utc(at), chennai, STANDARD_REFRACTION)
        assert r["alt_deg"] == pytest.approx(ref.alt_deg, abs=1e-9)
        assert 0 <= r["az_deg"] < 360
        assert r["magnitude"]["v_mag"] is not None
        assert len(r["constellation"]) == 3
        assert isinstance(r["up_after_dark"], bool)
    assert body["data"]["night_date"] == "2026-12-06"


def test_events_default_range_and_order(client: TestClient) -> None:
    body = _get(client, "events", **{"from": "2026-12-06T00:00:00Z"})
    d = body["data"]
    assert (utc(d["to_utc"]) - utc(d["from_utc"])).days == 30
    times = [utc(e["utc"]) for e in d["events"]]
    assert times == sorted(times)
    assert {e["kind"] for e in d["events"]} >= {"moon_phase"}
    assert all(utc(d["from_utc"]) <= t < utc(d["to_utc"]) for t in times)


@pytest.mark.parametrize(
    "params",
    [
        {"from": "2026-12-06T00:00:00Z", "to": "2028-12-06T00:00:00Z"},  # > 400 days
        {"from": "2026-12-06T00:00:00Z", "to": "2026-12-01T00:00:00Z"},  # reversed
    ],
)
def test_events_bad_range_is_422(client: TestClient, params: dict[str, str]) -> None:
    require_ephemeris()
    resp = client.get(f"{URL}/events", params=params)
    assert resp.status_code == 422
    assert resp.headers["content-type"].startswith("application/problem+json")


def test_unknown_location_is_404(client: TestClient) -> None:
    require_ephemeris()
    resp = client.get(
        f"{URL}/summary", params={"location_id": "00000000-0000-0000-0000-000000000000"}
    )
    assert resp.status_code == 404


def test_bad_refraction_is_422(client: TestClient) -> None:
    require_ephemeris()
    assert client.get(f"{URL}/planets", params={"refraction": "foggy"}).status_code == 422


def test_no_ephemeris_is_503(db_connection: Connection, tmp_path: Path) -> None:
    app = create_app(get_settings().model_copy(update={"data_dir": tmp_path}))
    app.state.sessionmaker = sessionmaker(
        bind=db_connection, join_transaction_mode="create_savepoint"
    )
    with TestClient(app) as c:
        resp = c.get(f"{URL}/summary")
    assert resp.status_code == 503
    assert resp.json()["type"] == "/problems/service-unavailable"


def test_nightly_results_are_cached() -> None:
    eph = require_ephemeris()
    obs = Observer(13.0827, 80.2707, 6.0)
    night = datetime(2026, 12, 6, tzinfo=UTC).date()
    first = service._summary(eph, obs, night, STANDARD_REFRACTION)
    assert service._summary(eph, obs, night, STANDARD_REFRACTION) is first
    other = service._summary(eph, obs, night, None)  # different settings -> different entry
    assert other is not first


def test_default_night_rolls_over_at_sunrise(client: TestClient) -> None:
    """Planets for an instant just before/after the morning sunrise belong to different nights."""
    row = RTS["rows"][3]  # night of 2026-11-15; sunrise 2026-11-16 ~00:38 UTC
    sunrise = utc(row["events"]["sunrise"][0])
    before = _get(client, "planets", at=(sunrise - timedelta(seconds=10)).isoformat())
    after = _get(client, "planets", at=(sunrise + timedelta(seconds=10)).isoformat())
    assert before["data"]["night_date"] == "2026-11-15"
    assert after["data"]["night_date"] == "2026-11-16"
    eph = require_ephemeris()
    site = service.Site(
        id=before["meta"]["location"]["id"],
        name="Chennai",
        observer=Observer(13.0827, 80.2707, 6.0),
    )
    late = service.summary(eph, site, None, "standard", now=sunrise + timedelta(seconds=10))
    assert late.data.night_date.isoformat() == "2026-11-16"
