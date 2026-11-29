# Ideas parking lot — out-of-milestone ideas go here, not into code.

- **Containerised `api` and `web` services in compose.yaml** (PLAN.md lists them; M1 runs only `db`
  in Docker by decision). Needs a backend Dockerfile and a web Dockerfile/nginx; useful for a
  full-stack smoke test in CI.
- **TypeScript 7** (native compiler): blocked until typescript-eslint (`<6.1`) and
  openapi-typescript (`^5`) support it — TS 7.0 ships no JS compiler API. Pinned to 5.9 for now.
- **httpx2 for TestClient**: Starlette now warns that `httpx` with `starlette.testclient` is
  deprecated. Switch when it stops being a warning.
- **Dependabot (weekly)**: PLAN.md's mitigation for numpy/astropy/lightkurve drift; add with CI as the gate.
- **Tighter golden tolerance**: Skyfield vs Horizons agree to ~1 µas for Jupiter, but a TT/UTC
  mix-up only moves Jupiter 0.25–0.63″ — inside the 1″ tolerance. A 0.05″ tolerance would catch it.
