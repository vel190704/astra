"""Golden tests: sky events vs JPL Horizons.

events_2027.json (scripts/golden/events.py) holds Horizons-derived instants for 2027:
Moon phases and Moon-planet conjunctions for Jan-Mar, oppositions, greatest elongations
and planet-planet conjunctions for the year. Tolerances are stored in the file:
- Moon phase 60 s; opposition 600 s; conjunction 600 s and 1 arcsec in separation.
- Greatest elongation 3600 s in time but 0.01 deg in angle: the maximum is flat, so its
  time is poorly defined (a 1 h shift changes the elongation by only ~1e-4 deg).
Matching is two-way: every golden event must be found, and every event we find inside
the golden windows (minus a margin at the edges, where the golden scan cannot see
extrema) must be in the golden file.
"""

from datetime import timedelta
from functools import cache
from typing import Any

import pytest

from astra_science.bodies import kernel_key
from astra_science.events import (
    Event,
    conjunctions,
    greatest_elongations,
    moon_phases,
    oppositions,
)
from tests.ephemeris_required import require_ephemeris
from tests.science.golden_files import load, utc

GOLDEN = load("events_2027.json")
TOL = GOLDEN["tolerances"]
YEAR = tuple(utc(s.replace(" ", "T") + ":00+00:00") for s in GOLDEN["windows"]["year"])
QUARTER = tuple(utc(s.replace(" ", "T") + ":00+00:00") for s in GOLDEN["windows"]["moon"])


@cache
def ours() -> tuple[Event, ...]:
    eph = require_ephemeris()
    found = (
        moon_phases(eph, *QUARTER)
        + oppositions(eph, *YEAR)
        + greatest_elongations(eph, *YEAR)
        + [
            e
            for e in conjunctions(eph, *YEAR)
            if "moon" not in e.bodies or QUARTER[0] <= e.utc < QUARTER[1]
        ]
    )
    return tuple(found)


def _key(kind: str, bodies: list[str] | tuple[str, ...], detail: str | None) -> tuple[Any, ...]:
    return (kind, tuple(sorted(bodies)), detail)


def _golden_key(g: dict[str, Any]) -> tuple[Any, ...]:
    detail = g.get("phase") or g.get("side")
    bodies = g.get("bodies", ["moon"])
    return _key(g["kind"], bodies, detail)


def _time_tol_s(kind: str) -> float:
    return float(TOL[{"moon_phase": "moon_phase_s"}.get(kind, f"{kind}_s")])


def _match(g: dict[str, Any]) -> Event:
    want = _golden_key(g)
    gt = utc(g["utc"])
    candidates = [e for e in ours() if _key(e.kind, e.bodies, e.detail) == want]
    assert candidates, f"no {want} found"
    return min(candidates, key=lambda e: abs((e.utc - gt).total_seconds()))


@pytest.mark.parametrize("g", GOLDEN["events"], ids=lambda g: f"{g['kind']}@{g['utc'][:16]}")
def test_golden_event_found(g: dict[str, Any]) -> None:
    e = _match(g)
    dt = abs((e.utc - utc(g["utc"])).total_seconds())
    assert dt <= _time_tol_s(g["kind"]), f"{dt:.1f} s"
    if g["kind"] == "greatest_elongation":
        assert e.value_deg is not None
        assert abs(e.value_deg - g["value_deg"]) <= TOL["greatest_elongation_deg"]
    if g["kind"] == "conjunction":
        assert e.value_deg is not None
        assert abs(e.value_deg - g["value_deg"]) * 3600 <= TOL["conjunction_arcsec"]


def _inside(e: Event, margin: timedelta) -> bool:
    lo, hi = QUARTER if (e.kind == "moon_phase" or "moon" in e.bodies) else YEAR
    return lo + margin <= e.utc < hi - margin


def test_no_extra_events() -> None:
    golden_keys = [(_golden_key(g), utc(g["utc"])) for g in GOLDEN["events"]]
    for e in ours():
        if not _inside(e, timedelta(days=3)):
            continue
        k = _key(e.kind, e.bodies, e.detail)
        tol = _time_tol_s(e.kind)
        assert any(
            gk == k and abs((e.utc - gt).total_seconds()) <= tol for gk, gt in golden_keys
        ), f"extra event {e}"


def test_event_counts_cover_every_kind() -> None:
    kinds = {g["kind"] for g in GOLDEN["events"]}
    assert kinds == {"moon_phase", "opposition", "greatest_elongation", "conjunction"}


def test_reversed_range_rejected() -> None:
    with pytest.raises(ValueError, match="after start"):
        moon_phases(require_ephemeris(), YEAR[1], YEAR[0])


def test_kernel_keys() -> None:
    assert kernel_key("jupiter") == "jupiter barycenter"
    assert kernel_key("venus") == "venus"
    with pytest.raises(ValueError, match="unknown body"):
        kernel_key("vulcan")
