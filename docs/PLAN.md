# ASTRA — System Design & Implementation Plan

Nov 29, 2026 · @Vel

## Summary

ASTRA stays a Python-first modular monolith, but this plan tightens it in six places so that the scientific core stays correct, testable and reusable from day one.

1. **A pure science package.** All astronomy goes into `astra_science`, a library with no FastAPI or database imports. The API, the worker, tests and your Jupyter notebooks all call the same code.
2. **One engine per job.** Skyfield + JPL DE440s handles Solar System positions, rise/set and events. Astropy handles time, units, coordinates, FITS and periodograms. Astroplan is dropped from v0.1 because it duplicates Skyfield and pulls in network-dependent IERS tables.
3. **Provenance as a data model.** Every dataset, file and result is tagged `measured`, `catalogue`, `derived` or `simulated`. Every analysis is a `processing_run` that records the algorithm, parameters, input hashes and library versions.
4. **A real sky map.** The map is drawn on HTML canvas with d3-geo. Plotly is kept for light curves and periodograms, where it fits well.
5. **Background jobs without Redis.** A Postgres `job` table with `SKIP LOCKED` and one worker container is enough for TESS downloads and BLS searches.
6. **Golden-file validation.** Ephemeris tests compare against JPL Horizons values that are saved in the repo, with stated tolerances. Tests never call the network.

The roadmap adds a Milestone 0 (a notebook spike) and gives every milestone exit criteria plus a learning goal, so the code and your astronomy knowledge grow together. v0.1 (Dashboard + Sky Explorer) is about 7 part-time weeks away. Stellar Lab follows about 7 weeks later.

## Scope

v0.1 is a single-user, local-first observing planner for Chennai that you can open every evening. v1.0 adds the journal, TESS light-curve analysis and basic FITS photometry.

