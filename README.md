# ASTRA

A personal, local-first astronomical research platform: observing planner, sky explorer,
observation journal, TESS light-curve lab and FITS photometry. Single user, bound to
`127.0.0.1`. Default site: Chennai (13.0827° N, 80.2707° E, 6 m, Asia/Kolkata).

Design: [docs/PLAN.md](docs/PLAN.md) · decisions: [docs/adr/](docs/adr/) · rules for Claude Code: [CLAUDE.md](CLAUDE.md)

## Quick start

Prerequisites: Docker (with Compose), [uv](https://docs.astral.sh/uv/), Node 22 and pnpm 10, GNU make,
`rsync` (backups), and the system libraries the PDF export (WeasyPrint) needs: Pango, HarfBuzz
and fontconfig. Most desktop Linux systems already have them. Otherwise, on Debian/Ubuntu run
`sudo apt install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 libfontconfig1`.

```bash
git clone https://github.com/vel190704/astra.git && cd astra
cp .env.example .env
make install      # Python 3.12 venv (uv), frontend deps (pnpm), pre-commit hooks
make fetch-data   # JPL DE440s ephemeris (~33 MB), SHA-256 verified
make catalogue    # stars + deep-sky objects (~60 MB download, pinned checksums; ~1.5 min)
make dev          # Postgres in Docker + API on :8000 + web on :5173, with reload
```

Open <http://127.0.0.1:5173>. API docs: <http://127.0.0.1:8000/api/v1/docs>.
Health: `curl 127.0.0.1:8000/api/v1/health`.

The **Dashboard** shows tonight at the default location: local/UTC clock, Sun and twilight
timeline, Moon phase and rise/set, planets (alt/az now, rise/transit/set, magnitude,
constellation, "visible tonight"), and the next 30 days of events. `?fmt=dec` switches angles
to decimal; `?loc=<location id>` picks another saved location. The same data comes from
`GET /api/v1/sky/summary`, `/sky/planets` and `/sky/events`; each response's `meta` states its
frame, refraction and UT1 source (ADR-012).

**Search** (sidebar) finds stars and deep-sky objects by name or designation: "M 42",
"NGC1976", "Orion Nebula", "α Ori", "alf Ori", "58 Ori", "HIP 27989". Each object page shows
its catalogue values (as published, with frame and epoch), its position moved to today by
proper motion, its names and their sources and licences, and an altitude chart for tonight.
Sources and licences: [docs/science/sources.md](docs/science/sources.md).

The **Sky Explorer** draws the sky above the location as a zenith-centred map (north up,
east left, as a planisphere held overhead): stars to V 6.5 coloured by B−V, planets, the Moon
with its lit side toward the Sun, Messier and bright NGC/IC objects, constellation lines and
boundaries, and the Milky Way. Drag to pan, scroll to zoom, double-click to reset, click for
details. The slider moves ±12 h in 10-minute steps; neighbouring steps are prefetched.
**Night mode** (sidebar) turns the whole app red. `?fps=1` shows a frame-rate overlay.

Measure the map's frame rate (needs a running API and web with the catalogue built; this runs
a second pair on 8001/5174 so `make dev` is untouched):

```bash
(cd backend && uv run uvicorn astra_api.main:create_app --factory --port 8001) &
(cd frontend && ASTRA_WEB_PORT=5174 ASTRA_API_URL=http://127.0.0.1:8001 pnpm exec vite) &
cd frontend && ASTRA_PERF_URL=http://127.0.0.1:5174 pnpm exec playwright test -c perf/playwright.perf.config.ts
```

**Tonight's targets** (dashboard) ranks the Moon, the planets, named stars to V 2.0, every
Messier object and NGC/IC objects to V 9 by a transparent score (PLAN.md): altitude × time
high in darkness (geometry) × brightness against your limiting magnitude × moonlight × cloud
(observing conditions). Click a row for the breakdown. Choose naked eye, 50 mm binoculars, a
custom aperture, or one of **my equipment** setups (telescope + eyepiece; the score uses its
aperture, and its magnification, exit pupil and field are shown). Set your location's **NELM** in Settings: without it 6.0 is assumed. The
tunable constants are in `backend/src/astra_science/targets.py` (`ScoringConstants`).

**Equipment** (Settings): telescopes, eyepieces, Barlows, cameras and filters. ASTRA computes
the optics of every combination (magnification, true field, exit pupil, focal ratio, image
scale, sensor field) and warns above 2×D or outside a 0.5–7 mm exit pupil.

**Journal** (`/journal`): one session per location and night (the evening's date, rolling
over at sunrise). Press **Start session** on the night itself to snapshot the Sun and Moon
(altitude, geocentric and topocentric illumination), twilight and darkness, and the cloud
forecast as it stood. Record seeing (Antoniadi I–V), transparency (1–5), NELM and SQM (each with how it was
obtained: visual estimate, SQM meter or instrument), then
log observations of a catalogue object or a planet, the Moon or the Sun. Each one records its
equipment (optics are computed and frozen), your notes, and separate conclusions. A past night
can be started with the time it began. Its Sun, Moon and twilight are then computed for that
time, and the forecast is left out (forecasts are not archived). Times may not lie in the future. **Add to plan** on
tonight's targets creates planned entries. Photos (JPEG, PNG, HEIC) are stored once, read-only,
under `data/blobs/<ab>/<sha256>` (`ASTRA_BLOB_DIR`; e2e uses a throwaway one), and marked display-only. HEIC gets a JPEG copy for the
browser. Once 3 sessions at a location have a NELM, Settings suggests their median. Nothing
changes until you press Apply. The form is built for night mode: 48 px targets, and selection
shown by ✓ and a heavy border rather than colour.

