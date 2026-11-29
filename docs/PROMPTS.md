# ASTRA — Claude Code master prompts

Use one Claude Code conversation per prompt. Start each in **plan mode**, review the plan, then approve.
Before each milestone prompt, update the "Current milestone" line in `CLAUDE.md`.

---

## P0 — Bootstrap the repo (once)

```text
This is a new, empty repository for ASTRA. Read CLAUDE.md and docs/PLAN.md fully before doing anything.

Task: set up the repository foundations only. Do not write application code yet.

1. Run `git init` and set `main` as the default branch.
2. Create docs/adr/ with one file per row of the "Key technical decisions" table in PLAN.md
   (ADR-001 to ADR-011), using this format: Title, Status (Accepted), Context, Decision,
   Consequences, Revisit when. Keep each one under 40 lines and do not invent decisions that aren't in the plan.
3. Create docs/ideas.md (an empty parking lot with a one-line header) and docs/science/sources.md
   (a table of the data sources from PLAN.md with a "licence verified?" column, all set to "no").
4. Add .gitignore (Python, Node, VS Code, .env, data/, *.bsp, *.fits, *.fit, *.fz, notebooks/.ipynb_checkpoints),
   .editorconfig, and .env.example with ASTRA_DATABASE_URL, ASTRA_DATA_DIR, ASTRA_DEFAULT_LOCATION, ASTRA_OFFLINE.
5. Create an empty top-level folder layout matching "Repository layout" in PLAN.md, but only the
   folders M1 needs (backend/, frontend/, docs/, notebooks/, data/ with a .gitkeep). Do not create later-milestone folders.
6. Make the first commit: "chore: bootstrap ASTRA repository".

Before you start, tell me anything in PLAN.md or CLAUDE.md that you think is inconsistent or risky.
Then show me your plan and wait for my approval.
```

---

## P1 — Milestone 1: Foundation

```text
We are on Milestone 1 (Foundation) only. Read CLAUDE.md, docs/PLAN.md (especially "Milestones in detail",
"M1 task checklist", "Data model", "API contracts", "Dev environment, tooling and CI") and docs/adr/.

Goal: a running skeleton. `make dev` brings it up, CI is green, and one golden-file ephemeris test passes.

Scope:
- Backend (backend/): uv project on Python 3.12, src layout with two packages: astra_science and astra_api.
  FastAPI app factory with lifespan; pydantic-settings config; structlog JSON logging with request ID;
  RFC 9457 problem+json error handler; routes under /api/v1.
- Database: compose.yaml with postgres:17 (pg_trgm enabled) and a separate test database;
  SQLAlchemy 2.0 (typed, sync engine); Alembic. First migration: `location` and `app_setting` exactly as in the
  Data model table. Seed Chennai (13.0827, 80.2707, 6 m, Asia/Kolkata, default) in a data migration.
- Module `locations`: router/service/schemas/models with full CRUD + tests. Exactly one default location is enforced.
- GET /api/v1/health: DB status, ephemeris loaded (bool + file name), app version.
- astra_science/ephemeris.py: load de440s.bsp once from ASTRA_DATA_DIR/ephemeris. Turn off Skyfield and
  Astropy network downloads in tests.
- scripts/fetch_ephemeris.py: download de440s.bsp and verify its SHA-256 (compute and pin it on the first run, and tell me).
- scripts/make_golden.py: use astroquery.jplhorizons to fetch Jupiter's astrometric geocentric RA/Dec for
  6 fixed UTC dates in 2026–2027 and write tests/science/golden/jupiter_radec.json (including query
  parameters and retrieval time). Then add one test comparing astra_science with the golden file at ≤ 1 arcsec.
  Explain exactly which Skyfield quantity matches Horizons' "astrometric RA/Dec" and why.
- import-linter contract: astra_science must not import astra_api, fastapi or sqlalchemy.
- Frontend (frontend/): pnpm + Vite + React + TypeScript (strict) + Tailwind + React Router + TanStack Query.
  A dark observatory layout with sidebar nav: Dashboard, Sky Explorer, Observation Journal, Image Observatory,
  Stellar Lab, Research Data Hub, Settings (empty placeholder pages except Settings).
  The Settings page lists, creates, edits and deletes locations and sets the default.
  API client generated with openapi-typescript + openapi-fetch into src/api/.
- Tooling: Makefile (dev, test, test-network, lint, types, golden, fetch-data), ruff, mypy (strict on astra_science),
  eslint, prettier, vitest, pre-commit (including a 5 MB file-size guard).
- CI: .github/workflows/ci.yml (lint, types, offline tests with a Postgres service, frontend build and tests;
  cache uv, pnpm and data/ephemeris) and nightly.yml (pytest -m network, manual trigger + cron).
- README quick-start: clone to running app in at most 5 commands.

Out of scope: any sky calculations beyond the single Jupiter golden test, auth, the worker, and catalogues.

Process:
1. Plan first: list files, dependencies with versions, the migration, endpoints and tests. Flag any
   version-compatibility risks (numpy 2, astropy, skyfield, lightkurve later). Wait for my approval.
2. Implement in small commits, keeping `make lint types test` green after each one.
3. Finish with: how to run it, the exit-criteria checklist from PLAN.md ticked or not, and a list of
   things I should verify by hand.
```

