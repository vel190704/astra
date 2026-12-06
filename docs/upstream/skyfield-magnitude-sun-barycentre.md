# `planetary_magnitude()` puts the Sun at the barycentre: Mercury off by up to 0.05 mag

*Draft issue for skyfield (github.com/skyfielders/python-skyfield). Checked against
Skyfield 1.55, Python 3.12, NumPy 2.5, DE440s.*

## Problem

`skyfield.magnitudelib.planetary_magnitude()` derives the Sun–planet distance *r* and the
phase angle *α* as if the Sun sat at the Solar System Barycentre:

```python
# magnitudelib.py, planetary_magnitude()
# Shamelessly treat the Sun as sitting at the Solar System Barycenter.
sun_to_observer = position.center_barycentric.xyz.au
observer_to_planet = position.xyz.au
sun_to_planet = sun_to_observer + observer_to_planet
```

The Sun moves around the barycentre by up to about 0.01 au (≈ 2 solar radii), mostly
because of Jupiter. For a planet close to the Sun that is a large relative error in *r*.
For Mercury (r ≈ 0.31–0.47 au) it is 2–3 %, which the 5 log₁₀(r Δ) term turns into
≈ 0.05 mag. It also shifts *α* slightly. The sign of the error depends on where the Sun's
offset from the barycentre points relative to the planet, and that direction rotates on
Jupiter's 12-year period. So the error looks random from date to date.

JPL Horizons computes the same Mallama & Hilton (2018) model with the true Sun. Horizons'
definition of `hEcl-Lon` is "at the instant light leaves [the target]". Horizons and
Skyfield differ by:

| Planet (6 dates, 2026–2027) | max \|Skyfield − Horizons\| | max \|true Sun − Horizons\| |
| --- | --- | --- |
| Mercury | 0.051 mag | 0.0009 mag |
| Venus | 0.015 mag | 0.0004 mag |
| Jupiter | 0.002 mag | 0.0005 mag |
| Saturn, Uranus, Neptune | ≤ 0.001 mag | — |

The "true Sun" column evaluates Skyfield's own per-planet formula (`_mercury_magnitude` etc.)
with the Sun taken at the light-departure time *t − τ*. The remaining residual is
Horizons' 3-decimal output. So the formulas are fine and only the geometry is off.

(Mars also differs by up to 0.047 mag. That is the separate, already-documented omission
of the rotational and orbital-longitude terms. Correcting the Sun's position alone does
not fix Mars.)

## Minimal reproduction

Needs only `skyfield` and `numpy`, plus a local `de440s.bsp`. The Horizons values are
quantity 9 (APmag), observer 500 (geocentre), target 199, at 00:00 UTC, retrieved
2026-12-06 with `EXTRA_PREC=YES`.

```python
"""Skyfield planetary_magnitude: Sun-at-barycentre approximation vs JPL Horizons APmag.

Usage: python repro.py /path/to/de440s.bsp     (needs only skyfield and numpy)
"""
import sys

import numpy as np
from skyfield.api import load, load_file
from skyfield.magnitudelib import _mercury_magnitude, planetary_magnitude

# JPL Horizons APmag (observer quantity 9), geocentric (site 500), target 199 (Mercury),
# retrieved 2026-12-06 with extra precision; Horizons prints 3 decimals.
HORIZONS = {
    (2026, 1, 15): -1.043,
    (2026, 4, 15): 0.043,
    (2026, 8, 15): -1.226,
    (2026, 11, 15): 0.067,
    (2027, 3, 15): 0.284,
    (2027, 9, 15): 0.001,
}

eph = load_file(sys.argv[1])
ts = load.timescale()
earth, sun, mercury = eph["earth"], eph["sun"], eph["mercury"]

print("date         Horizons  Skyfield   diff   | true-Sun  diff")
for (y, m, d), ref in HORIZONS.items():
    t = ts.utc(y, m, d)
    astrometric = earth.at(t).observe(mercury)
    skyfield_mag = planetary_magnitude(astrometric)

    # Same Mallama & Hilton formula, but with the Sun where it really is when the
    # light leaves Mercury (t - light_time), instead of at the barycentre.
    t_dep = ts.tt_jd(t.tt - astrometric.light_time)
    planet = earth.at(t).xyz.au + astrometric.xyz.au
    sun_to_planet = planet - sun.at(t_dep).xyz.au
    obs_to_planet = astrometric.xyz.au
    r = np.linalg.norm(sun_to_planet)
    delta = np.linalg.norm(obs_to_planet)
    ph = np.degrees(np.arccos(sun_to_planet @ obs_to_planet / r / delta))
    true_mag = _mercury_magnitude(r, delta, ph)

    print(f"{y}-{m:02d}-{d:02d}   {ref:+.3f}   {skyfield_mag:+.3f}  {skyfield_mag - ref:+.3f}  |"
          f"  {true_mag:+.3f}  {true_mag - ref:+.4f}")
```

Output:

```
date         Horizons  Skyfield   diff   | true-Sun  diff
2026-01-15   -1.043   -1.003  +0.040  |  -1.043  -0.0002
2026-04-15   +0.043   +0.080  +0.037  |  +0.043  -0.0003
2026-08-15   -1.226   -1.268  -0.042  |  -1.226  -0.0003
2026-11-15   +0.067   +0.016  -0.051  |  +0.066  -0.0009
2027-03-15   +0.284   +0.294  +0.010  |  +0.284  +0.0002
2027-09-15   +0.001   +0.023  +0.022  |  +0.002  +0.0006
```

## Suggested fix

The `Astrometric` position that `planetary_magnitude()` receives already carries its
ephemeris in `position._ephemeris`, which is used for light deflection. When the
ephemeris contains the Sun, take the Sun's position at the light-departure time:

```python
observer_to_planet = position.xyz.au
eph = position._ephemeris
if eph is not None and 10 in eph:
    t_dep = position.t.ts.tt_jd(position.t.tt - position.light_time)
    planet_bcrs = position.center_barycentric.xyz.au + observer_to_planet
    sun_to_planet = planet_bcrs - eph['sun'].at(t_dep).xyz.au
else:
    # Fallback: previous behaviour (Sun at the barycentre).
    sun_to_observer = position.center_barycentric.xyz.au
    sun_to_planet = sun_to_observer + observer_to_planet
```

This works for the array (vector-`t`) case too. It costs one extra Sun lookup. The Saturn
and Uranus sub-latitude calculations use `sun_to_planet`, so they benefit as well.

## Context

We found this while validating against Horizons for a personal observing tool. As a
workaround we compute Mercury, Venus and Mars with the true Sun ourselves. We are happy
to test a patch.

References: Mallama, A. & Hilton, J. L. (2018), *Computing apparent planetary magnitudes
for The Astronomical Almanac*, Astronomy and Computing 25, 10–24, arXiv:1808.01973.
