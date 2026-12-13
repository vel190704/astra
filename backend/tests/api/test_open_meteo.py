"""Open-Meteo adapter: parsing, caching, offline and failure handling (no network)."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from astra_api.integrations.open_meteo import MODEL, OpenMeteo, parse

RUN_INIT = 1797098400  # 2026-12-12 18:00 UTC, as ECMWF IFS meta.json reported on 2026-12-13


def _routed(forecast: httpx.Response, calls: list[httpx.Request] | None = None) -> Any:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/static/meta.json"):
            return httpx.Response(200, json={"last_run_initialisation_time": RUN_INIT})
        if calls is not None:
            calls.append(req)
        return forecast

    return handler


RECORDED = json.loads(
    (Path(__file__).parents[1] / "fixtures/weather/open_meteo_chennai.json").read_text()
)


def _client(handler: Any) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_parse_recorded_response() -> None:
    f = parse(RECORDED)
    assert f.available
    assert len(f.hours) == 12
    first = f.hours[0]
    assert first.utc == datetime.fromisoformat(RECORDED["hourly"]["time"][0]).replace(tzinfo=UTC)
    assert first.cloud_pct == RECORDED["hourly"]["cloud_cover"][0]
    assert 0 <= first.low_pct <= 100
    assert f.model_lat_deg == RECORDED["latitude"]


def test_request_parameters_and_cache() -> None:
    calls: list[httpx.Request] = []
    now = [1000.0]
    handler = _routed(httpx.Response(200, json=RECORDED), calls)
    om = OpenMeteo(offline=False, client=_client(handler), clock=lambda: now[0])
    a = om.forecast(13.0827, 80.2707)
    b = om.forecast(13.0827, 80.2707)
    assert a is b
    assert len(calls) == 1
    q = calls[0].url.params
    assert q["latitude"] == "13.08"
    assert q["timezone"] == "GMT"
    assert q["models"] == MODEL
    assert a.model_run_utc == datetime(2026, 12, 12, 18, tzinfo=UTC)
    assert a.source == "open-meteo"
    assert "cloud_cover_low" in q["hourly"]
    now[0] += 3601  # one hour later the cache expires
    om.forecast(13.0827, 80.2707)
    assert len(calls) == 2


def test_offline_never_calls_the_network() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        raise AssertionError("network used while offline")

    f = OpenMeteo(offline=True, client=_client(handler)).forecast(13.08, 80.27)
    assert not f.available
    assert f.reason is not None
    assert "offline" in f.reason


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(503, text="busy"),
        httpx.Response(200, json={"unexpected": True}),
        httpx.Response(200, text="not json"),
    ],
)
def test_failures_give_no_forecast_and_are_not_cached(response: httpx.Response) -> None:
    calls: list[httpx.Request] = []
    om = OpenMeteo(offline=False, client=_client(_routed(response, calls)))
    f = om.forecast(13.08, 80.27)
    assert not f.available
    assert f.reason is not None
    assert f.reason.startswith("forecast unavailable")
    om.forecast(13.08, 80.27)
    assert len(calls) == 2


def test_connection_error() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route", request=req)

    assert not OpenMeteo(offline=False, client=_client(handler)).forecast(13.08, 80.27).available


def test_null_cloud_hours_are_skipped() -> None:
    body = json.loads(json.dumps(RECORDED))
    body["hourly"]["cloud_cover"][0] = None
    assert len(parse(body).hours) == 11


def test_between() -> None:
    f = parse(RECORDED)
    start, end = f.hours[2].utc, f.hours[5].utc
    assert [h.utc for h in f.between(start, end)] == [x.utc for x in f.hours[2:5]]


def test_model_run_unknown_keeps_the_forecast() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/static/meta.json"):
            return httpx.Response(404, json={"error": True})
        return httpx.Response(200, json=RECORDED)

    f = OpenMeteo(offline=False, client=_client(handler)).forecast(13.08, 80.27)
    assert f.available
    assert f.model_run_utc is None
