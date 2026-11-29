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