| Release | Includes | Done when |
| --- | --- | --- |
| v0.1 “Tonight” | Dashboard (Sun, Moon, twilight, planets, tonight's targets), Sky Explorer (map, search, object detail, time slider), saved locations | Planet positions match JPL Horizons within 1 arcsec (RA/Dec). Rise/set times match within 1 min. You use it on 5 real evenings. |
| v0.2 “Logbook” | Equipment profiles, observation sessions, photo uploads, CSV/PDF export | Your last 10 observations are logged in it |
| v0.3 “Archive” | Provenance model, job queue, SIMBAD resolver, TESS search and download | One TESS light curve downloads, gets cached and shows its full provenance |
| v0.4 “Stellar Lab” | Light-curve cleaning, Lomb–Scargle, BLS, phase folding, reports | Recovers published periods of 3 reference stars within 0.1% |
| v1.0 “Imaging” | FITS viewer, background, star detection, aperture and differential photometry | Photometry of a reference field agrees with catalogue magnitudes within the stated error |

**Non-goals until v1.0:** user accounts and authentication (the app binds to localhost), cloud deployment, ML, spectroscopy, plate solving, telescope control (INDI), Gaia/SDSS beyond name lookups, mobile layout, eclipse prediction.

**Chennai reality check:** the sky is about Bortle 8–9 and cloudy through the Oct–Dec monsoon. Recommendations must weight cloud cover and limiting magnitude heavily. The Moon, planets, double stars and bright clusters will be your real v0.1 targets. Most galaxies will not be.

## Architecture

```mermaid
flowchart TD
  SPA["React SPA (Vite, TS, Tailwind)<br/>d3-geo sky map · Plotly charts"] -->|"REST /api/v1, OpenAPI-typed client"| API
  subgraph APP["astra_api · one Docker image, two processes"]
    API["API (uvicorn)<br/>routers → services, integrations + cache"] -->|job row| WK["Worker<br/>polls job table (SKIP LOCKED)"]
  end
  APP -->|plain function calls| SCI["astra_science (pure library, no web/DB)<br/>time · ephemeris · coordinates · visibility · events · targets · optics · timeseries · imaging"]
  NB["Jupyter notebooks + pytest"] --> SCI
  APP --> PG[("PostgreSQL 17<br/>tables · jobs · API cache")]
  APP --> FS[("File store data/<br/>immutable SHA-256 blobs")]
  APP --> EXT["Public archives<br/>MAST/TESS · SIMBAD · Horizons · Gaia DR3 · Open-Meteo"]
```

The API and the worker are the same codebase run as two processes. They talk through the Postgres `job` table, not directly. Only they touch storage and the network; `astra_science` gets plain arrays and returns plain results, which is what makes it testable and usable from notebooks.

## Key technical decisions

Each row becomes an Architecture Decision Record in `docs/adr/` (about one page: context, decision, consequences). Claude Code must read these before it changes architecture.

| ADR | Decision | Why | Revisit when |
| --- | --- | --- | --- |
| 001 | Modular monolith: one FastAPI app plus one worker process from the same codebase | One developer, one deploy. Module boundaries are kept by an import linter, not by network calls. | A module needs to scale on its own |
| 002 | Pure `astra_science` package; the API depends on it, never the other way | Science is testable without HTTP or DB, and reusable in notebooks | Never |
| 003 | Skyfield + DE440s for Solar System work; Astropy for time, units, frames, FITS and timeseries; no Astroplan in v0.1 | Two engines that both compute alt/az give two slightly different answers. One owner per calculation. | You need Astroplan's constraint scheduler for multi-night planning |
| 004 | Internal time is UTC (`timestamptz` in DB, TT/TDB inside Skyfield); IST only at the UI edge | Prevents a whole class of bugs. IST has no DST, but other locations will. | Never |
| 005 | Postgres-backed job queue (`job` table, `FOR UPDATE SKIP LOCKED`) | TESS downloads and BLS searches take 5–120 s. Redis would be one more service for no gain. | More than \~10 jobs per second, or a need for scheduling or fan-out |
| 006 | Content-addressed file store: `data/blobs/<sha256[:2]>/<sha256>`; originals are immutable | Never overwrite originals. Free deduplication. Hashes feed provenance. | Moving to object storage (same layout works) |
| 007 | Every scientific value carries a `data_class` (`measured`, `catalogue`, `derived`, `simulated`) | Makes scientific integrity rules 1–2 enforceable rather than aspirational | Never |
| 008 | OpenAPI is the contract; TypeScript types are generated with `openapi-typescript` | Frontend and backend cannot drift silently | Never |
| 009 | Sky map on canvas with d3-geo (stereographic projection); Plotly only for charts | Plotly is not built for a pannable planisphere with about 9,000 stars plus lines | WebGL is needed (more than \~100k objects) |
| 010 | Single user, no auth, bound to 127.0.0.1 | Auth is cost with no benefit until someone else uses it | You expose it beyond your laptop |
| 011 | `uv` for Python, `pnpm` for frontend, Python 3.12 | Fast and locked. 3.12 is the safe floor for Lightkurve, Astropy and NumPy 2 together. | Lightkurve supports 3.13 cleanly |
| 012 | UT1 and polar motion from IERS `finals2000A.all` via `astropy-iers-data`; `meta.ut1_source` states the regime | Skyfield's built-in ΔT drifted 0.18 s (2.7″) from IERS | A runtime IERS refresh is needed |

## Repository layout

The original layout split code into horizontal layers (`api/`, `models/`, `services/`). Here, each feature module owns its router, service, schemas and models, and the science lives in its own package. Only create a folder when its milestone starts.

```
astra/
├── backend/
│   ├── pyproject.toml            # uv workspace; import-linter contracts
│   ├── src/
│   │   ├── astra_science/        # PURE: numpy, astropy, skyfield, lightkurve, photutils only
│   │   │   ├── timescales.py     # UTC/TT/TDB, twilight definitions
│   │   │   ├── ephemeris.py      # loads DE440s once; planet/Moon/Sun positions
│   │   │   ├── coordinates.py    # ICRS ↔ apparent ↔ alt/az, refraction, separation
│   │   │   ├── visibility.py     # rise/transit/set, altitude curves, dark windows
│   │   │   ├── events.py         # moon phases, oppositions, conjunctions, elongations
│   │   │   ├── targets.py        # tonight's-target scoring
│   │   │   ├── optics.py         # magnification, FOV, exit pupil, limiting mag
│   │   │   ├── timeseries/       # cleaning, Lomb–Scargle, BLS, folding
│   │   │   └── imaging/          # FITS io, background, detection, photometry
│   │   └── astra_api/
│   │       ├── main.py           # app factory, lifespan (loads ephemeris + catalogues)
│   │       ├── core/             # config, db session, logging, storage, provenance, errors
│   │       ├── modules/
│   │       │   ├── locations/    # router.py service.py schemas.py models.py
│   │       │   ├── sky/          # dashboard + explorer endpoints
│   │       │   ├── catalogue/    # local object catalogue + search
│   │       │   ├── journal/
│   │       │   ├── datasets/     # Research Data Hub
│   │       │   ├── stellar_lab/
│   │       │   └── imaging/
│   │       ├── integrations/     # simbad, mast, horizons, gaia, open_meteo — one adapter each
│   │       └── jobs/             # queue, worker entrypoint, handlers
│   ├── migrations/               # Alembic
│   ├── scripts/                  # fetch_ephemeris.py, build_catalogue.py, make_golden.py
│   └── tests/
│       ├── science/              # fast, offline, golden files in tests/science/golden/
│       ├── api/                  # TestClient + test Postgres
│       └── network/              # @pytest.mark.network, excluded by default
├── frontend/src/
│   ├── app/                      # router, layout, providers
│   ├── features/{dashboard,sky,journal,datasets,stellar-lab,imaging,settings}/
│   ├── components/               # shared UI
│   └── api/                      # generated schema.d.ts + typed client
├── notebooks/                    # learning spikes; import astra_science
├── data/                         # git-ignored: blobs/, ephemeris/, catalogue/, cache/
├── docs/{adr,science,api}/
├── CLAUDE.md
├── compose.yaml
└── Makefile                      # make dev | test | lint | types | golden
```

The import-linter rule: `astra_science` may not import `astra_api`, `sqlalchemy` or `fastapi`, and modules may not import each other's `models.py` (they go through services).

## Scientific engine

The engine is a set of plain functions that take explicit inputs (location, UTC instant, options) and return typed results with units and metadata. Nothing in it reads global state except the ephemeris, which is loaded once.

**Time**

- API input and output use ISO-8601 UTC (`2026-11-29T14:30:00Z`). The UI converts to the location's IANA zone (`Asia/Kolkata`).
- Skyfield's `Timescale` is built from the IERS `finals2000A.all` shipped in `astropy-iers-data` (UT1, leap seconds, polar motion), with no runtime download (ADR-012; Skyfield's built-in ΔT table was 0.18 s stale by late 2026). Astropy IERS auto-download is off in tests and on (cached) in dev.
- Twilight thresholds: civil −6°, nautical −12°, astronomical −18° solar altitude. “Dark window” = Sun below −18° and, optionally, Moon below the horizon.

