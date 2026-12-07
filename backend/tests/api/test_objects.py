"""/objects: search normalisation (the cases agreed for M3a), detail, visibility."""

from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from astra_api.modules.catalogue import service
from astra_api.modules.catalogue.models import CelestialObject
from astra_science.coordinates import Observer, altaz, angular_separation_deg
from tests.ephemeris_required import require_ephemeris
from tests.fixtures.catalogue_db import load_excerpts

URL = "/api/v1/objects"


@pytest.fixture
def catalogue(db_session: Session, client: TestClient) -> dict[str, str]:
    """Excerpts loaded in the test's transaction; returns catalogue_key -> id."""
    load_excerpts(db_session)
    db_session.commit()  # savepoint release: visible to the app's session on this connection
    return {o.catalogue_key: str(o.id) for o in db_session.scalars(select(CelestialObject))}


def _search(client: TestClient, q: str) -> list[dict[str, Any]]:
    resp = client.get(f"{URL}/search", params={"q": q})
    assert resp.status_code == 200, resp.text
    hits: list[dict[str, Any]] = resp.json()
    return hits


BETELGEUSE = ["Betelgeuse", "betelgeuse", "alpha Ori", "α Ori", "alf Ori", "Alpha Orionis",
              "58 Ori", "58 Orionis", "HIP 27989", "hip27989", "HD 39801"]  # fmt: skip
M42 = ["M42", "M 42", "m42", "Messier 42", "NGC 1976", "NGC1976", "ngc1976", "Orion Nebula",
       "orion nebula", "Great Orion Nebula"]  # fmt: skip


@pytest.mark.parametrize("q", BETELGEUSE)
def test_betelgeuse_spellings(client: TestClient, catalogue: dict[str, str], q: str) -> None:
    top = _search(client, q)[0]
    assert top["id"] == catalogue["hip:27989"]
    assert top["score"] == 1.0


@pytest.mark.parametrize("q", M42)
def test_m42_spellings(client: TestClient, catalogue: dict[str, str], q: str) -> None:
    top = _search(client, q)[0]
    assert top["id"] == catalogue["openngc:NGC1976"]
    assert top["primary_name"] == "M42"
    assert top["score"] == 1.0


@pytest.mark.parametrize(
    ("q", "key"),
    [("theta1 Eri", "hip:13847"), ("tet01 Eri", "hip:13847"), ("eps Del", "hip:101421"),
     ("M45", "openngc:Mel022"), ("Pleiades", "openngc:Mel022"), ("M102", "openngc:NGC5457"),
     ("IC 11", "openngc:NGC0281")],
)  # fmt: skip
def test_other_designations(
    client: TestClient, catalogue: dict[str, str], q: str, key: str
) -> None:
    assert _search(client, q)[0]["id"] == catalogue[key]


def test_fuzzy_misspelling(client: TestClient, catalogue: dict[str, str]) -> None:
    hits = _search(client, "betelguese")
    assert hits[0]["id"] == catalogue["hip:27989"]
    assert hits[0]["score"] < 1.0


def test_each_object_once_and_limit(client: TestClient, catalogue: dict[str, str]) -> None:
    hits = client.get(f"{URL}/search", params={"q": "ori", "limit": 3}).json()
    assert len(hits) <= 3
    assert len({h["id"] for h in hits}) == len(hits)


def test_query_without_letters_or_digits(client: TestClient, catalogue: dict[str, str]) -> None:
    assert _search(client, "!!!") == []
    assert client.get(f"{URL}/search", params={"q": ""}).status_code == 422


def test_detail_has_sources_and_licences(client: TestClient, catalogue: dict[str, str]) -> None:
    body = client.get(f"{URL}/{catalogue['hip:27989']}").json()
    assert body["primary_name"] == "Betelgeuse"
    assert body["data_class"] == "catalogue"
    assert body["epoch"] == "J1991.25"
    assert body["source"]["licence"] == "CC-BY-NC-3.0-IGO"
    assert {s["key"] for s in body["alias_sources"]} >= {"hipparcos", "iau_csn", "d3_starnames"}
    assert body["position_now"]["data_class"] == "derived"
    assert body["position_now"]["epoch"].startswith("J20")


def test_detail_applies_proper_motion(db_session: Session, catalogue: dict[str, str]) -> None:
    """Barnard's Star (~10.4 arcsec/yr) has moved ~6' between J1991.25 and 2026."""
    import uuid

    now = datetime(2026, 12, 6, tzinfo=UTC)
    d = service.detail(db_session, uuid.UUID(catalogue["hip:87937"]), now=now)
    moved = angular_separation_deg(
        d.ra_deg, d.dec_deg, d.position_now.ra_deg, d.position_now.dec_deg
    )
    assert 35.6 * 10.3 < moved * 3600 < 35.8 * 10.4
    assert d.position_now.epoch == "J2026.93"


def test_unknown_object_is_404(client: TestClient, catalogue: dict[str, str]) -> None:
    assert client.get(f"{URL}/00000000-0000-0000-0000-000000000000").status_code == 404


def test_visibility_betelgeuse_from_chennai(
    client: TestClient, catalogue: dict[str, str], db_session: Session
) -> None:
    eph = require_ephemeris()
    body = client.get(
        f"{URL}/{catalogue['hip:27989']}/visibility", params={"date": "2026-12-06"}
    ).json()
    d, meta = body["data"], body["meta"]
    assert meta["data_class"] == "derived"
    assert d["night_date"] == "2026-12-06"
    assert len(d["altitude_curve"]) == 24 * 12 + 1
    assert len(d["sun_altitude_curve"]) == len(d["altitude_curve"])
    # Spot check against coordinates.altaz with the same catalogue record (refraction on).
    sample = d["altitude_curve"][100]
    obj = db_session.scalars(
        select(CelestialObject).where(CelestialObject.catalogue_key == "hip:27989")
    ).one()
    rec = service.star_record(obj)
    ref = altaz(eph, rec, datetime.fromisoformat(sample["utc"]), Observer(13.0827, 80.2707, 6.0))
    assert sample["alt_deg"] == pytest.approx(ref.alt_deg, abs=1e-6)
    # Betelgeuse (Dec +7.4) transits ~84 deg up at Chennai and is up after dark in December.
    assert 83 < d["transit_alt_deg"] < 85
    assert d["up_after_dark"] is True


def test_visibility_unknown_object(client: TestClient, catalogue: dict[str, str]) -> None:
    unknown = client.get(f"{URL}/00000000-0000-0000-0000-000000000000/visibility")
    assert unknown.status_code == 404
