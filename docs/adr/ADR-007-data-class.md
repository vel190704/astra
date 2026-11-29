# ADR-007: Every scientific value carries a `data_class`

**Status:** Accepted

## Context
The scientific-integrity rules (never fabricate measurements; synthetic data is always
labelled) must be enforceable, not aspirational.

## Decision
A Postgres enum `data_class` with four values, shared by `celestial_object`, `dataset`
and `analysis_result`, and shown as a badge (M, C, D, S) on every UI value:
- `measured`: produced by an instrument (your FITS frame, a TESS light curve).
- `catalogue`: published reference values (Hipparcos magnitude, SIMBAD type).
- `derived`: computed by ASTRA from other data (BLS period, photometric magnitude, alt/az).
- `simulated`: synthetic data for tests or demos. It can never be attached to an
  observation, and the API refuses to mix it into a `derived` result with real inputs.

API responses state the `data_class` in their `meta` block.

## Consequences
- Provenance of every number is visible to the user.
- Every table holding scientific values needs the column.

## Revisit when
Never.