**Ephemeris and coordinates**

- Load `de440s.bsp` (about 32 MB, valid 1849–2150) once in the app lifespan. `scripts/fetch_ephemeris.py` downloads it and checks a pinned SHA-256.
- Planets, Sun and Moon come from Skyfield `observer.at(t).observe(body).apparent()`. Stars and deep-sky objects are catalogue ICRS J2000 positions with proper motion applied (Hipparcos stars via `Star.from_dataframe`).
- Alt/az with standard refraction (10 °C, 1010 mbar) by default. Every response states the refraction model, so you can turn it off and see the difference.
- Every coordinate field names its frame and epoch: `ICRS/J2000` (astrometric), `apparent/of-date`, or `topocentric alt/az`.

**Visibility**

- Rise, transit and set come from Skyfield's `almanac.find_risings` / `find_settings` / `find_transits` (Skyfield ≥ 1.48). Horizon: −0.8333° for the Sun, Moon handled by Skyfield with parallax and semi-diameter, −0.5667° for point sources.
- `altitude_curve(target, location, night)` samples every 5 minutes from sunset to sunrise. Both the object detail chart and target scoring use it.
- Astronomical visibility (geometry) and observing conditions (clouds, Moon, light pollution) are separate fields in every response, as the original brief asks.

**Tonight's targets**

Each candidate gets a transparent score from 0 to 1. The UI shows the breakdown, so you can see why something is ranked high or low:

```latex
S = f_{alt}(h_{max}) \cdot f_{dark}(\Delta t_{>30^\circ}) \cdot f_{mag}(m, m_{lim}) \cdot f_{moon}(\theta, k) \cdot f_{cloud}(c)
```

- f\_alt: peak altitude during the dark window (0 below 20°, 1 at 60° or higher).
- f\_dark: minutes spent above 30° during darkness.
- f\_mag: margin between the object's magnitude (or surface brightness for extended objects) and the limiting magnitude for your equipment and Bortle class. A starting estimate is m\_lim ≈ NELM + 5 log10(D / 7 mm). Treat it as rough and tune it from your journal.
- f\_moon: Moon separation θ and illumination k (planets and doubles ignore the Moon; nebulae are hit hard).
- f\_cloud: Open-Meteo cloud cover for the window. Treated as 1 with a “no forecast” badge when offline.

Multiplying the terms means any single deal-breaker (below the horizon, too faint, clouded out) sends the score to near 0.

**Events (v0.1 subset)**: Moon phases, planetary oppositions, conjunctions closer than 2°, greatest elongations of Mercury and Venus (all via Skyfield searches), plus major meteor showers from a static IMO-sourced table. Eclipses come later.

## Catalogues and external sources

Static catalogues are built once into Postgres by `scripts/build_catalogue.py`. Remote archives sit behind one adapter each, with a response cache. Check each licence when you import it and record it in `docs/science/sources.md`.

| Source | Used for | Access | Milestone |
| --- | --- | --- | --- |
| JPL DE440s | Sun, Moon, planet positions | Skyfield, local `.bsp` | M1 |
| Hipparcos main catalogue | Stars for map and search (keep V ≤ 6.5, about 9k, for the map; all 118k for search) | `skyfield.data.hipparcos` | M3 |
| IAU star names (WGSN) | Proper names such as Sirius, Betelgeuse | Static CSV | M3 |
| d3-celestial data | Constellation lines, IAU boundaries, Milky Way outline (GeoJSON) | Static files | M3 |
| OpenNGC | Messier, NGC, IC objects with type, size, magnitude | Static CSV | M3 |
| Open-Meteo | Hourly cloud cover (low/mid/high), humidity, wind | REST, no key; cache 1 h | M3 |
| JPL Horizons | Golden test values; comets and asteroids later | `astroquery.jplhorizons` | M1 (tests) |
| SIMBAD | Name resolution, object type, cross-IDs | `astroquery.simbad`; cache 30 days | M5 |
| MAST (TESS) | Light curves (SPOC 2-min, QLP), target pixel files later | `lightkurve` | M5 |
| NASA Exoplanet Archive | Reference periods for validation | `astroquery.ipac.nexsci` | M6 |
| Gaia DR3 | Positions, parallax, proper motion, photometry of comparison stars | `astroquery.gaia` (ADQL) | M7 |
| SDSS | Imaging and spectra | `astroquery.sdss` | After v1.0 |

Offline rule: everything in v0.1 works with no network except the cloud forecast, which degrades to a “no forecast” badge.

## Data model

The schema has 17 tables, added milestone by milestone through Alembic. Conventions: UUID primary keys, every timestamp is `timestamptz` in UTC, angles are stored in degrees with a `_deg` suffix, lengths in `_mm`, and flexible scientific metadata goes in `jsonb`.