---

## P2 — Milestone 2: Sky engine + Dashboard

```text
We are on Milestone 2 (Sky engine + Dashboard). Read CLAUDE.md, PLAN.md ("Scientific engine",
"API contracts", "Testing and scientific validation") and the ADRs. M1 is complete.

Goal: an accurate dashboard for tonight at the default location.

Science (astra_science, pure, fully typed, docstrings citing method/reference):
- timescales.py: UTC↔TT/TDB via Skyfield; twilight thresholds (civil −6°, nautical −12°, astronomical −18°).
- coordinates.py: astrometric/apparent RA/Dec, topocentric alt/az with refraction on/off
  (default 10 °C, 1010 mbar), angular separation, constellation lookup.
- visibility.py: rise/transit/set (Skyfield almanac; Sun −0.8333°, Moon with parallax and semi-diameter,
  points −0.5667°), 5-min altitude curves, dark window.
- events.py: Moon phases, oppositions, conjunctions < 2°, greatest elongations of Mercury and Venus in a date range.
- Planet apparent magnitudes (Skyfield's planetary_magnitude where supported; say which planets it can't do).

Validation (do this first, test-driven):
- Extend make_golden.py: 8 planets × 6 dates RA/Dec (≤ 1″); alt/az for Chennai with refraction off (≤ 5″);
  Sun/Moon rise/set and twilight for 6 dates (≤ 60 s); Moon illumination (≤ 0.5 percentage points).
- Cross-engine test: Sirius, Polaris and Canopus alt/az from Skyfield vs Astropy AltAz (≤ 2″).
- Hypothesis property tests: alt in [−90, 90], az in [0, 360), RA/Dec round-trips.
- If a tolerance fails, do not loosen it. Investigate and explain the physical cause (light-time,
  aberration, refraction, frame, ΔT) to me first.

API: GET /sky/summary, /sky/planets, /sky/events with the `meta` envelope from PLAN.md.
Compute with lru_cache keyed on (location, date, settings hash).

Frontend: Dashboard cards — location + local/UTC clock, Sun and twilight timeline for tonight, Moon
(phase drawing, illumination %, rise/set), planets table (alt/az now, rise/transit/set, magnitude,
constellation, a "visible tonight" badge), upcoming events list. Sexagesimal/decimal toggle. Data-class badges.

Plan first and wait for my approval. Then build it test-first in small commits.
End with a table comparing 5 of our values for tonight against Stellarium values I'll fill in.
```

---

## P3 — Milestone 3: Sky Explorer → v0.1

