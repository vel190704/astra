"""Live check (nightly): Horizons still returns what the golden file says.

A failure means Horizons changed (new ephemeris, API format, defaults). Re-run `make golden`,
review the diff, and find out why before accepting it.
"""

import importlib.util
import json
from pathlib import Path

import pytest

GOLDEN_PATH = Path(__file__).resolve().parents[1] / "science/golden/jupiter_radec.json"
SCRIPT = Path(__file__).resolve().parents[2] / "scripts/make_golden.py"
LIVE_TOLERANCE_DEG = 1e-6  # 3.6 mas; golden values are printed to 1e-9 deg


@pytest.mark.network
def test_horizons_matches_golden_first_row() -> None:
    spec = importlib.util.spec_from_file_location("make_golden", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    make_golden = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(make_golden)

    golden = json.loads(GOLDEN_PATH.read_text())
    row, header, _ = make_golden.fetch_one(make_golden.INSTANTS_UTC[0])
    expected = golden["rows"][0]
    assert row["utc"] == expected["utc"]
    assert abs(row["ra_deg"] - expected["ra_deg"]) < LIVE_TOLERANCE_DEG
    assert abs(row["dec_deg"] - expected["dec_deg"]) < LIVE_TOLERANCE_DEG
    assert header["Target body name"] == golden["horizons_header"]["Target body name"]
