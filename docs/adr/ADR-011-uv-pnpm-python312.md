# ADR-011: `uv` for Python, `pnpm` for the frontend, Python 3.12

**Status:** Accepted

## Context
The scientific stack (Lightkurve, Astropy, NumPy 2) has tight version interactions, and
installs must be fast and reproducible.

## Decision
- Python 3.12, managed with `uv` and a committed lockfile (`uv.lock`).
- Frontend managed with `pnpm` and its lockfile.
- 3.12 is the safe floor for Lightkurve, Astropy and NumPy 2 together.

## Consequences
- Fast, locked installs on dev machines and CI.
- Dependency upgrades are gated by CI (Dependabot weekly).

## Revisit when
Lightkurve supports Python 3.13 cleanly.
