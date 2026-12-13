# ADR-007: Every scientific value carries a `data_class`

**Status:** Accepted

## Context
The scientific-integrity rules (never fabricate measurements; synthetic data is always
labelled) must be enforceable, not aspirational.

## Decision
A Postgres enum `data_class` with four values, shared by `celestial_object`, `dataset`
and `analysis_result`, and shown as a badge (M, C, D, S) on every UI value:
- `measured`: observed: by an instrument or by the observer (your FITS frame, a TESS light
  curve, an SQM reading, your seeing estimate). Each measured value records its `method`.
- `catalogue`: published reference values (Hipparcos magnitude, SIMBAD type).
- `derived`: computed by ASTRA from other data (BLS period, photometric magnitude, alt/az).
- `simulated`: synthetic data for tests or demos. It can never be attached to an
  observation, and the API refuses to mix it into a `derived` result with real inputs.

API responses state the `data_class` in their `meta` block.

## Consequences
- Provenance of every number is visible to the user.
- Every table holding scientific values needs the column.

## Amendment (2026-12-13)
The original wording was "produced by an instrument". The journal (M4) records the observer's
own seeing, transparency and NELM estimates, and these are observations, not catalogue or
derived values. The definition now covers observations by an instrument or by the observer.
Each measured value states its `method` (`visual_estimate`, `sqm_meter`, `instrument`), and the
UI shows the method next to the badge. The four classes themselves are unchanged.

## Revisit when
Never.
