"""Live check (nightly): Open-Meteo still answers with the fields the adapter parses."""

import pytest

from astra_api.integrations.open_meteo import OpenMeteo


@pytest.mark.network
def test_open_meteo_live() -> None:
    f = OpenMeteo(offline=False).forecast(13.0827, 80.2707)
    assert f.available, f.reason
    assert len(f.hours) >= 24
    assert all(0 <= h.cloud_pct <= 100 for h in f.hours)
    assert f.model_run_utc is not None  # meta.json still reports the run time
