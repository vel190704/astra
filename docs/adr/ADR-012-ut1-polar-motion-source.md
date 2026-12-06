# ADR-012: UT1 and polar motion source

**Status:** Accepted (2026-12-06)

## Context
Topocentric positions (alt/az, rise/set) depend on Earth's rotation angle, i.e. on
UT1. Earth's rotation is irregular, so UT1 − UTC has to be measured and predicted by the
IERS. By default, ASTRA's Skyfield timescale used Skyfield's built-in Δ‑T table
(`load.timescale(builtin=True)`). That table is frozen when each Skyfield version is
released, and after that it extrapolates. With Skyfield 1.55 in December 2026 it was off
from IERS by 0.18 s. That error moves every alt/az by about 2.7″ (Earth turns 15″ per
second of time), and it grows to 0.33 s (about 5″) by late 2027. The M2 tests exposed it:
- Skyfield vs Astropy star alt/az disagreed by up to 4.0″.
- Our alt/az vs JPL Horizons disagreed by 4.3″. Horizons uses IERS Earth-orientation data.

Skyfield also ignores polar motion by default. Polar motion is the wobble of Earth's axis
relative to the crust, which changes alt/az by up to about 0.5″.

## Decision
- The Skyfield timescale is built from the IERS Rapid Service file `finals2000A.all`
  shipped in the **`astropy-iers-data`** package. That package is now a direct dependency.
  It is already required by Astropy and pinned in `uv.lock`. The file gives:
  - daily UT1 − UTC (measured values, flag `I`, then predictions about 1 year ahead, flag `P`);
  - leap seconds;
  - polar motion (x_p, y_p), installed with Skyfield's `install_polar_motion_table`.
- Nothing is downloaded at runtime. `astra_science.earth_orientation` builds the
  timescale once, when `load_ephemeris` runs.
- **Beyond the prediction window**, Skyfield falls back to its long-term Δ‑T model
  (Stephenson, Morrison & Hohenkerk 2016 splines). An error of seconds is possible years
  ahead, which means arcseconds to arcminutes in alt/az. The rest of the engine stays valid.
- **Every scientific API response** states its UT1 regime in `meta.ut1_source`:
  - `iers-final`: measured;
  - `iers-predicted`: inside the prediction window;
  - `skyfield-extrapolated`: beyond it.

  `meta.iers_data_date` gives the last measured day in the file and
  `meta.iers_predicted_until` the end of the predictions; the UI shows both as
  "IERS: measured to …, predicted to …". `/health` counts its 90-day staleness from
  `iers_data_date` (the last *measured* day), because that is when predictions began.
- Astropy, used as the cross-check engine in tests, reads the same bundled file. The
  cross-engine star test therefore checks the reduction chain, not UT1. UT1 itself is
  checked against JPL Horizons, which uses its own EOP file.

## How updates happen
1. Bump the data: `cd backend && uv lock --upgrade-package astropy-iers-data && uv sync`.
   The package is released frequently; check PyPI for the latest.
2. Run `make golden` and review the diff. Some golden alt/az dates use *predicted* EOP
   values, and those may shift by small fractions of an arcsecond. Rows dated before the
   last measured day only shift by IERS's own revisions, which are below 1 ms (< 0.015″).
3. Run `make test` and commit the lockfile and any golden changes together.
4. If `/health` warns that the data is older than 90 days, do the same.

## Consequences
- Alt/az agrees with Horizons to ≤ 1″ and with Astropy to ≤ 0.05″. The tests enforce
  both tolerances. The measured agreement is 0.46″ and 0.001″ respectively.
- Most of the remaining ~0.4″ against Horizons comes from polar motion. With IERS UT1 but
  polar motion turned off, we match Horizons to ≤ 0.06″. So Horizons' topocentric
  quantity 4 behaves as if polar motion were not applied. We keep polar motion because
  the IERS Conventions (2010, ch. 5) require it and Astropy agrees with it. This conclusion
  is inferred from the residuals; confirm it in the Horizons manual before citing it. A
  diagnostic test (`test_horizons_residual_is_polar_motion`) keeps the explanation honest.
- Results for a given instant can change slightly when the IERS data is updated, because
  predictions get replaced by measurements. `meta` makes this visible.
- One more direct dependency to keep fresh. It is a data-only package with no code risk.

## Revisit when
A runtime IERS refresh is needed. For example, the app stays deployed without updates
long enough that dates fall beyond the prediction window. Skyfield's `load('finals2000A.all')`
with an explicit refresh would then go in the API layer, never in `astra_science`.
