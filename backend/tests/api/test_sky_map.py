"""/sky/map on the committed excerpts: contents, positions, geometry, caching, errors.

Position checks compare against the validated scalar path (coordinates.altaz) and
altaz_many; the map rounds to 0.01 deg, so tolerances are 0.006 deg.
"""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Connection, select
from sqlalchemy.orm import Session, sessionmaker

from astra_api.core.config import get_settings
from astra_api.main import create_app
from astra_api.modules.catalogue import service as catalogue_service
from astra_api.modules.catalogue.models import CelestialObject
from astra_api.modules.sky import map_service
from astra_api.modules.sky.catalogue_cache import GeometryPaths, SkyCatalogue, load_sky_catalogue
from astra_science.coordinates import STANDARD_REFRACTION, Observer, altaz, angular_separation_deg
from astra_science.skymap import altaz_many
from tests.ephemeris_required import require_ephemeris
from tests.fixtures.catalogue_db import load_excerpts
from tests.fixtures.catalogue_excerpts import EXCERPTS

URL = "/api/v1/sky/map"
AT = "2026-12-06T18:00:00Z"  # 23:30 IST: Orion high from Chennai
CHENNAI = Observer(13.0827, 80.2707, 6.0)
GEOMETRY = GeometryPaths(
    lines=EXCERPTS / "constellations.lines.excerpt.json",
    borders=EXCERPTS / "constellations.borders.excerpt.json",
    constellations=EXCERPTS / "constellations.excerpt.json",
    milky_way=EXCERPTS / "mw.excerpt.json",
)


@pytest.fixture
def cat(db_session: Session, app: FastAPI) -> SkyCatalogue:
    load_excerpts(db_session)
    db_session.commit()
    catalogue = load_sky_catalogue(db_session, GEOMETRY)
    app.state.sky_catalogue = catalogue
    return catalogue


def _map(client: TestClient, **params: Any) -> dict[str, Any]:
    require_ephemeris()
    resp = client.get(URL, params={"at": AT, **params})
    assert resp.status_code == 200, resp.text
    body: dict[str, Any] = resp.json()
    return body


def test_catalogue_counts(cat: SkyCatalogue) -> None:
    assert cat.counts["stars"] == 9  # excerpt stars with V <= 6.5 (not HIP 1, Barnard's)
    assert {d["name"] for d in cat.dsos} >= {"M42", "M31", "M45", "M1"}
    assert cat.counts["milky_way_vertices"] < cat.counts["milky_way_vertices_raw"]
    assert cat.star_names[27989] == "Betelgeuse"


def test_stars_positions_and_names(
    client: TestClient, cat: SkyCatalogue, db_session: Session
) -> None:
    body = _map(client)
    assert body["meta"]["data_class"] == "derived"
    stars = body["data"]["stars"]
    assert all(a >= -2 for a in stars["alt_deg"])
    assert all(m <= 6.0 for m in stars["mag"])
    assert stars["names"]["27989"] == "Betelgeuse"
    i = stars["hip"].index(27989)
    obj = db_session.scalars(
        select(CelestialObject).where(CelestialObject.catalogue_key == "hip:27989")
    ).one()
    ref = altaz(
        require_ephemeris(), catalogue_service.star_record(obj), datetime.fromisoformat(AT),
        CHENNAI, STANDARD_REFRACTION,
    )  # fmt: skip
    assert stars["alt_deg"][i] == pytest.approx(ref.alt_deg, abs=0.006)
    assert stars["az_deg"][i] == pytest.approx(ref.az_deg, abs=0.006)


def test_mag_limit_filters(client: TestClient, cat: SkyCatalogue) -> None:
    stars = _map(client, mag_limit=1.0)["data"]["stars"]
    assert stars["mag"]
    assert all(m <= 1.0 for m in stars["mag"])
    assert client.get(URL, params={"mag_limit": 7}).status_code == 422


def test_constellation_line_vertices(client: TestClient, cat: SkyCatalogue) -> None:
    body = _map(client)["data"]
    ori = next(line for line in body["constellation_lines"] if line["id"] == "Ori")
    raw = next(polys for cid, polys in cat.lines if cid == "Ori")[0]
    alt, az = altaz_many(
        require_ephemeris(), CHENNAI, datetime.fromisoformat(AT), raw[:, 0], raw[:, 1],
        STANDARD_REFRACTION,
    )  # fmt: skip
    first = ori["polylines"][0]
    assert first[0] == pytest.approx(az[0], abs=0.006)
    assert first[1] == pytest.approx(alt[0], abs=0.006)
    assert len(first) == 2 * len(raw)
    assert {lab["id"] for lab in body["constellation_labels"]} >= {"Ori", "CMa"}
    assert body["milky_way"] == [] or body["milky_way"][0]["level"] == 5


def test_dsos_and_bodies(client: TestClient, cat: SkyCatalogue) -> None:
    d = _map(client)["data"]
    assert "M42" in d["dsos"]["name"]
    assert len(d["planets"]) == 7
    moon = d["moon"]
    assert 0 <= moon["illumination_pct"] <= 100
    assert 0.48 < moon["angular_diameter_deg"] < 0.57
    step = angular_separation_deg(
        moon["az_deg"], moon["alt_deg"], moon["limb_az_deg"], moon["limb_alt_deg"]
    )
    assert step == pytest.approx(1.0, abs=1e-3)


def test_minute_rounding_and_cache(client: TestClient, cat: SkyCatalogue) -> None:
    a = client.get(URL, params={"at": "2026-12-06T18:00:10Z"}).json()["data"]
    b = client.get(URL, params={"at": "2026-12-06T18:00:50Z"}).json()["data"]
    assert a["at_utc"] == b["at_utc"]
    assert a["at_utc"].startswith("2026-12-06T18:00:00")
    eph = require_ephemeris()
    at = datetime(2026, 12, 6, 18, 0, tzinfo=UTC)
    first = map_service._compute(eph, cat, CHENNAI, at, 6.0, STANDARD_REFRACTION)
    assert map_service._compute(eph, cat, CHENNAI, at, 6.0, STANDARD_REFRACTION) is first


def test_gzip(client: TestClient, cat: SkyCatalogue) -> None:
    resp = client.get(URL, params={"at": AT}, headers={"Accept-Encoding": "gzip"})
    assert resp.headers.get("content-encoding") == "gzip"


def test_without_catalogue_is_503(db_connection: Connection, tmp_path: Path) -> None:
    require_ephemeris()
    app = create_app(get_settings().model_copy(update={"data_dir": tmp_path}))
    app.state.sessionmaker = sessionmaker(
        bind=db_connection, join_transaction_mode="create_savepoint"
    )
    with TestClient(app) as c:
        # data_dir has no ephemeris either: 503 for whichever is missing first.
        resp = c.get(URL)
    assert resp.status_code == 503
    assert resp.headers["content-type"].startswith("application/problem+json")


def test_missing_geometry_files_is_503(client: TestClient, app: FastAPI, tmp_path: Path) -> None:
    require_ephemeris()
    app.state.sky_catalogue = None
    app.state.settings = app.state.settings.model_copy(update={"data_dir": tmp_path})
    resp = client.get(URL)
    assert resp.status_code == 503
    assert "make catalogue" in resp.json()["detail"]


def test_numpy_free_payload(client: TestClient, cat: SkyCatalogue) -> None:
    d = _map(client)["data"]
    assert all(isinstance(x, float) for x in d["stars"]["alt_deg"])
    assert np.isfinite(d["sun"]["alt_deg"])
