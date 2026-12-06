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
- **Dates on cross-midnight times**: the planets table shows rise/transit/set as clock times only;
  a set before rise (e.g. Mercury: set 16:44, rise 05:18 next morning) can read oddly. Add a
  "+1d" marker or a date tooltip.
- **Mars magnitude beyond alpha 50 deg** (M&H 2018 Eq. 7) is implemented but only reachable from
  non-geocentric vantage points; untested against Horizons.