| Table | Key columns | Milestone |
| --- | --- | --- |
| `location` | name, lat\_deg, lon\_deg, elevation\_m, tz (IANA), bortle, nelm, is\_default | M1 |
| `app_setting` | key, value jsonb (units, refraction on/off, map magnitude limit) | M1 |
| `celestial_object` | primary\_name, object\_type, ra\_deg, dec\_deg, frame, epoch, pm\_ra\_mas\_yr, pm\_dec\_mas\_yr, vmag, size\_arcmin, constellation, source\_catalogue, data\_class='catalogue' | M3 |
| `object_alias` | object\_id, alias, alias\_norm (pg\_trgm index for fuzzy search) | M3 |
| `telescope` | name, type, aperture\_mm, focal\_length\_mm, mount | M4 |
| `eyepiece` / `camera` / `filter` | focal\_length\_mm, afov\_deg / pixel\_um, width\_px, height\_px / band | M4 |
| `observing_session` | location\_id, start\_utc, end\_utc, seeing (Antoniadi I–V), transparency 1–5, nelm, sqm, weather jsonb, moon\_illum\_snapshot | M4 |
| `observation` | session\_id, object\_id, observed\_at\_utc, kind (visual / imaging), telescope\_id, eyepiece\_id, magnification (computed), description, conclusions | M4 |
| `blob` | sha256 (PK), size\_bytes, mime, original\_filename, storage\_path, created\_at | M4 |
| `observation_media` | observation\_id, blob\_sha256, role (raw / display), caption | M4 |
| `external_cache` | key\_hash, source, request jsonb, response blob or jsonb, retrieved\_at, expires\_at | M5 |
| `dataset` | source, source\_identifier (e.g. TIC 261136679, sector 1), retrieved\_at, query jsonb, blob\_sha256, units jsonb, data\_class, metadata jsonb, licence | M5 |
| `processing_run` | kind, algorithm, algorithm\_version, parameters jsonb, input\_ids uuid\[\], software jsonb, git\_sha, status, started\_at, finished\_at, log | M5 |
| `analysis_result` | run\_id, summary jsonb, output\_blob\_sha256, data\_class='derived', user\_notes, linked\_observation\_id | M6 |
| `job` | type, payload jsonb, status, attempts, run\_after, locked\_at, locked\_by, error, result jsonb | M5 |

Personal visual notes (`observation.description`), instrument measurements (`dataset` with `measured`) and conclusions (`analysis_result`) live in separate tables, which is how the brief's “keep them separate” rule is enforced structurally.

## Provenance and data classes

Every result in ASTRA can be traced back to its raw inputs and re-run from a stored recipe. This is the main thing that separates ASTRA from a hobby dashboard.

**Data classes** (a Postgres enum shared by `celestial_object`, `dataset` and `analysis_result`, and shown as a badge on every UI value):

- `measured`: observed: by an instrument or by the observer (your FITS frame, a TESS light curve,
  your seeing estimate), with its `method` (ADR-007 amendment, 2026-12-13).
