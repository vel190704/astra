# ASTRA — rules for Claude Code

ASTRA is a personal astronomical research platform (observing planner, sky explorer,
observation journal, TESS light-curve lab, FITS photometry). Single user, local-first.
Default observing location: Chennai (13.0827°N, 80.2707°E, ~6 m, Asia/Kolkata).

Read first: `docs/PLAN.md` (architecture, schema, API, milestones) and `docs/adr/*.md`
(decisions). Do not contradict an ADR; if you think one is wrong, propose a new ADR and stop.

## Current milestone
M2 — Sky engine + Dashboard  <!-- update this line when a milestone's exit criteria pass -->

## Architecture
- `backend/src/astra_science` is PURE: no fastapi, sqlalchemy, pydantic-settings or astra_api imports. All astronomy lives there.
- Feature modules live in `backend/src/astra_api/modules/<name>/{router,service,schemas,models}.py`. Routers stay thin; no science in routers.
- Skyfield + DE440s for Sun/Moon/planets/rise-set/events. Astropy for time, units, frames, FITS, timeseries. Do NOT add Astroplan.
- UTC internally (`timestamptz`); convert to the location's IANA zone only in the UI.
- Field names carry units: `alt_deg`, `ra_deg`, `aperture_mm`, `period_d`. Every coordinate states frame and epoch.
- Calculation endpoints are sync `def` (threadpool). Ephemeris and catalogues load once in the app lifespan.
- Postgres job table for long work (from M5). No Redis, Celery, Kafka or new services without an ADR.

## Scientific integrity (non-negotiable)
- Never fabricate measurements. Synthetic data must be `data_class='simulated'`.
- Never overwrite stored files (blobs are content-addressed and immutable).
- Every analysis goes through `core.provenance.run_analysis` (from M5).
- Every new astronomy function needs a golden-file or cross-engine test with a stated tolerance, and a docstring naming the method and reference.
- Report transit-like dips as candidate signals, never as planets or discoveries.
- If you are unsure of an astronomical fact or constant, say so and point to where to verify it; do not guess.

## Workflow
- Work ONLY on the current milestone. Park other ideas in `docs/ideas.md`.
- Before coding: give a plan (files, migrations, endpoints, tests) and wait for approval.
- Small commits (~300 lines max), each leaving `make lint types test` green.
- Ask before adding a dependency, a service, or a new top-level folder.
- Tests never hit the network unless marked `@pytest.mark.network`.
- Never kill or restart processes you did not start. If a port is busy, use another port (8001/5174).
- Never commit `data/`, `.env`, `.bsp`, FITS or files over 5 MB.
- End each task with: what changed, how to run it, and what I should verify by hand.

## Commands
- `make dev` — Postgres in Docker, API + web natively with reload
- `make test` — offline tests; `make test-network` — live archive tests
- `make lint`, `make types` (mypy + tsc + OpenAPI codegen check)
- `make golden` — regenerate golden files from JPL Horizons (review the diff!)

## Environment
Ubuntu, VS Code, Docker, Python 3.12 via uv, Node LTS via pnpm.
