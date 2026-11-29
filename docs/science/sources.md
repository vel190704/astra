# Data sources

From PLAN.md "Catalogues and external sources". Fill in the licence and set
"Licence verified?" to `yes` only after reading the source's own terms when it is imported.

| Source | Used for | Access | Milestone | Licence | Licence verified? |
| --- | --- | --- | --- | --- | --- |
| JPL DE440s | Sun, Moon, planet positions | Skyfield, local `.bsp` | M1 | | no |
| Hipparcos main catalogue | Stars for map (V ≤ 6.5) and search (all ~118k) | `skyfield.data.hipparcos` | M3 | | no |
| IAU star names (WGSN) | Proper names such as Sirius, Betelgeuse | Static CSV | M3 | | no |
| d3-celestial data | Constellation lines, IAU boundaries, Milky Way outline (GeoJSON) | Static files | M3 | | no |
| OpenNGC | Messier, NGC, IC objects with type, size, magnitude | Static CSV | M3 | | no |
| Open-Meteo | Hourly cloud cover (low/mid/high), humidity, wind | REST, no key; cache 1 h | M3 | | no |
| JPL Horizons | Golden test values; comets and asteroids later | `astroquery.jplhorizons` | M1 (tests) | | no |
| SIMBAD | Name resolution, object type, cross-IDs | `astroquery.simbad`; cache 30 days | M5 | | no |
| MAST (TESS) | Light curves (SPOC 2-min, QLP), target pixel files later | `lightkurve` | M5 | | no |
| NASA Exoplanet Archive | Reference periods for validation | `astroquery.ipac.nexsci` | M6 | | no |
| Gaia DR3 | Positions, parallax, proper motion, photometry of comparison stars | `astroquery.gaia` (ADQL) | M7 | | no |
| SDSS | Imaging and spectra | `astroquery.sdss` | After v1.0 | | no |

## Notes on specific uses

### JPL Horizons golden values: Jupiter barycentre, not Jupiter centre

`backend/tests/science/golden/jupiter_radec.json` uses Horizons target **`5` (Jupiter system
barycentre)**, not `599` (Jupiter's centre). DE440s contains only the barycentre for
Mars–Pluto (NAIF 4–9); its planet-centre segments are limited to Mercury 199, Venus 299,
Moon 301 and Earth 399. So target 5 compares like with like against Skyfield's
`"jupiter barycenter"`.

Size of the difference, measured from Horizons on 2026-11-29 (vectors of 599 relative to @5,
and quantity-1 RA/Dec of 599 vs 5 from the geocentre, at the six golden instants):

| UTC | ‖599 − 5‖ | Geocentric distance | Angular offset seen from Earth |
| --- | --- | --- | --- |
| 2026-01-15 | 167.5 km | 4.237 au | 47.0 mas |
| 2026-04-15 | 179.6 km | 5.295 au | 44.1 mas |
| 2026-08-15 | 154.1 km | 6.277 au | 32.1 mas |
| 2026-11-15 | 191.2 km | 5.283 au | 15.7 mas |
| 2027-03-15 | 115.2 km | 4.520 au | 6.0 mas |
| 2027-09-15 | 89.4 km | 6.386 au | 18.7 mas |

The offset is set mainly by the Galilean moons, so it changes over days. 0.01″ = 10 mas.
With the golden tolerance at 0.01″, comparing against 599 would fail on 5 of 6 dates, so the
barycentre choice is required, not just tidy. For observing (a ~0.05″ offset), the distinction
does not matter.
