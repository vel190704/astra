"""Backup manifest and checks (pure: files and numbers only; the pg_dump/pg_restore/rsync
orchestration lives in scripts/backup.py).

A backup directory holds ``db.dump`` (pg_dump custom format), ``blobs/`` (rsync copy of
data/blobs) and ``manifest.json``: the dump's SHA-256, the row count of every table, the
Alembic revision and the SHA-256 and size of every blob. Verification re-hashes everything
and compares the counts of a restored copy with the manifest.
"""

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

MANIFEST = "manifest.json"
DUMP = "db.dump"
BLOBS = "blobs"
_CHUNK = 1 << 20


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(_CHUNK):
            h.update(chunk)
    return h.hexdigest()


def hash_blobs(root: Path) -> dict[str, int]:
    """{sha256: size} of every file under ``root`` laid out as ``<ab>/<sha256>``; raises
    ValueError if a file's content does not match its name (a damaged store)."""
    out: dict[str, int] = {}
    if not root.exists():
        return out
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        if path.name.startswith(".incoming-"):
            continue  # an interrupted write in the live store; never part of a blob
        digest = sha256_file(path)
        expected = path.relative_to(root).as_posix()
        if expected != f"{digest[:2]}/{digest}":
            raise ValueError(f"blob {expected} does not hash to its name ({digest})")
        out[digest] = path.stat().st_size
    return out


@dataclass
class Manifest:
    created_at_utc: str
    database: str
    alembic_revision: str | None
    pg_dump_version: str
    dump_sha256: str
    dump_size_bytes: int
    row_counts: dict[str, int]
    blobs: dict[str, int] = field(default_factory=dict)
    blob_rows_missing_files: list[str] = field(default_factory=list)

    def write(self, directory: Path) -> Path:
        path = directory / MANIFEST
        path.write_text(json.dumps(asdict(self), indent=2, sort_keys=True) + "\n")
        return path

    @classmethod
    def read(cls, directory: Path) -> "Manifest":
        data: dict[str, Any] = json.loads((directory / MANIFEST).read_text())
        return cls(**data)


def check_files(directory: Path, manifest: Manifest) -> list[str]:
    """Problems with the dump and blob copies of a backup (empty list = intact)."""
    problems = []
    dump = directory / DUMP
    if not dump.exists():
        problems.append("db.dump is missing")
    elif sha256_file(dump) != manifest.dump_sha256:
        problems.append("db.dump does not match its SHA-256 in the manifest")
    try:
        found = hash_blobs(directory / BLOBS)
    except ValueError as exc:
        return [*problems, str(exc)]
    missing = sorted(set(manifest.blobs) - set(found))
    extra = sorted(set(found) - set(manifest.blobs))
    problems += [f"blob {sha} is missing from the backup" for sha in missing]
    problems += [f"blob {sha} is in the backup but not in the manifest" for sha in extra]
    problems += [
        f"blob {sha} has size {found[sha]}, manifest says {size}"
        for sha, size in manifest.blobs.items()
        if sha in found and found[sha] != size
    ]
    return problems


def compare_counts(expected: dict[str, int], restored: dict[str, int]) -> list[str]:
    tables = sorted(set(expected) | set(restored))
    return [
        f"table {t}: {restored.get(t)} rows restored, {expected.get(t)} backed up"
        for t in tables
        if expected.get(t) != restored.get(t)
    ]
