"""Recreate the end-to-end test database: a fresh, migrated, seeded copy on every run.

Usage:  uv run python scripts/e2e_db.py [--rebuild]
Playwright runs this before it starts the e2e API (frontend/playwright.config.ts), so every
`make e2e` / `pnpm e2e` gets a fresh database the tests may fill and empty freely.

The database is ASTRA_E2E_DATABASE_URL (default astra_e2e on the dev Postgres, port 5433).
Its name must end in "_e2e", so this can never drop dev or unit-test data. Uploaded photos go
to ASTRA_BLOB_DIR (a "*e2e-blobs" directory, emptied here), never to data/blobs.

Loading the catalogue takes over a minute, so it is loaded once into "<name>_template"
(migrations + catalogue). The template is rebuilt when the Alembic head, the catalogue
sources or the ingest code change (a key stored as the template's comment) or with
--rebuild. Each run then drops <name>, clones it from the template and runs
`alembic upgrade head` on the clone.
"""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, create_engine, text
from sqlalchemy.engine import make_url

DEFAULT_URL = "postgresql+psycopg://astra:astra@127.0.0.1:5433/astra_e2e"
BACKEND = Path(__file__).resolve().parents[1]
KEY_FILES = [
    BACKEND / "scripts/catalogue/sources.py",
    BACKEND / "scripts/build_catalogue.py",
    BACKEND / "src/astra_api/modules/catalogue/ingest.py",
]


def e2e_url() -> str:
    url = os.environ.get("ASTRA_E2E_DATABASE_URL", DEFAULT_URL)
    name = make_url(url).database or ""
    if not re.fullmatch(r"[a-z0-9_]+_e2e", name):
        raise SystemExit(f"refusing: e2e database name {name!r} must end in '_e2e'")
    return url


def template_key() -> str:
    head = ScriptDirectory.from_config(Config(str(BACKEND / "alembic.ini"))).get_current_head()
    digest = hashlib.sha256(b"".join(p.read_bytes() for p in KEY_FILES)).hexdigest()[:16]
    return f"head={head} code={digest}"


def stored_key(conn: Connection, name: str) -> str | None:
    return conn.execute(
        text("SELECT shobj_description(oid, 'pg_database') FROM pg_database WHERE datname = :n"),
        {"n": name},
    ).scalar()


def migrate_and_seed(url: str, *, catalogue: bool) -> None:
    env = {**os.environ, "ASTRA_DATABASE_URL": url}
    py = sys.executable
    subprocess.run([py, "-m", "alembic", "-x", f"url={url}", "upgrade", "head"],
                   cwd=BACKEND, env=env, check=True)  # fmt: skip
    if catalogue:
        subprocess.run([py, "scripts/build_catalogue.py"], cwd=BACKEND, env=env, check=True)


def fresh_blob_dir() -> None:
    """Empty the e2e blob directory (ASTRA_BLOB_DIR), so photos uploaded by tests never reach
    data/blobs and each run starts clean. Only a directory named like "*e2e-blobs" is touched."""
    raw = os.environ.get("ASTRA_BLOB_DIR")
    if not raw:
        raise SystemExit("refusing: set ASTRA_BLOB_DIR to the e2e blob directory")
    path = Path(raw)
    if not path.name.endswith("e2e-blobs"):
        raise SystemExit(f"refusing: e2e blob directory {path} must be named '*e2e-blobs'")
    shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rebuild", action="store_true", help="rebuild the template too")
    args = parser.parse_args()

    url = e2e_url()
    fresh_blob_dir()
    name = make_url(url).database
    template = f"{name}_template"
    t0 = time.monotonic()
    admin = create_engine(make_url(url).set(database="postgres"), isolation_level="AUTOCOMMIT")
    key = template_key()
    with admin.connect() as conn:
        if args.rebuild or stored_key(conn, template) != key:
            print(f"building template {template} ({key})")
            conn.execute(text(f'DROP DATABASE IF EXISTS "{template}" WITH (FORCE)'))
            conn.execute(text(f'CREATE DATABASE "{template}"'))
            tpl_url = make_url(url).set(database=template).render_as_string(hide_password=False)
            migrate_and_seed(tpl_url, catalogue=True)
            conn.execute(text(f"COMMENT ON DATABASE \"{template}\" IS '{key}'"))
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{name}" TEMPLATE "{template}"'))
    admin.dispose()
    migrate_and_seed(url, catalogue=False)
    print(f"e2e database {name} ready in {time.monotonic() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