```text
We are on Milestone 3 (Sky Explorer). Read CLAUDE.md, PLAN.md ("Catalogues and external sources",
"Frontend → Sky map", "Tonight's targets") and the ADRs. M2 is complete.

Goal: release v0.1 — a planetarium-style explorer I use every evening.

1. scripts/build_catalogue.py (idempotent): Hipparcos via skyfield.data.hipparcos (all stars for search,
   flag V ≤ 6.5 for the map), IAU/WGSN proper names, OpenNGC (Messier/NGC/IC), d3-celestial constellation
   lines, boundaries and Milky Way GeoJSON. Store source and licence for each in docs/science/sources.md and the DB.
   Migration: celestial_object and object_alias (pg_trgm index). Apply proper motion to the requested epoch.
2. Search: GET /objects/search (normalises "M 42", "m42", "NGC1976", "Orion Nebula" to the same object; fuzzy by trigram).
   GET /objects/{id}, GET /objects/{id}/visibility (properties table + altitude curve with twilight shading).
3. GET /sky/map: server-side alt/az for stars, planets, Moon and DSOs at a time plus a magnitude limit.
4. Frontend sky map: canvas + d3-geo stereographic zenith projection; layers (horizon, cardinal points,
   alt/az grid, constellation lines and boundaries, stars sized by magnitude, planets, Moon with phase, DSO symbols);
   pan/zoom; click hit-testing with a quadtree; ±12 h time slider in 10-min steps with debounced refetch;
   a red night mode. Target: 60 fps on my laptop — measure it and tell me the number.
5. Weather: Open-Meteo adapter (cloud cover low/mid/high, 1 h cache, offline → "no forecast" badge).
6. Tonight's targets: astra_science/targets.py implementing the multiplicative score from PLAN.md with
   a per-factor breakdown; GET /sky/targets/tonight; a dashboard card showing why each target ranks where it does.
   Settings: Bortle class and NELM for the location.
7. Playwright smoke test per page. Tag v0.1.0.

Clearly separate geometric visibility from observing conditions in both API and UI.
Plan first, split into 3–4 sub-milestones, and wait for approval.
```

---

## P4 — Milestone 4: Observation Journal → v0.2

```text
We are on Milestone 4 (Observation Journal). Read CLAUDE.md, PLAN.md ("Data model", "Module designs →
Observation Journal", "Jobs, caching and storage → File storage") and the ADRs. v0.1 is in daily use.

Build: equipment (telescope, eyepiece, camera, filter) with astra_science/optics.py (magnification,
true FOV, exit pupil, max useful magnification warning) + exact unit tests; observing sessions that
snapshot Sun/Moon/cloud conditions at start; observations (visual/imaging) with Antoniadi seeing and
1–5 transparency; content-addressed blob storage (sha256, read-only files, dedup) and media upload
(phone JPEG/HEIC tagged display-only); "add to tonight's plan" from targets; history with filters
(object type, date, equipment); compare two observations side by side; CSV export (pandas) and
PDF export (WeasyPrint template); `make backup` (pg_dump + rsync of blobs).

Keep personal visual notes, measurements and conclusions in separate fields/tables as PLAN.md specifies.
Plan first and wait for approval.
```

---

## P5 — Milestone 5: Research Data Hub → v0.3

```text
We are on Milestone 5 (Research Data Hub). Read CLAUDE.md, PLAN.md ("Provenance and data classes",
"Jobs, caching and storage", "Module designs → Research Data Hub") and the ADRs.

Build, in this order:
1. core/provenance.py: data_class enum; processing_run model; run_analysis() wrapper (input hashes, full params
   including defaults, library versions, git SHA, status, log). Test that a re-run reproduces identical output.
2. Job queue: job table, enqueue service, worker entrypoint (FOR UPDATE SKIP LOCKED, retries with backoff,
   stale-lock requeue after 15 min), a `worker` service in compose, GET /jobs/{id}, frontend polling hook.
3. external_cache with per-source TTLs.
4. Integrations behind one Protocol (search → candidates, fetch → DatasetDraft): SIMBAD (resolver, aliases written
   back to the local catalogue) and MAST/TESS via lightkurve (search sectors, download as a job, store FITS as blob,
   dataset row with units/licence/metadata, retrieval recorded as a processing_run). Point lightkurve's cache at data/cache.
5. UI: Data Hub search, dataset page, provenance lineage graph, "copy acknowledgement" button.
Integration tests use recorded HTTP (pytest-recording); live tests are marked network.
Plan first and wait for approval.
```

