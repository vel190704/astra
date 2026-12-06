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
| IERS finals2000A.all | UT1-UTC, polar motion (ADR-012) | `astropy-iers-data` package | M2 | | no |
| Ap_Mag V3 (Mallama & Hilton 2018 reference code) | Mars L(λe), L(Ls) tables (Mallama 2007, Tables 6 and 8), test records | SourceForge project `planetary-magnitudes`, copied into `astra_science/magnitudes.py` | M2 | | no |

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

### Planet magnitudes: Mallama & Hilton (2018) and the Ap_Mag reference program

`astra_science/magnitudes.py` ports Eqs. 2–4 and 6–7 of Mallama & Hilton (2018),
Astronomy and Computing 25, 10 (arXiv:1808.01973). The Mars rotational and orbital tables
are taken from the authors' program `Ap_Mag_V3.f90`, downloaded 2026-12-06 from
https://sourceforge.net/projects/planetary-magnitudes/ (folder `Ap_Mag_Current_Version`).
sha256 of the downloaded files:

| File | sha256 |
| --- | --- |
| Ap_Mag_V3.f90 | 79aeb6fbc1bd50f19254b114a447f4d4c6069f93c476038fe638183c6abd1b5b |
| Ap_Mag_Input_V3.txt | 01793127e2f35e0fb85dbac03fedee8b355c4099336d79814fa362061c458c94 |
| Ap_Mag_Output_V3.txt | ec9c8634f86d57c076953753b0f5e66e676544416a413b65dbb08d4ff79b27ba |

The tables are published values (Mallama 2007, Icarus 192, 404, Tables 6 and 8). The
licence of the SourceForge files has **not** been checked yet. Their Stirling routine
reads a 4th first difference that it never computes; we use the complete formula and
reproduce the authors' published Mars test magnitudes to 0.001 mag.
