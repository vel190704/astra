"""Back up, verify and restore the journal: Postgres (pg_dump 17 from the container) + blobs.

Usage (from backend/, or via make):
  uv run python scripts/backup.py backup                  # -> <backup dir>/<UTC timestamp>/
  uv run python scripts/backup.py verify [DIR|latest]     # files + a scratch restore + counts
  uv run python scripts/backup.py restore DIR --into NAME # into a NEW database; never overwrites

Settings: ASTRA_DATABASE_URL (the database to back up), ASTRA_BLOB_DIR (default <data>/blobs),
ASTRA_BACKUP_DIR (default <data>/backups), ASTRA_PG_EXEC (how to run Postgres client tools:
default "docker compose exec -T db", so pg_dump matches the 17 server; CI uses docker exec on
its service container).

A backup is never modified after it is written (files made read-only). verify restores into
"<db>_restore_check" (dropped afterwards), compares every table's row count with the manifest
and re-hashes every blob. restore refuses an existing database and copies blobs with
--ignore-existing, so a stored blob is never overwritten (ADR-006).
"""

import argparse
import os
import shlex
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL, make_url

import astra_api.models  # noqa: F401 (registers every table)
from astra_api.core import backup
from astra_api.core.config import get_settings
from astra_api.core.db import Base
from astra_api.modules.journal.models import Blob

REPO = Path(__file__).resolve().parents[2]
READ_ONLY = 0o444


def _url() -> URL:
    return make_url(get_settings().database_url)


def _backup_root() -> Path:
    env = os.environ.get("ASTRA_BACKUP_DIR")
    return Path(env) if env else get_settings().resolved_data_dir / "backups"


def _blob_root() -> Path:
    return get_settings().resolved_blob_dir


def _pg_prefix() -> list[str]:
    return shlex.split(os.environ.get("ASTRA_PG_EXEC", "docker compose exec -T db"))


def _pg(tool: str, *args: str) -> list[str]:
    return [*_pg_prefix(), tool, "-U", _url().username or "astra", *args]


def _run(cmd: list[str], **kw: object) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(cmd, cwd=REPO, check=True, **kw)  # type: ignore[call-overload,no-any-return]


def _counts(url: URL) -> tuple[dict[str, int], str | None]:
    engine = create_engine(url)
    with engine.connect() as conn:
        present = set(inspect(conn).get_table_names())
        counts = {
            t: int(conn.scalar(text(f'SELECT count(*) FROM "{t}"')) or 0)
            for t in sorted(Base.metadata.tables)
            if t in present
        }
        rev = (
            conn.scalar(text("SELECT version_num FROM alembic_version"))
            if ("alembic_version" in present)
            else None
        )
    engine.dispose()
    return counts, rev


def _blob_rows(url: URL) -> list[str]:
    engine = create_engine(url)
    with engine.connect() as conn:
        rows = list(conn.scalars(text(f"SELECT sha256 FROM {Blob.__tablename__}")))
    engine.dispose()
    return rows


def cmd_backup() -> Path:
    if shutil.which("rsync") is None:
        raise SystemExit("rsync is required for backups")
    url = _url()
    now = datetime.now(UTC)
    final = _backup_root() / now.strftime("%Y%m%dT%H%M%SZ")
    target = final.with_name(final.name + ".partial")  # renamed only when complete
    target.mkdir(parents=True, exist_ok=False)
    counts, rev = _counts(url)
    with (target / backup.DUMP).open("wb") as out:
        _run(_pg("pg_dump", "--format=custom", "--no-owner", "-d", url.database or ""), stdout=out)
    raw = _run([*_pg_prefix(), "pg_dump", "--version"], capture_output=True).stdout
    version = raw.decode().strip()
    blobs_src = _blob_root()
    (target / backup.BLOBS).mkdir()
    if blobs_src.exists():
        _run(["rsync", "-a", "--exclude=.incoming-*", f"{blobs_src}/", f"{target / backup.BLOBS}/"])
    blobs = backup.hash_blobs(target / backup.BLOBS)
    missing = sorted(set(_blob_rows(url)) - set(blobs)) if "blob" in counts else []
    dump = target / backup.DUMP
    manifest = backup.Manifest(
        created_at_utc=now.isoformat(),
        database=url.database or "",
        alembic_revision=rev,
        pg_dump_version=version,
        dump_sha256=backup.sha256_file(dump),
        dump_size_bytes=dump.stat().st_size,
        row_counts=counts,
        blobs=blobs,
        blob_rows_missing_files=missing,
    )
    manifest.write(target)
    for p in [dump, target / backup.MANIFEST]:
        p.chmod(READ_ONLY)
    target.rename(final)
    target = final
    print(
        f"backup {target}: {sum(counts.values())} rows in {len(counts)} tables, "
        f"{len(blobs)} blobs, dump {manifest.dump_size_bytes} bytes ({version})"
    )
    if missing:
        print(f"WARNING: {len(missing)} blob rows have no file in data/blobs: {missing[:5]}")
    return target


