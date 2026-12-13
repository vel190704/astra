"""Seed a minimal journal for the CI backup cycle (never run against your own database).

One session at the default location with a measured condition, one observation of the Moon
with notes and conclusions, and one photo blob (a generated 8x6 JPEG) linked to it. Refuses
to run unless ASTRA_DATABASE_URL names a database ending in "_ci".
"""

import io
import sys
from datetime import date

from PIL import Image
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

import astra_api.models  # noqa: F401
from astra_api.core import storage
from astra_api.core.config import get_settings
from astra_api.modules.journal.models import Blob, Observation, ObservationMedia, ObservingSession
from astra_api.modules.locations.models import Location


def main() -> int:
    settings = get_settings()
    if not (make_url(settings.database_url).database or "").endswith("_ci"):
        raise SystemExit("refusing: ci_seed_journal.py only seeds a database named '*_ci'")
    jpeg = io.BytesIO()
    Image.new("RGB", (8, 6), (90, 90, 90)).save(jpeg, "JPEG")
    stored = storage.put(settings.resolved_blob_dir, jpeg.getvalue())
    with Session(create_engine(settings.database_url)) as s, s.begin():
        loc = s.scalars(select(Location).where(Location.is_default)).one()
        night = ObservingSession(
            location_id=loc.id,
            night_date=date(2026, 12, 1),
            nelm=4.4,
            nelm_method="visual_estimate",
            notes="CI seed",
        )
        s.add(night)
        s.flush()
        o = Observation(
            session_id=night.id,
            body="moon",
            status="planned",
            kind="visual",
            observed_at_utc=None,
            description="CI seed notes",
            conclusions="CI",
        )
        s.add(o)
        s.add(
            Blob(
                sha256=stored.sha256,
                size_bytes=stored.size_bytes,
                mime="image/jpeg",
                original_filename="ci.jpg",
                storage_path=f"{stored.sha256[:2]}/{stored.sha256}",
                display_only=True,
            )
        )
        s.flush()
        s.add(ObservationMedia(observation_id=o.id, blob_sha256=stored.sha256, role="raw"))
    print(f"seeded 1 session, 1 observation, 1 blob ({stored.sha256[:12]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