**Journal history** (`/journal/history`) lists observations from every night, filtered by
status, object type, night range, location, telescope, eyepiece or camera. The filters live in
the URL. Tick two rows and press **Compare** to see their notes, conclusions, conditions (with
method), snapshot and photos side by side. **Export CSV / PDF** downloads the same filtered set.
The CSV starts with `#` lines naming each column's data class, so read it with
`pd.read_csv(path, comment="#")`. The PDF marks every value M/C/D.

**Cloud forecast** comes from Open-Meteo, at most once an hour per location. It is off while
`ASTRA_OFFLINE=1` (the default in `.env.example`): set `ASTRA_OFFLINE=0` in `.env` to enable it.
Without a forecast the cloud factor is not counted and the UI says "no forecast".

**End-to-end tests**: `make e2e` runs the Playwright tests against their own API (:8001) and web
(:5174) servers, offline, on their own database `astra_e2e`. It never uses the dev database.
Each run drops `astra_e2e` and clones it fresh from `astra_e2e_template`, which holds the
migrations, Chennai and the catalogue. The template is built on the first run (about 80 s, from
the verified files in `data/catalogue`) and rebuilt when migrations or catalogue code change.
Tests may create and delete data freely. Script: `backend/scripts/e2e_db.py` (`--rebuild` forces
the template). The first run also needs `cd frontend && pnpm exec playwright install chromium`.
CI runs the same suite.

Keep the Earth-orientation data fresh. Every card shows "IERS: measured to <date>, predicted
to <date>": the last day with a measured UT1−UTC value and the end of the IERS predictions.
`/health` counts staleness from the **measured** date (`iers_data_date`), not the file's
release or the prediction end; when that is more than 90 days ago it warns. Then run `cd backend && uv lock --upgrade-package astropy-iers-data && uv sync`, then
`make golden` and review the diff.

### Database port: 5433

The Docker Postgres is published on **`127.0.0.1:5433`**, not the default 5432, so it can run
alongside a system Postgres. Both databases live in that container: `astra` (dev) and
`astra_test` (wiped by the test suite). To connect by hand:

```bash
psql postgresql://astra:astra@127.0.0.1:5433/astra
```

The port appears in `compose.yaml`, `.env.example` (`ASTRA_DATABASE_URL`,
`ASTRA_TEST_DATABASE_URL`) and the defaults in `backend/src/astra_api/core/config.py`.
CI uses the same port. To change it, change all of them.

## Everyday commands

| Command | What it does |
| --- | --- |
| `make dev` | Postgres container, migrations, API + web with hot reload (Ctrl-C stops API + web) |
| `make test` | Offline backend tests (pytest, network blocked) + frontend tests (Vitest) |
| `make test-network` | Live archive checks (JPL Horizons); also runs nightly in CI |
| `make lint` | ruff, import-linter contracts, ESLint, Prettier |
| `make types` | Regenerates the OpenAPI spec + TypeScript client, then mypy + tsc |
| `make catalogue` | Download (pinned, verified) and load Hipparcos, IAU star names, OpenNGC and d3-celestial into Postgres; safe to re-run |
| `make golden` | Re-fetches golden values from Horizons — **review the diff** before committing |
| `make migrate` | Apply Alembic migrations to the dev database |
| `make backup` | Dump the database (pg_dump 17 in the container) and copy the blobs into `data/backups/<UTC>` with a manifest |
| `make backup-verify [DIR=…]` | Re-hash a backup and restore it into a scratch database to compare row counts (default: latest) |
| `make restore DIR=… INTO=…` | Restore a backup into a **new** database `INTO` and add its blobs |

### Backups

`make backup` writes `data/backups/<UTC timestamp>/` with `db.dump` (pg_dump custom format),
`blobs/` (rsync copy) and `manifest.json`. The manifest records the dump's SHA-256, row counts
per table, the Alembic revision, the pg_dump version and every blob's hash and size. The
directory is written as `<timestamp>.partial` and renamed only when complete, so a failed
backup never looks like a good one.

`make backup-verify` re-hashes the dump and every blob, restores the dump into
`<db>_restore_check`, compares row counts with the manifest and drops the scratch database.

`make restore DIR=data/backups/<ts> INTO=astra_restored` never overwrites. It refuses an
existing database (and the source, `postgres` and templates), and copies blobs with
`rsync --ignore-existing`. Blobs are content-addressed, so an existing blob is already the
same file. To use the restored database, point `ASTRA_DATABASE_URL` at it. Settings:
`ASTRA_DATABASE_URL` (which database to back up), `ASTRA_BACKUP_DIR`, `ASTRA_BLOB_DIR`.
CI runs a backup, verify, damaged-copy, restore and re-verify cycle on every push.

## Layout

```
backend/   uv project: src/astra_science (pure astronomy), src/astra_api (FastAPI), migrations/, scripts/, tests/
frontend/  Vite + React + TypeScript; src/api/ is generated from the OpenAPI spec
data/      git-ignored: ephemeris/, blobs/, backups/, catalogue/, cache/
docs/      plan, ADRs, science sources, upstream/ (reports for upstream libraries)
```
