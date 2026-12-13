# Ideas parking lot — out-of-milestone ideas go here, not into code.

- **Containerised `api` and `web` services in compose.yaml** (PLAN.md lists them; M1 runs only `db`
  in Docker by decision). Needs a backend Dockerfile and a web Dockerfile/nginx; useful for a
  full-stack smoke test in CI.
- **TypeScript 7** (native compiler): blocked until typescript-eslint (`<6.1`) and
  openapi-typescript (`^5`) support it — TS 7.0 ships no JS compiler API. Pinned to 5.9 for now.
- **httpx2 for TestClient**: Starlette now warns that `httpx` with `starlette.testclient` is
  deprecated. Switch when it stops being a warning.
- **Dependabot (weekly)**: PLAN.md's mitigation for numpy/astropy/lightkurve drift; add with CI as the gate.
- **Meteor showers in /sky/events** (PLAN.md lists a static IMO-sourced table for v0.1 events;
  not in the M2 prompt). Needs the IMO calendar's licence checked and a source row in
  docs/science/sources.md.
- **Mars magnitude beyond alpha 50 deg** (M&H 2018 Eq. 7) is implemented but only reachable from
  non-geocentric vantage points; untested against Horizons.
- **`observation_measurement` table** (M5): per-observation numeric measurements (quantity, value,
  unit, method, `data_class='measured'`), e.g. a variable-star estimate at the eyepiece. Deferred
  from M4 (decided 2026-12-13): M4 keeps personal notes and conclusions as separate fields on
  `observation` and session measurements (seeing, transparency, NELM, SQM) as columns. Revisit
  together with M5's `dataset`.
- **Snapshot for past sessions**: a session starts (and snapshots) only on its own night. For
  a night logged afterwards, the Sun/Moon/twilight part could be computed for a chosen time,
  but the forecast as it stood cannot be recovered. It would need to be labelled clearly as
  computed later. Parked from M4b.
- **"Measured" badge wording for observer estimates**: ADR-007 says measured = "produced by an
  instrument". M4 marks seeing, transparency, NELM and SQM as measured (as approved), with the
  eye as the instrument for the first three. Consider rewording the tooltip, or an ADR note,
  if that reads ambiguously.
