# ADR-002: Pure `astra_science` package

**Status:** Accepted

## Context
The astronomy is the core value of ASTRA and must be correct, testable and reusable from
the API, the worker, tests and Jupyter notebooks alike.

## Decision
All astronomy lives in `backend/src/astra_science`, a library with no web or database
imports. It may use numpy, astropy, skyfield, lightkurve and photutils only. The API
depends on it, never the other way round. `astra_science` gets plain inputs (arrays,
location, UTC instant, options) and returns plain typed results; nothing in it reads
global state except the ephemeris, which is loaded once.

An import-linter contract forbids `astra_science` from importing `astra_api`,
`fastapi` or `sqlalchemy`.

## Consequences
- Science is testable without HTTP or a database.
- Notebooks import the same code the app runs.
- Storage and network access happen only in `astra_api` (API and worker).

## Revisit when
Never.
