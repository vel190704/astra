"""Open-Meteo hourly forecast adapter (cloud cover low/mid/high, humidity, wind).

Source: https://open-meteo.com/ (free API, non-commercial use, < 10,000 calls/day; data
under CC BY 4.0 per its terms page). Credit shown in the UI: "Weather data by
Open-Meteo.com". See docs/science/sources.md.

- Results are cached in memory for one hour per (rounded lat, lon) (PLAN.md, cache layer 3;
  the database-backed ``external_cache`` arrives in M5).
- With ``ASTRA_OFFLINE=1``, or on any network/HTTP/format error, the result is
  ``available=False`` with a reason: the UI shows "no forecast". Nothing is invented.
- A forecast is a model prediction from an external source, not a measurement and not a
  published reference value. Following the decision of 2026-12-13 it is labelled
  ``data_class='derived'`` with ``source='open-meteo'``, the model and the model run's
  initialisation time.
- The model is pinned (``MODEL``) so its run time can be recorded: Open-Meteo's default
  "best_match" blends models and publishes no single run time. ECMWF IFS 0.25 deg has a
  3-hourly native step (Open-Meteo interpolates to hourly). The run time comes from
  ``/data/<model>/static/meta.json`` (``last_run_initialisation_time``).
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

import httpx
import structlog

URL = "https://api.open-meteo.com/v1/forecast"
MODEL = "ecmwf_ifs025"
MODEL_LABEL = "ECMWF IFS 0.25 deg"
META_URL = f"https://api.open-meteo.com/data/{MODEL}/static/meta.json"
SOURCE = "open-meteo"
HOURLY = (
    "cloud_cover",
    "cloud_cover_low",
    "cloud_cover_mid",
    "cloud_cover_high",
    "relative_humidity_2m",
    "wind_speed_10m",
)
TTL_S = 3600.0
ATTRIBUTION = "Weather data by Open-Meteo.com (CC BY 4.0)"
log = structlog.get_logger()


@dataclass(frozen=True)
class HourlyCloud:
    utc: datetime
    cloud_pct: float
    low_pct: float
    mid_pct: float
    high_pct: float
    humidity_pct: float | None
    wind_kmh: float | None


@dataclass(frozen=True)
class Forecast:
    available: bool
    reason: str | None = None
    hours: tuple[HourlyCloud, ...] = ()
    retrieved_at: datetime | None = None
    model_lat_deg: float | None = None  # Open-Meteo's grid point, which differs slightly
    model_lon_deg: float | None = None
    source: str = SOURCE
    model: str = MODEL_LABEL
    model_run_utc: datetime | None = None  # initialisation time of the model run used
    attribution: str = ATTRIBUTION

    def between(self, start: datetime, end: datetime) -> list[HourlyCloud]:
        return [h for h in self.hours if start <= h.utc < end]


@dataclass
class OpenMeteo:
    """Fetches and caches forecasts. ``clock`` and ``client`` are injectable for tests."""

    offline: bool
    client: httpx.Client | None = None
    clock: Callable[[], float] = time.monotonic
    _cache: dict[tuple[float, float], tuple[float, Forecast]] = field(default_factory=dict)

    def forecast(self, lat_deg: float, lon_deg: float) -> Forecast:
        if self.offline:
            return Forecast(available=False, reason="offline mode (ASTRA_OFFLINE=1)")
        key = (round(lat_deg, 2), round(lon_deg, 2))
        hit = self._cache.get(key)
        if hit and self.clock() - hit[0] < TTL_S:
            return hit[1]
        result = self._fetch(*key)
        if result.available:  # failures are not cached: the next request tries again
            self._cache[key] = (self.clock(), result)
        return result

    def _fetch(self, lat: float, lon: float) -> Forecast:
        params: dict[str, Any] = {
            "latitude": lat,
            "longitude": lon,
            "hourly": ",".join(HOURLY),
            "timezone": "GMT",
            "forecast_days": 3,
            "past_days": 1,
            "models": MODEL,
        }
        client = self.client or httpx.Client(timeout=10.0)
        try:
            headers = {"User-Agent": "astra-observing-planner"}
            resp = client.get(URL, params=params, headers=headers)
            resp.raise_for_status()
            forecast = parse(resp.json())
            return replace(forecast, model_run_utc=self._model_run(client, headers))
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            log.warning("open_meteo_unavailable", error=type(exc).__name__, detail=str(exc))
            return Forecast(available=False, reason=f"forecast unavailable ({type(exc).__name__})")
        finally:
            if self.client is None:
                client.close()

    def _model_run(self, client: httpx.Client, headers: dict[str, str]) -> datetime | None:
        """Initialisation time of the model's latest run, or None if unavailable."""
        try:
            resp = client.get(META_URL, headers=headers)
            resp.raise_for_status()
            return datetime.fromtimestamp(int(resp.json()["last_run_initialisation_time"]), UTC)
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            log.warning("open_meteo_model_run_unknown", error=type(exc).__name__)
            return None


def parse(body: dict[str, Any]) -> Forecast:
    """Open-Meteo JSON (timezone GMT, ISO times) to a Forecast. Raises on unexpected shape."""
    h = body["hourly"]
    units = body.get("hourly_units", {})
    if units.get("cloud_cover", "%") != "%":
        raise ValueError(f"unexpected cloud cover unit {units.get('cloud_cover')!r}")
    hours = []
    for i, t in enumerate(h["time"]):
        total = h["cloud_cover"][i]
        if total is None:
            continue  # the model has no value for that hour; skip rather than guess
        hours.append(
            HourlyCloud(
                utc=datetime.fromisoformat(t).replace(tzinfo=UTC),
                cloud_pct=float(total),
                low_pct=float(h["cloud_cover_low"][i] or 0.0),
                mid_pct=float(h["cloud_cover_mid"][i] or 0.0),
                high_pct=float(h["cloud_cover_high"][i] or 0.0),
                humidity_pct=_opt(h.get("relative_humidity_2m"), i),
                wind_kmh=_opt(h.get("wind_speed_10m"), i),
            )
        )
    return Forecast(
        available=True,
        hours=tuple(hours),
        retrieved_at=datetime.now(UTC),
        model_lat_deg=body.get("latitude"),
        model_lon_deg=body.get("longitude"),
    )


def _opt(values: list[Any] | None, i: int) -> float | None:
    if not values or values[i] is None:
        return None
    return float(values[i])
