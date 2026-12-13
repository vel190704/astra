"""/sky/targets/tonight and /sky/weather on the catalogue excerpts, offline and with a
mocked Open-Meteo (no network)."""

import math
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from astra_api.integrations.open_meteo import OpenMeteo
from astra_science.targets import rank_key
from tests.ephemeris_required import require_ephemeris
from tests.fixtures.catalogue_db import load_excerpts

URL = "/api/v1/sky"
NIGHT = "2026-12-06"


def _hourly(cloud: float) -> dict[str, Any]:
    start = datetime(2026, 12, 6, tzinfo=UTC)
    times = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(48)]
    n = len(times)
    return {
        "latitude": 13.11, "longitude": 80.25, "hourly_units": {"cloud_cover": "%"},
        "hourly": {"time": times, "cloud_cover": [cloud] * n, "cloud_cover_low": [cloud] * n,
                   "cloud_cover_mid": [0] * n, "cloud_cover_high": [0] * n,
                   "relative_humidity_2m": [70] * n, "wind_speed_10m": [8] * n},
    }  # fmt: skip


@pytest.fixture
def catalogue(db_session: Session) -> None:
    load_excerpts(db_session)
    db_session.commit()


@pytest.fixture
def cloudy(app: FastAPI) -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/static/meta.json"):
            return httpx.Response(200, json={"last_run_initialisation_time": 1797098400})
        return httpx.Response(200, json=_hourly(25.0))

    transport = httpx.MockTransport(handler)
    app.state.weather = OpenMeteo(offline=False, client=httpx.Client(transport=transport))


def _all(d: dict[str, Any]) -> list[dict[str, Any]]:
    return [t for g in d["groups"] for t in g["targets"]]


def _group(d: dict[str, Any], key: str) -> list[dict[str, Any]]:
    targets: list[dict[str, Any]] = next(g for g in d["groups"] if g["key"] == key)["targets"]
    return targets


def _get(client: TestClient, path: str, **params: Any) -> dict[str, Any]:
    require_ephemeris()
    resp = client.get(f"{URL}/{path}", params={"date": NIGHT, **params})
    assert resp.status_code == 200, resp.text
    body: dict[str, Any] = resp.json()
    return body


def test_offline_means_no_forecast_and_cloud_not_counted(
    client: TestClient, catalogue: None
) -> None:
    d = _get(client, "targets/tonight")["data"]
    assert d["weather"]["available"] is False
    assert "offline" in d["weather"]["reason"]
    assert all(t["conditions"]["factors"]["cloud"]["value"] == 1.0 for t in _all(d))


def test_targets_ranked_with_breakdown(client: TestClient, catalogue: None) -> None:
    body = _get(client, "targets/tonight", limit=50)
    d = body["data"]
    assert body["meta"]["data_class"] == "derived"
    assert d["nelm"] == 6.0
    assert d["nelm_is_default"] is True  # Chennai has no NELM recorded
    assert d["limiting_mag"] == pytest.approx(6.0)
    names = [t["name"] for t in _all(d)]
    assert {"Betelgeuse", "Sirius", "M42", "M45"} <= set(names)
    assert "Polaris" not in names  # ~13 deg up from Chennai: f_alt = 0
    for g in d["groups"]:  # each group ranked by score, minutes above 30 deg, peak altitude
        keys = [
            rank_key(
                t["score"], t["geometry"]["minutes_above"], t["geometry"]["max_alt_deg"], t["name"]
            )
            for t in g["targets"]
        ]
        assert keys == sorted(keys)
    for t in _all(d):
        factors = {**t["geometry"]["factors"], **t["conditions"]["factors"]}
        assert set(t["geometry"]["factors"]) == {"alt", "dark"}
        assert set(t["conditions"]["factors"]) == {"mag", "moon", "cloud"}
        assert t["score"] == pytest.approx(math.prod(f["value"] for f in factors.values()))
        assert 0 <= t["score"] <= 1
    betelgeuse = next(t for t in _all(d) if t["name"] == "Betelgeuse")
    assert 83 < betelgeuse["geometry"]["max_alt_deg"] < 85
    assert betelgeuse["object_id"] is not None
    assert set(d["constants"]) >= {"alt_zero_deg", "moon_sensitivity", "default_nelm"}
    assert d["constants"]["alt_full_deg"]["doc"]


def test_candidates_include_planets_moon_and_bright_stars(
    client: TestClient, catalogue: None
) -> None:
    d = _get(client, "targets/tonight", limit=200)["data"]
    # Excerpt: 8 Messier/V<=9 deep-sky objects, 7 named stars V<=2, 7 planets, the Moon.
    assert d["candidates"] == 8 + 7 + 7 + 1
    kinds = {t["kind"] for t in _all(d)}
    assert "planet" in kinds
    assert "star" in kinds


