"""Catalogue ingest on the committed excerpts: counts, names, aliases, idempotency."""

from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from astra_api.modules.catalogue.models import CatalogueSource, CelestialObject, ObjectAlias
from astra_science.designations import normalize
from tests.fixtures.catalogue_db import load_excerpts
from tests.fixtures.catalogue_excerpts import EXCERPTS


def _obj(session: Session, key: str) -> CelestialObject:
    return session.scalars(
        select(CelestialObject).where(CelestialObject.catalogue_key == key)
    ).one()


def _norms(obj: CelestialObject) -> set[str]:
    return {a.alias_norm for a in obj.aliases}


@pytest.mark.parametrize("path", sorted(EXCERPTS.iterdir()), ids=lambda p: p.name)
def test_every_excerpt_carries_attribution_and_licence(path: Path) -> None:
    head = path.read_text(encoding="utf-8")[:3000]
    assert "Attribution:" in head
    assert "Licence:" in head
    assert "remains under the licence above" in head


def test_counts(db_session: Session) -> None:
    report = load_excerpts(db_session)
    assert report.stars == 11
    assert report.stars_without_astrometry == 1  # HIP 421
    assert report.dso_nonexistent_skipped == 1  # IC 67
    assert report.dso_duplicates_as_aliases == 2  # IC 11 -> NGC 281, M102 -> M101
    assert report.unmatched_dup_targets == []
    assert report.dsos == 11  # 9 NGC/IC rows + M40 + Mel 22 (M45)
    assert db_session.scalar(select(func.count()).select_from(CatalogueSource)) == 10


def test_betelgeuse_names_and_designations(db_session: Session) -> None:
    load_excerpts(db_session)
    star = _obj(db_session, "hip:27989")
    assert star.primary_name == "Betelgeuse"
    assert star.epoch == "J1991.25"
    assert star.constellation == "Ori"
    assert star.map_visible is True
    assert star.b_v is not None
    assert star.sp_type is not None
    assert star.data_class == "catalogue"
    assert {"betelgeuse", "hip27989", "alphaori", "alphaorionis", "58ori", "hd39801"} <= _norms(
        star
    )
    sources = {a.source_key for a in star.aliases}
    assert {"hipparcos", "iau_csn", "d3_starnames"} <= sources


def test_dsos_messier_ngc_common_names(db_session: Session) -> None:
    load_excerpts(db_session)
    m42 = _obj(db_session, "openngc:NGC1976")
    assert m42.primary_name == "M42"
    assert m42.object_type == "cluster_nebula"
    assert m42.epoch == "J2000.0"
    assert {"m42", "ngc1976", "orionnebula", "greatorionnebula"} <= _norms(m42)
    assert m42.ra_deg == pytest.approx((5 + 35 / 60 + 16.48 / 3600) * 15)
    assert m42.dec_deg == pytest.approx(-(5 + 23 / 60 + 22.8 / 3600))
    assert "ic11" in _norms(_obj(db_session, "openngc:NGC0281"))  # from the Dup row
    assert "m102" in _norms(_obj(db_session, "openngc:NGC5457"))  # addendum Dup
    pleiades = _obj(db_session, "openngc:Mel022")
    assert pleiades.primary_name == "M45"
    assert {"m45", "mel22", "pleiades"} <= _norms(pleiades)


def test_reload_is_idempotent_and_keeps_ids(db_session: Session) -> None:
    load_excerpts(db_session)
    before = {o.catalogue_key: o.id for o in db_session.scalars(select(CelestialObject))}
    aliases = db_session.scalar(select(func.count()).select_from(ObjectAlias))
    db_session.expire_all()
    load_excerpts(db_session)
    after = {o.catalogue_key: o.id for o in db_session.scalars(select(CelestialObject))}
    assert after == before
    assert db_session.scalar(select(func.count()).select_from(ObjectAlias)) == aliases


def test_alias_norms_match_normalize(db_session: Session) -> None:
    load_excerpts(db_session)
    for alias in db_session.scalars(select(ObjectAlias)):
        assert alias.alias_norm == normalize(alias.alias)
