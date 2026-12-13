"""Backup manifest checks: blob re-hashing, damaged or missing files, row-count comparison."""

import hashlib
import os
from pathlib import Path

import pytest

from astra_api.core import backup, storage


def _backup(tmp_path: Path) -> tuple[Path, backup.Manifest]:
    d = tmp_path / "20261213T120000Z"
    blobs = d / backup.BLOBS
    a = storage.put(blobs, b"photo one")
    b = storage.put(blobs, b"photo two")
    (d / backup.DUMP).write_bytes(b"PGDMP fake dump")
    m = backup.Manifest(
        created_at_utc="2026-12-13T12:00:00+00:00",
        database="astra",
        alembic_revision="0006",
        pg_dump_version="pg_dump (PostgreSQL) 17.2",
        dump_sha256=hashlib.sha256(b"PGDMP fake dump").hexdigest(),
        dump_size_bytes=15,
        row_counts={"blob": 2, "observation": 5},
        blobs={a.sha256: 9, b.sha256: 9},
    )
    m.write(d)
    return d, m


def test_intact_backup_round_trips(tmp_path: Path) -> None:
    d, m = _backup(tmp_path)
    assert backup.Manifest.read(d) == m
    assert backup.check_files(d, m) == []


def test_damaged_blob_is_detected(tmp_path: Path) -> None:
    d, m = _backup(tmp_path)
    victim = next(p for p in (d / backup.BLOBS).rglob("*") if p.is_file())
    os.chmod(victim, 0o644)
    victim.write_bytes(b"bit rot")
    problems = backup.check_files(d, m)
    assert len(problems) == 1
    assert "does not hash to its name" in problems[0]


def test_missing_extra_and_dump_problems(tmp_path: Path) -> None:
    d, m = _backup(tmp_path)
    gone = next(p for p in (d / backup.BLOBS).rglob("*") if p.is_file())
    gone.unlink()
    storage.put(d / backup.BLOBS, b"not in the manifest")
    (d / backup.DUMP).write_bytes(b"truncated")
    problems = backup.check_files(d, m)
    assert problems[0] == "db.dump does not match its SHA-256 in the manifest"
    assert any(p.endswith("is missing from the backup") for p in problems)
    assert any(p.endswith("is in the backup but not in the manifest") for p in problems)


def test_interrupted_writes_are_ignored(tmp_path: Path) -> None:
    root = tmp_path / "blobs"
    stored = storage.put(root, b"x")
    (stored.path.parent / ".incoming-abc").write_bytes(b"partial")
    assert backup.hash_blobs(root) == {stored.sha256: 1}


def test_compare_counts() -> None:
    assert backup.compare_counts({"a": 1, "b": 2}, {"a": 1, "b": 2}) == []
    assert backup.compare_counts({"a": 1, "b": 2}, {"a": 1, "b": 1, "c": 0}) == [
        "table b: 1 rows restored, 2 backed up",
        "table c: 0 rows restored, None backed up",
    ]


@pytest.mark.parametrize("name", ["ab/" + "0" * 64, "zz/notahash"])
def test_misplaced_files_are_damage(tmp_path: Path, name: str) -> None:
    path = tmp_path / name
    path.parent.mkdir(parents=True)
    path.write_bytes(b"data")
    with pytest.raises(ValueError, match="does not hash to its name"):
        backup.hash_blobs(tmp_path)