- `catalogue`: published reference values (Hipparcos magnitude, SIMBAD type).
- `derived`: computed by ASTRA from other data (a BLS period, a photometric magnitude, a planet's alt/az).
- `simulated`: synthetic data for tests or demos. It can never be attached to an observation, and the API refuses to mix it into a `derived` result alongside real inputs.

**The `run_analysis` wrapper** in `core/provenance.py` is the only way to create an `analysis_result`:

1. Hash the inputs (blob SHA-256s and dataset IDs).
2. Write a `processing_run` with algorithm name and version, full parameters (defaults included), and versions of numpy, astropy, skyfield, lightkurve and photutils plus the git SHA.
3. Call the pure `astra_science` function.
4. Store outputs as new blobs (never overwriting inputs) and link them to the run.
5. Mark the run `succeeded` or `failed` with its log.

**Reproduce button**: any result can be re-run from its `processing_run`. A test checks that re-running gives identical numbers on the same software versions.

## API contracts

The API is REST under `/api/v1`, with schemas defined in Pydantic and the frontend client generated from `/openapi.json`. Calculation endpoints are plain `def` (FastAPI runs them in a threadpool) so CPU-bound astronomy never blocks the event loop.

**Conventions**

- Units live in field names: `alt_deg`, `ra_deg`, `distance_au`, `aperture_mm`, `period_d`. No bare `ra`.
- Times are ISO-8601 UTC with `Z`. A query `at=` defaults to now.
- Every scientific response has a `meta` block:

```json
{
  "data": { "...": "..." },
  "meta": {
    "data_class": "derived",
    "computed_at": "2026-11-29T14:30:00Z",
    "location": { "lat_deg": 13.0827, "lon_deg": 80.2707, "elevation_m": 6 },
    "ephemeris": "DE440s",
    "frame": "topocentric alt/az, apparent, refraction=standard(10C,1010mbar)",
    "software": { "astra": "0.1.0", "skyfield": "1.49", "astropy": "7.x" }
  }
}
```

- Errors use RFC 9457 problem JSON (`type`, `title`, `detail`). Long work returns `202` with `{ "job_id": "..." }`.

**Endpoints by milestone**

| Method + path | Returns | Milestone |
| --- | --- | --- |
| `GET/POST/PATCH/DELETE /locations` | Saved observing locations | M1 |
| `GET /health` | DB status, ephemeris loaded, catalogue counts | M1 |
| `GET /sky/summary?location_id&date` | Sun and Moon rise/set, twilight times, Moon phase and illumination, dark window | M2 |
| `GET /sky/planets?location_id&at` | RA/Dec, alt/az, magnitude, elongation, constellation, rise/transit/set per planet | M2 |
| `GET /sky/events?location_id&from&to` | Phases, oppositions, conjunctions, elongations, meteor showers | M2 |
| `GET /sky/targets/tonight?location_id&date&telescope_id` | Ranked targets with score breakdown | M3 |
| `GET /sky/map?location_id&at&mag_limit` | Stars, planets, DSOs projected to alt/az, plus constellation line IDs | M3 |
| `GET /objects/search?q&limit` | Fuzzy local matches, then SIMBAD fallback (from M5) | M3 |
| `GET /objects/{id}` / `GET /objects/{id}/visibility?location_id&date` | Properties table and altitude curve | M3 |
| `CRUD /equipment/*`, `/sessions`, `/observations`, `POST /observations/{id}/media` | Journal | M4 |
| `GET /observations/export?format=csv\|pdf` | Export | M4 |
| `GET /jobs/{id}` | Status, progress, result link | M5 |
| `POST /datasets/tess/search`, `POST /datasets/tess/download` | Available sectors; download job | M5 |
| `GET /datasets/{id}`, `GET /datasets/{id}/provenance` | Metadata and lineage graph | M5 |
| `POST /analyses` `{kind: "lomb_scargle"\|"bls"\|"photometry", inputs, params}` | Analysis job | M6, M7 |
| `GET /analyses/{id}`, `GET /analyses/{id}/report.pdf` | Result and report | M6 |
| `POST /images` / `GET /images/{sha}/render?stretch&zscale` | Upload FITS; render a display PNG | M7 |

## Jobs, caching and storage

**Job queue (from M5).** The API inserts a `job` row and returns `202`. The `worker` container runs the same image with `python -m astra_api.jobs.worker` and loops:

```sql
UPDATE job SET status='running', locked_at=now(), locked_by=:worker, attempts=attempts+1
WHERE id = (
  SELECT id FROM job
  WHERE status='queued' AND run_after <= now()
  ORDER BY created_at
  FOR UPDATE SKIP LOCKED LIMIT 1)
RETURNING *;
```

Handlers are idempotent. Failures retry with backoff up to 3 times. A job locked for more than 15 minutes is requeued. The frontend polls `GET /jobs/{id}` every 2 s through TanStack Query (switch to SSE only if polling becomes annoying).

**Caching, three layers:**

1. In-process: the ephemeris, catalogue DataFrames and the constellation GeoJSON are loaded once at startup (about 60 MB of RAM).
2. Computed: `sky/summary` and `targets/tonight` are memoised with `functools.lru_cache` keyed on (location, date, settings hash). They are cheap to recompute, so nothing is persisted.
3. External: `external_cache` rows keyed by a hash of (source, normalised request). TTLs: SIMBAD 30 days, Open-Meteo 1 h, MAST search 1 day. Downloaded MAST files are permanent blobs, because a raw dataset is never re-fetched silently.

**File storage.** `data/` is a bind-mounted volume, outside git.

- `data/blobs/ab/abcdef…`: immutable content-addressed originals and outputs, written once with `0444` permissions.
- `data/ephemeris/`, `data/catalogue/`: reproducible downloads, fetched by scripts with pinned checksums.
- `data/cache/lightkurve/`: Lightkurve's own download cache, pointed here through its config.
- `data/exports/`: user exports, safe to delete.

Backup is `pg_dump` plus `rsync data/blobs`. Add a `make backup` target in M4, once the journal holds real data.

## Frontend

The stack is React + TypeScript + Vite + Tailwind, as in the brief, plus four additions: TanStack Query (server state and job polling), React Router, d3-geo (sky map) and a generated OpenAPI client (`openapi-fetch`).

**Global state is small:** active location, simulated time (`now` or a pinned instant), and display settings. These live in the URL (`?loc=chennai&at=2026-11-29T15:00Z`) so every view can be bookmarked and shared, and the back button works.

**Sky map (`features/sky/SkyMap`)**

- Canvas 2D with a d3-geo `geoStereographic` projection centred on the zenith (a planisphere view), plus an optional `geoEquirectangular` alt/az strip.
- The server returns positions; the client only projects and draws. Layers: horizon and cardinal points, alt/az grid, constellation lines and boundaries, stars sized by magnitude, planets, Moon with its phase, DSO symbols, and a selection ring.
- Drag to pan, wheel to zoom, click to hit-test (a quadtree over projected points). A time slider steps ±12 h in 10-minute increments with debounced refetch.
- Budget: 60 fps at about 9k stars on your laptop. Profile before optimising.

**Charts (Plotly.js)**: altitude-vs-time per object (with twilight shading), light curves (`scattergl` for TESS's roughly 20k points per sector), periodograms and phase-folded curves.

**FITS viewer (M7)**: the server renders a stretched PNG (asinh or ZScale) and the client shows it on canvas with pan and zoom, overlaying detected sources from JSON. No FITS parsing in the browser.

**Visual system**: dark theme (navy `#0b1220`, charcoal panels), one accent colour, tabular numerals for coordinates, and an optional red-light “night mode” that keeps your eyes dark-adapted at the eyepiece. Every value with a `data_class` gets a small badge (M, C, D, S) with a tooltip. Values are formatted in sexagesimal (`05h 55m 10s`, `+07° 24′`) or decimal, as you choose.

## Module designs

### Observation Journal (M4)

- **Equipment profiles** drive computed optics, so you never type magnification by hand: magnification = F\_telescope / F\_eyepiece, true FOV = AFOV / magnification, exit pupil = D / magnification, and a warning above about 2×D(mm) maximum useful magnification. These live in `astra_science/optics.py` and are unit-tested.
- **Starting a session** snapshots the Moon's illumination and altitude, the Sun's altitude and the cloud forecast, so you can later ask “why did M42 look poor that night?”
- **Structured seeing and transparency** (Antoniadi I–V, 1–5 transparency, optional NELM or SQM reading) make sessions comparable. Free text stays free text.
- **Plan to log**: “Add to tonight's plan” on any target creates draft observations. At the eyepiece you only fill in what you saw.
- **Photos** are stored as immutable blobs. Phone JPEG/HEIC images are tagged `display-only` (non-linear, compressed) and are never offered to photometry. Exports: CSV via pandas, PDF via WeasyPrint from an HTML template.

### Research Data Hub (M5)

- Each integration implements one small `Protocol`: `search(query) -> list[Candidate]` and `fetch(candidate) -> DatasetDraft`. A `DatasetDraft` already carries source, identifier, units, licence and raw-file bytes. The hub stores the blob, writes the `dataset` row and records the fetch as a `processing_run` of kind `retrieval`.
- Object resolution: local catalogue first (trigram match), then SIMBAD. SIMBAD hits are written back as aliases so the next search is local.
- A provenance view shows each dataset's lineage as a small graph (dataset → runs → results), with a “copy citation” button that gives the archive's requested acknowledgement text.

### Stellar Lab (M6)

The pipeline runs as a job and is fully parameterised. Each numbered step is a pure function with its parameters stored in the run.

1. Fetch: `lightkurve.search_lightcurve(target, mission="TESS", author="SPOC", exptime=120)`, falling back to QLP. The user picks sectors.
2. Select flux: `pdcsap_flux` by default (systematics-corrected), `sap_flux` as an option. Apply `quality_bitmask="default"`.
3. Clean: remove NaNs; clip outliers with `sigma_upper=4` and a lenient lower bound, so real transit dips survive. Normalise per sector, then stitch.
4. Detrend (transit searches only): `flatten(window_length≈1 d in cadences)`. On the second pass, mask the candidate transits and re-flatten so the detrending does not eat the signal.
5. Periodicity: Astropy `LombScargle` for variable stars, giving period, power and false-alarm probability. Astropy `BoxLeastSquares` for dips, with a duration grid of 0.03–0.3 d, giving period, t0, depth, duration and SNR.
6. Fold and check: phase-fold at the best period; compare odd vs even transit depths and look for a secondary eclipse at phase 0.5. Both are classic eclipsing-binary giveaways.
7. Report: plots plus a table, worded as “transit-like candidate signal, P = … ± …, not validated”. The words “planet” and “discovery” are blocked in generated text.

### Image Observatory (M7)

1. Ingest a FITS file (`astropy.io.fits`): parse DATE-OBS, EXPTIME, GAIN, FILTER, and the WCS if present. DSLR RAW files go through `rawpy` to linear data; JPEGs are rejected for measurement.
2. Calibrate (optional): bias, dark and flat frames with `ccdproc`. Store master frames as blobs.
3. Estimate the background: `photutils.background.Background2D` with sigma-clipped median, giving a background map and RMS.
4. Detect stars: `DAOStarFinder(fwhm, threshold = k · rms)`, with the FWHM estimated from the image.
5. Photometry: `CircularAperture` plus a `CircularAnnulus` for local sky; errors from `calc_total_error` using gain. Do differential photometry against comparison stars you pick; Gaia DR3 auto-selection needs a WCS, so plate solving comes after v1.0.
6. Align and stack (stretch goal): `astroalign` plus sigma-clipped mean. Stacked outputs are `derived` blobs that link to every input frame.

## Testing and scientific validation

Science code is held to numeric tolerances checked against an independent authority. Golden values are generated once by a script, committed, and reviewed by you. Tests never touch the network unless marked.

| Check | Reference | Tolerance | Test type |
| --- | --- | --- | --- |
| Planet RA/Dec (astrometric, geocentric) | JPL Horizons, 8 planets × 6 dates | ≤ 1″ | Golden |
| Planet alt/az for Chennai, no refraction | Horizons with observer at 80.2707°E, 13.0827°N | ≤ 5″ | Golden |
| Sun and Moon rise/set, twilight | Horizons rise/set or USNO-style tables | ≤ 60 s | Golden |
| Moon illumination fraction | Horizons `illumination` | ≤ 0.5 percentage points | Golden |
| Star alt/az (Sirius, Polaris, Canopus) | Astropy `AltAz` transform (independent engine) | ≤ 2″ | Cross-engine |
| Optics formulas | Hand-calculated cases | Exact | Unit |
| Coordinate round-trips, alt in \[−90, 90\], az in \[0, 360) | Invariants | Exact or 1e-9 | Property (Hypothesis) |
| Lomb–Scargle / BLS | Injected sinusoid and box signal in noise (`simulated`) | Period within 0.1% | Synthetic |
| Real TESS periods | Published values for 3 targets: e.g. Pi Mensae c (about 6.27 d), WASP-18 b (about 0.94 d), one RR Lyrae or δ Scuti star from VSX | Within 0.1% | Network, nightly |
| Aperture photometry | Synthetic Gaussian stars of known flux plus noise | Flux within 1%, error bars cover truth about 68% of the time | Synthetic |

Check the exact reference values in the NASA Exoplanet Archive and VSX when writing those tests, and store the citation next to the golden file.

**Other layers:**

- API tests: FastAPI `TestClient` against a throwaway Postgres (testcontainers or a compose `db-test` service), with Alembic migrations applied.
- Integration adapters: recorded HTTP responses (`pytest-recording` / VCR) so tests run offline; live checks live in `tests/network`.
- Frontend: Vitest for formatting and projection helpers; one Playwright smoke test per page from M3 onward.
- Target coverage: 90%+ on `astra_science`, and “the things that would hurt” elsewhere. Don't chase a number on routers.

## Dev environment, tooling and CI

Day to day, run only Postgres in Docker and the backend and frontend natively on Ubuntu. Hot reload is faster and debugging is simpler. The full compose stack is for checking that the whole system runs together, and for CI.

- **`compose.yaml` services:** `db` (postgres:17 with the `pg_trgm` extension), `api` (uvicorn, port 8000), `worker` (same image, from M5), `web` (Vite dev server, or nginx serving the build). Named volume for Postgres; bind mount for `./data`.
- **Python:** `uv` with a lockfile; `ruff` (lint and format); `mypy --strict` on `astra_science`, standard strictness elsewhere; `import-linter` contracts; `pytest -m "not network"` by default.
- **Frontend:** `pnpm`, ESLint, Prettier, `tsc --noEmit`, Vitest. `make types` regenerates `src/api/schema.d.ts` from the running API's OpenAPI spec. CI fails if the generated file differs from the committed one.
- **pre-commit:** ruff, prettier, end-of-file fixer, and a check that blocks files over 5 MB (FITS and `.bsp` files must never be committed).
- **GitHub Actions:**
  - `ci.yml` on every push: lint, type-check, science tests, API tests against a Postgres service container, frontend build and tests. Caches `uv`, `pnpm` and `data/ephemeris`.
  - `nightly.yml` (cron plus manual): `pytest -m network`, covering live Horizons, SIMBAD and MAST and the real TESS periods. It alerts you when an archive changes its API.
- **Config:** `pydantic-settings` reading `.env`: `ASTRA_DATABASE_URL`, `ASTRA_DATA_DIR`, `ASTRA_DEFAULT_LOCATION`, `ASTRA_OFFLINE=1`. `.env.example` is committed; `.env` is not.
- **Logging:** structured JSON (`structlog`) with a request ID; job logs are also written to `processing_run.log`.

## Roadmap

| Milestone | Weeks | Release |
| --- | --- | --- |
| M0 Notebook spike | 1 | |
| M1 Foundation | 1–2 | |
| M2 Sky engine + Dashboard | 3–4 | |
| M3 Sky Explorer | 5–7 | **v0.1** |
| M4 Observation Journal | 8–9 | v0.2 |
| M5 Research Data Hub | 10–11 | v0.3 |
| M6 Stellar Lab | 12–14 | v0.4 |
| M7 Image Observatory | 15–19 | v1.0 |

v0.1 is the gate that matters: use it on 5 real evenings before starting M4. Everything after that is built on habits and data you already have.

## Milestones in detail

Week ranges assume about 10 hours a week. A milestone is done when its exit criteria pass, not when its weeks run out. Each one has a learning goal. Read up before asking Claude Code to build it, so you can review its output critically.

| # | Weeks | Deliverables | Exit criteria | Learn first |
| --- | --- | --- | --- | --- |
| M0 Spike | 1 | Two notebooks: Jupiter alt/az tonight from Chennai with Skyfield; the same with Astropy; both compared with Horizons and Stellarium | You can explain every difference you see (refraction, light-time, frame) | Celestial sphere, RA/Dec, alt/az, sidereal time |
| M1 Foundation | 1–2 | Repo skeleton, compose, CI, Alembic, `location` CRUD, `/health`, app shell with navigation and settings, ephemeris fetch script, generated TS client | `make dev` brings everything up; CI is green; golden-file harness runs one planet test | UTC, TT, TDB and ΔT; why ephemerides exist |
| M2 Sky engine + Dashboard | 3–4 | `timescales`, `ephemeris`, `coordinates`, `visibility`, `events`; `/sky/summary`, `/sky/planets`, `/sky/events`; dashboard cards | All M2 golden tests pass; dashboard matches Stellarium for tonight | Rise/set geometry, twilight, Moon phases, elongation, opposition |
| M3 Sky Explorer (v0.1) | 5–7 | Catalogue build (Hipparcos, OpenNGC, names, constellations), fuzzy search, object page with altitude chart, canvas sky map, time slider, Open-Meteo, tonight's targets | Map at 60 fps; search finds “betelgeuse”, “M42” and “NGC 1976” as the same family; 5 real evenings used; **5-evening gate waived on 2026-12-13: field testing runs alongside M4, scoring review after the first 5 logged sessions** | Magnitudes, proper motion, deep-sky object types, light pollution |
| M4 Journal (v0.2) | 8–9 | Equipment, sessions, observations, media blobs, plan-to-log, CSV/PDF export, `make backup` | 10 real observations logged; export opens cleanly | Telescope optics, seeing vs transparency |
| M5 Data Hub (v0.3) | 10–11 | Provenance core, job queue and worker, external cache, SIMBAD and MAST adapters, dataset pages | One TESS light curve downloaded, deduplicated on re-download, lineage visible | FITS structure, TESS mission design, SPOC vs QLP |
| M6 Stellar Lab (v0.4) | 12–14 | Full pipeline, LS and BLS, folding, odd/even and secondary checks, PDF report, reproduce button | 3 reference periods recovered within 0.1%; a re-run gives identical output | Photometry basics, periodograms, transit geometry, false positives |
| M7 Image Observatory (v1.0) | 15–19 | FITS ingest, render, calibration, background, detection, aperture and differential photometry | Synthetic-star photometry within 1%; one real frame of your own measured | CCD noise, signal-to-noise, aperture photometry |

**M1 task checklist (the first Claude Code session)**

- [ ] `git init`; add `CLAUDE.md`, this plan as `docs/PLAN.md`, and ADRs 001–011
- [ ] Backend: `uv init`, `src/astra_science` and `src/astra_api` packages, app factory with lifespan, `pydantic-settings`
- [ ] Postgres in compose; SQLAlchemy 2.0 with Alembic; first migration (`location`, `app_setting`); seed Chennai (13.0827°N, 80.2707°E, \~6 m, `Asia/Kolkata`)
- [ ] `locations` module: router, service, schemas, tests
- [ ] `scripts/fetch_ephemeris.py` with checksum; `/health` reports the ephemeris as loaded
- [ ] `scripts/make_golden.py` (calls Horizons, writes JSON) and one passing Jupiter RA/Dec test
- [ ] Frontend: Vite + React + TS + Tailwind + Router + TanStack Query; seven nav routes as empty pages; Settings page edits locations
- [ ] `make types` OpenAPI codegen; ruff, mypy, eslint, pre-commit; `ci.yml` green
- [ ] README: setup in at most 5 commands

## Working with Claude Code

Use one session per milestone. Start each in plan mode, review the plan against this doc, then let it build in small commits. Commit `CLAUDE.md` at the repo root. It is short on purpose: the detail lives in `docs/`.

```markdown
# ASTRA — rules for Claude Code

Read first: docs/PLAN.md (architecture, milestones), docs/adr/*.md (decisions; do not contradict without proposing a new ADR).

## Architecture
- astra_science is pure: no fastapi, sqlalchemy, or astra_api imports. All astronomy lives there.
- Feature modules in astra_api/modules/<name>/{router,service,schemas,models}.py. Routers stay thin.
- Skyfield+DE440s for Solar System; Astropy for time/units/frames/FITS/timeseries. Do not add Astroplan.
- UTC everywhere internally; field names carry units (alt_deg, period_d).

## Scientific integrity (non-negotiable)
- Never fabricate measurements. Synthetic data must be data_class='simulated'.
- Never overwrite blobs. Every analysis goes through core.provenance.run_analysis.
- New astronomy functions need a golden or cross-engine test with a stated tolerance and a docstring citing the method.
- Report transit signals as candidates, never planets.

## Workflow
- Only work on the current milestone (see docs/PLAN.md). Ask before adding dependencies or services.
- Before coding: plan, list files to touch, list tests to add.
- Done = make lint types test passes, docs updated, short summary of what to verify by hand.
- Tests must not hit the network unless marked @pytest.mark.network.
```

**First prompt (M0 + M1):**

> Read `docs/PLAN.md` and the ADRs. We are on Milestone 1 only. First produce a plan: the files you will create, the commands to run, the first Alembic migration, and the tests. Wait for my approval. Then implement it in commits of at most about 300 lines each, keeping `make lint types test` green after each commit. Seed Chennai as the default location. Finish with the README quick-start and a list of things I should verify by hand.

**Habits that keep the plan honest:**

- Write the M0 notebooks yourself, without Claude. They are how you learn what to check.
- For each science function Claude writes, ask it to explain the method, then confirm one number yourself in Stellarium or Horizons.
- When Claude proposes something outside the milestone, put it in `docs/ideas.md` instead of building it.

## Risks and mitigations

The biggest risk is scope, not technology. Most other risks are mitigated by the offline-first design and golden tests.

| Risk | Effect | Mitigation |
| --- | --- | --- |
| Scope creep (six modules, many cool ideas) | Many half-built features, nothing used | Strict milestone gating in `CLAUDE.md`; `docs/ideas.md` parking lot; v0.1 must be used on 5 real evenings before M4 starts |
| Plausible-looking but wrong astronomy from generated code | Silent errors in the core value | Golden and cross-engine tests with tolerances; you verify one number per function by hand |
| Lightkurve or Astropy and NumPy version conflicts | Broken installs | Python 3.12, `uv.lock`, Dependabot weekly with CI as the gate |
| MAST, SIMBAD or Horizons outages and API changes | Data Hub fails | Adapters plus cache plus VCR tests; nightly network suite catches changes early |
| Astropy IERS or Skyfield downloads at runtime | Flaky tests, hangs offline | Pinned data files fetched by script; auto-download off in tests |
| Large files leaking into git | Bloated repo | `data/` git-ignored; pre-commit size guard |
| Sky map performance | Janky UI | Canvas, magnitude cut at 6.5, quadtree hit-testing; profile before WebGL |
| Monsoon and light pollution in Chennai | Few real observations to log | Target scoring favours Moon, planets and doubles; Stellar Lab and the Data Hub work on archive data on cloudy nights |
| Losing journal data | Personal records gone | `make backup` from M4; blobs are immutable and easy to rsync |
| Over-engineering (Kafka, Kubernetes, microservices) | Time spent on infrastructure, not science | ADR required for any new service; revisit triggers listed in the ADR table |
