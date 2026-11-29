# ADR-006: Content-addressed, immutable file store

**Status:** Accepted

## Context
Originals (FITS frames, light curves, photos) must never be overwritten, and provenance
needs a stable identity for every file.

## Decision
Files are stored at `data/blobs/<sha256[:2]>/<sha256>`, written once with `0444`
permissions. Originals and outputs are immutable. `data/` is a bind-mounted volume,
outside git. Reproducible downloads live in `data/ephemeris/` and `data/catalogue/`
(fetched by scripts with pinned checksums); `data/cache/` and `data/exports/` are
safe to delete.

## Consequences
- Free deduplication.
- File hashes feed provenance directly.
- Backup is `pg_dump` plus `rsync` of `data/blobs`.

## Revisit when
Moving to object storage (the same layout works).
