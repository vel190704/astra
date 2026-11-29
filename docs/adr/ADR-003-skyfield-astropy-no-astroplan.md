# ADR-003: Skyfield + DE440s for Solar System; Astropy for time, units, frames, FITS, timeseries; no Astroplan in v0.1

**Status:** Accepted

## Context
Two engines that both compute alt/az give two slightly different answers. Astroplan
duplicates Skyfield's role and pulls in network-dependent IERS tables.

## Decision
One owner per calculation:
- **Skyfield + JPL DE440s** (`de440s.bsp`, loaded once): Sun, Moon and planet positions,
  rise/transit/set (`almanac.find_risings` / `find_settings` / `find_transits`) and events.
- **Astropy**: time, units, coordinate frames, FITS and timeseries (periodograms).
- **Astroplan** is not used in v0.1.

Astropy may be used as an independent cross-check engine in tests (e.g. star alt/az).

## Consequences
- Fewer conflicting results and fewer runtime downloads.
- Multi-night constraint scheduling is not available off the shelf.

## Revisit when
You need Astroplan's constraint scheduler for multi-night planning.
