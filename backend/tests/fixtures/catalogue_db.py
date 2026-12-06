"""Load the committed catalogue excerpts into the test database (inside the test's
transaction, so it is rolled back afterwards)."""

import sys
from pathlib import Path

from sqlalchemy.orm import Session

from astra_api.modules.catalogue import ingest
from tests.fixtures.catalogue_excerpts import EXCERPTS

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from catalogue.sources import SOURCES


def load_excerpts(session: Session) -> ingest.Report:
    report = ingest.Report()
    rows = ingest.build_stars(
        EXCERPTS / "hip_main.excerpt.dat",
        EXCERPTS / "IAU-CSN.excerpt.txt",
        EXCERPTS / "starnames.excerpt.json",
        EXCERPTS / "constellations.excerpt.json",
        report,
    ) + ingest.build_dsos(EXCERPTS / "NGC.excerpt.csv", EXCERPTS / "addendum.excerpt.csv", report)
    ingest.load(session, SOURCES, rows, report)
    session.flush()
    return report