---

## P6 — Milestone 6: Stellar Lab → v0.4

```text
We are on Milestone 6 (Stellar Lab). Read CLAUDE.md, PLAN.md ("Module designs → Stellar Lab",
"Testing and scientific validation") and the ADRs. Provenance and jobs exist (M5).

Implement the 7-step pipeline from PLAN.md as pure functions in astra_science/timeseries/, each step's
parameters stored in its processing_run: flux selection (PDCSAP default), quality mask, NaN removal,
asymmetric outlier clipping that preserves dips, per-sector normalisation and stitching, flatten with
transit-masked second pass, Lomb–Scargle (period, power, FAP), BLS (duration grid 0.03–0.3 d; period, t0,
depth, duration, SNR), phase folding, odd/even depth and secondary-eclipse checks.

Validation first: synthetic injected sinusoid and box transits (data_class simulated) recovered within 0.1%;
network tests recovering published periods for three reference targets. Before writing those tests, show me
the target IDs and reference values you plan to use, with their source (NASA Exoplanet Archive / VSX), so I can check them.

UI: Plotly scattergl light curve, periodogram, folded curve, parameter panel, report PDF, Reproduce button.
Generated text must say "transit-like candidate signal" and never "planet" or "discovery".
Plan first and wait for approval.
```

---

## P7 — Milestone 7: Image Observatory → v1.0

```text
We are on Milestone 7 (Image Observatory). Read CLAUDE.md, PLAN.md ("Module designs → Image Observatory")
and the ADRs.

Build: FITS ingest (astropy.io.fits; header parsing, WCS if present; DSLR RAW via rawpy to linear;
reject JPEG for measurement), server-rendered display PNGs (asinh/ZScale stretch) with a pan/zoom canvas
viewer and source overlays; optional calibration with ccdproc (master bias/dark/flat as blobs);
Background2D background and RMS; DAOStarFinder detection with FWHM estimated from the image; aperture +
annulus photometry with calc_total_error; differential photometry against comparison stars I pick;
everything through run_analysis. Stretch goal: astroalign + sigma-clipped stacking.

Validation first: synthetic Gaussian star fields with known flux and noise (flux within 1%, error bars cover the truth ~68% of the time).
Visual enhancement and measurement must be separate code paths and clearly labelled in the UI.
Plan first and wait for approval.
```

---

## Reusable prompts

**Resume a session**
```text
Read CLAUDE.md and docs/PLAN.md. Run `git log --oneline -20` and `git status`, and check the current
milestone's checklist in PLAN.md. Tell me what is done, what is in progress, and the next 3 steps. Don't change anything yet.
```

**Milestone review (before ticking it off)**
```text
Review the current milestone against its exit criteria in docs/PLAN.md. Run `make lint types test`.
Act as a strict reviewer: list scientific-correctness risks, missing tests, CLAUDE.md rule violations
(purity of astra_science, units in names, UTC, provenance), and code smells. Rank by severity. Don't fix anything yet.
```

**Teach me the science behind this**
```text
Explain the astronomy behind <function/file> as if to an engineer new to astronomy: the physical
concepts, the coordinate frames and time scales involved, what each step of the code does and why, and
one number I can verify myself in Stellarium or JPL Horizons, with exact steps to do it.
```

**Debug a scientific mismatch**
```text
Our value for <quantity> differs from <reference> by <amount>. Do not change tolerances. List the possible
physical and definitional causes (light-time, aberration, nutation, refraction, frame, epoch, ΔT, topocentric vs
geocentric, horizon definition), write a small script that tests each hypothesis, and report which one explains the difference.
```