def test_aperture_raises_the_limit(client: TestClient, catalogue: None) -> None:
    eye = _get(client, "targets/tonight", limit=200)["data"]
    bino = _get(client, "targets/tonight", limit=200, aperture_mm=50)["data"]
    assert bino["limiting_mag"] == pytest.approx(6 + 5 * math.log10(50 / 7))

    def mag_factor(d: dict[str, Any], name: str) -> float:
        t = next(t for t in _all(d) if t["name"] == name)
        return float(t["conditions"]["factors"]["mag"]["value"])

    assert mag_factor(bino, "M42") > mag_factor(eye, "M42")  # no SB: size-penalised magnitude
    assert client.get(f"{URL}/targets/tonight", params={"aperture_mm": 0}).status_code == 422


def test_forecast_feeds_the_cloud_factor(client: TestClient, catalogue: None, cloudy: None) -> None:
    d = _get(client, "targets/tonight")["data"]
    w = d["weather"]
    assert w["available"] is True
    assert w["mean_cloud_dark_pct"] == pytest.approx(25.0)
    assert w["hours_in_dark"] > 5
    assert w["data_class"] == "derived"  # a model prediction from an external source
    assert w["source"] == "open-meteo"
    assert w["model"] == "ECMWF IFS 0.25 deg"
    assert w["model_run_utc"].startswith("2026-12-12T18:00:00")
    assert "Open-Meteo" in w["attribution"]
    assert all(t["conditions"]["factors"]["cloud"]["value"] == pytest.approx(0.75) for t in _all(d))


def test_weather_endpoint(client: TestClient, catalogue: None, cloudy: None) -> None:
    body = _get(client, "weather")
    d = body["data"]
    assert d["summary"]["available"] is True
    assert d["dark_window"]
    assert d["hours"]
    assert {"cloud_pct", "low_pct", "mid_pct", "high_pct"} <= set(d["hours"][0])
    first, last = d["hours"][0]["utc"], d["hours"][-1]["utc"]
    assert first < d["dark_window"][0]["start_utc"] < last


def test_groups_and_deep_sky_limiting_factors(client: TestClient, catalogue: None) -> None:
    eye = _get(client, "targets/tonight")["data"]
    assert [g["key"] for g in eye["groups"]] == ["solar_system", "stars", "deep_sky"]
    assert [g["title"] for g in eye["groups"]] == ["Moon & planets", "Stars", "Deep sky"]
    assert all(t["score"] > 0 for t in _group(eye, "solar_system") + _group(eye, "stars"))
    assert {t["group"] for t in _group(eye, "stars")} == {"stars"}
    # Deep sky lists its top ones even with low or zero scores: all 8 excerpt objects here.
    deep = _group(eye, "deep_sky")
    assert len(deep) == 8
    assert any(t["score"] < 0.05 for t in deep)
    assert all(t["limiting_label"] for t in deep if t["score"] < 0.95)
    m42_eye = next(t for t in deep if t["name"] == "M42")
    assert m42_eye["limiting_factor"] == "mag"
    assert m42_eye["limiting_label"] == "too faint for 7 mm"

    bino = _get(client, "targets/tonight", aperture_mm=50)["data"]
    m42_bino = next(t for t in _group(bino, "deep_sky") if t["name"] == "M42")
    assert m42_bino["score"] > m42_eye["score"]
    assert m42_bino["limiting_label"] != "too faint for 7 mm"


def test_scored_for_my_telescope(client: TestClient, catalogue: None) -> None:
    scope = client.post(
        "/api/v1/equipment/telescopes",
        json={"name": "150/1200", "kind": "reflector", "aperture_mm": 150, "focal_length_mm": 1200},
    ).json()
    ep = client.post(
        "/api/v1/equipment/eyepieces", json={"name": "25 mm", "focal_length_mm": 25, "afov_deg": 52}
    ).json()
    d = _get(
        client, "targets/tonight", telescope_id=scope["id"], eyepiece_id=ep["id"], aperture_mm=7
    )["data"]
    assert d["aperture_mm"] == 150  # the telescope overrides aperture_mm
    assert d["limiting_mag"] == pytest.approx(6 + 5 * math.log10(150 / 7))
    eq = d["equipment"]
    assert eq["label"] == "150/1200 + 25 mm"
    assert eq["magnification"] == 48.0
    assert eq["exit_pupil_mm"] == 3.125
    assert eq["data_class"] == "derived"
    faint = [
        t["limiting_label"]
        for g in d["groups"]
        for t in g["targets"]
        if t["limiting_factor"] == "mag"
    ]
    assert all(label == "too faint for 150 mm" for label in faint)
    unknown = "00000000-0000-0000-0000-000000000000"
    assert client.get(f"{URL}/targets/tonight", params={"telescope_id": unknown}).status_code == 404
