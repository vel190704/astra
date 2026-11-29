# ADR-001: Modular monolith — one FastAPI app plus one worker process

**Status:** Accepted

## Context
ASTRA is built and run by one developer on one laptop. It has several feature areas
(sky, catalogue, journal, datasets, stellar lab, imaging) that should stay separable
without paying the cost of distributed services.

## Decision
One FastAPI application and one worker process, built from the same codebase and run as
two processes from one Docker image. They communicate through the Postgres `job` table,
not directly. Each feature module owns its `router.py`, `service.py`, `schemas.py` and
`models.py` under `astra_api/modules/<name>/`. Module boundaries are enforced by an
import linter, not by network calls: modules may not import each other's `models.py`
and go through services instead.

## Consequences
- One deploy, one image, one set of dependencies.
- Boundaries depend on import-linter contracts being kept in CI.
- New services (Redis, Celery, Kafka, …) require a new ADR.

## Revisit when
A module needs to scale on its own.