def _resolve(arg: str) -> Path:
    if arg != "latest":
        return Path(arg)
    dirs = sorted(p for p in _backup_root().glob("*T*Z") if (p / backup.MANIFEST).exists())
    if not dirs:
        raise SystemExit(f"no backups in {_backup_root()}")
    return dirs[-1]


def _restore_db(directory: Path, name: str, *, replace: bool) -> URL:
    url = _url()
    if name in (url.database, "postgres", "template0", "template1"):
        raise SystemExit(f"refusing to restore into {name!r}")
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": name})
        if exists and not replace:
            raise SystemExit(f"database {name!r} exists; restore never overwrites")
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()
    with (directory / backup.DUMP).open("rb") as dump:
        _run(_pg("pg_restore", "--no-owner", "--exit-on-error", "-d", name), stdin=dump)
    return url.set(database=name)


def _drop(name: str) -> None:
    admin = create_engine(_url().set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin.dispose()


def cmd_verify(arg: str) -> int:
    directory = _resolve(arg)
    manifest = backup.Manifest.read(directory)
    problems = backup.check_files(directory, manifest)
    scratch = f"{manifest.database}_restore_check"
    if not problems:
        try:
            restored = _restore_db(directory, scratch, replace=True)
            counts, rev = _counts(restored)
            problems += backup.compare_counts(manifest.row_counts, counts)
            if rev != manifest.alembic_revision:
                problems.append(
                    f"alembic revision {rev}, manifest says {manifest.alembic_revision}"
                )
            if "blob" in counts:
                unknown = sorted(set(_blob_rows(restored)) - set(manifest.blobs))
                expected_missing = set(manifest.blob_rows_missing_files)
                problems += [
                    f"blob row {sha} has no file in the backup"
                    for sha in unknown
                    if sha not in expected_missing
                ]
        finally:
            _drop(scratch)
    if problems:
        print(f"verify FAILED for {directory}:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(
        f"verify OK: {directory} (dump hash, {len(manifest.blobs)} blobs re-hashed, "
        f"restore into {scratch} with matching row counts in "
        f"{len(manifest.row_counts)} tables)"
    )
    return 0


def cmd_restore(arg: str, into: str) -> int:
    directory = _resolve(arg)
    manifest = backup.Manifest.read(directory)
    problems = backup.check_files(directory, manifest)
    if problems:
        print("backup is damaged; not restoring:", *problems, sep="\n  - ")
        return 1
    restored = _restore_db(directory, into, replace=False)
    counts, _ = _counts(restored)
    problems = backup.compare_counts(manifest.row_counts, counts)
    _blob_root().mkdir(parents=True, exist_ok=True)
    _run(["rsync", "-a", "--ignore-existing", f"{directory / backup.BLOBS}/", f"{_blob_root()}/"])
    if problems:
        print("restored, but counts differ:", *problems, sep="\n  - ")
        return 1
    print(
        f"restored {directory} into database {into!r} and blobs into {_blob_root()} "
        f"(existing blobs left untouched). Point ASTRA_DATABASE_URL at {into!r} to use it."
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("backup")
    v = sub.add_parser("verify")
    v.add_argument("dir", nargs="?", default="latest")
    r = sub.add_parser("restore")
    r.add_argument("dir")
    r.add_argument("--into", required=True, help="name of a new database")
    args = parser.parse_args()
    if args.cmd == "backup":
        cmd_backup()
        return 0
    if args.cmd == "verify":
        return cmd_verify(args.dir)
    return cmd_restore(args.dir, args.into)


if __name__ == "__main__":
    sys.exit(main())
