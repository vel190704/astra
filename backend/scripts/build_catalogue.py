"""Build the local object catalogue (idempotent).

Usage:  make catalogue      (= uv run python scripts/build_catalogue.py)
        uv run python scripts/build_catalogue.py --offline     # use files already downloaded

1. Download each pinned source into <data_dir>/catalogue/ unless a verified copy exists
   (SHA-256 checked; files are never overwritten). See scripts/catalogue/sources.py.
2. Parse Hipparcos + IAU-CSN + d3-celestial names into stars, OpenNGC into deep-sky objects.
3. In one transaction: upsert sources and objects by catalogue_key (ids stay stable) and
   replace their aliases. Objects no longer produced are reported; --prune deletes them.
The GeoJSON files (constellation lines, boundaries, Milky Way) are only downloaded and
verified here; the sky map (M3b) reads them from disk.
"""

import argparse
import sys
import time
from pathlib import Path

from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session

from astra_api.core.config import get_settings
from astra_api.modules.catalogue import ingest
from astra_api.modules.catalogue.models import CelestialObject

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalogue.sources import SOURCES, fetch


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--offline", action="store_true", help="do not download; files must exist")
    parser.add_argument("--prune", action="store_true", help="delete objects no longer produced")
    args = parser.parse_args()

    settings = get_settings()
    data_dir = settings.resolved_data_dir / "catalogue"
    paths = {}
    for src in SOURCES:
        path = data_dir / src.filename
        if args.offline and not path.exists():
            raise SystemExit(f"--offline but {path} is missing")
        paths[src.key] = fetch(src, data_dir)

    t0 = time.monotonic()
    report = ingest.Report()
    rows = ingest.build_stars(
        paths["hipparcos"], paths["iau_csn"], paths["d3_starnames"], paths["d3_constellations"],
        report,
    ) + ingest.build_dsos(paths["openngc"], paths["openngc_addendum"], report)  # fmt: skip
    print(f"parsed {len(rows)} objects in {time.monotonic() - t0:.1f} s")

    engine = create_engine(settings.database_url)
    with Session(engine) as session, session.begin():
        t1 = time.monotonic()
        ingest.load(session, SOURCES, rows, report)
        stale = ingest.stale_keys(session, {r.catalogue_key for r in rows})
        if stale and args.prune:
            session.execute(delete(CelestialObject).where(CelestialObject.catalogue_key.in_(stale)))
        print(f"loaded in {time.monotonic() - t1:.1f} s")
    print(
        f"stars {report.stars} (skipped {report.stars_without_astrometry} without astrometry), "
        f"deep-sky {report.dsos} (+{report.dso_duplicates_as_aliases} duplicates as aliases, "
        f"{report.dso_nonexistent_skipped} nonexistent skipped), aliases {report.aliases}"
    )
    if report.unmatched_dup_targets:
        print(f"duplicates without a target: {', '.join(report.unmatched_dup_targets)}")
    if stale:
        verb = "deleted" if args.prune else "not produced any more (use --prune to delete)"
        print(f"{len(stale)} objects {verb}: {', '.join(stale[:10])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
