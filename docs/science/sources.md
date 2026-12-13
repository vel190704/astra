# Data sources

From PLAN.md "Catalogues and external sources". Fill in the licence and set
"Licence verified?" to `yes` only after reading the source's own terms when it is imported.

| Source | Used for | Access | Milestone | Licence | Licence verified? |
| --- | --- | --- | --- | --- | --- |
| JPL DE440s | Sun, Moon, planet positions | Skyfield, local `.bsp` | M1 | | no |
| Hipparcos main catalogue | Stars for map (V ≤ 6.5) and search (all ~118k) | `hip_main.dat` from VizieR I/239 (mirror vizier.cfa.harvard.edu; the CDS FTP path used by Skyfield returned 404 on 2026-12-06) | M3 | CC-BY-NC-3.0 IGO (stated in the catalogue ReadMe) | yes |
| IAU star names (WGSN) | Proper names such as Sirius, Betelgeuse; Bayer IDs | `IAU-CSN.txt` (E. Mamajek, WGSN secretary) | M3 | Creative Commons Attribution, version not stated (file header: “free to use … as long as the source is mentioned”) | yes |
| d3-celestial data | Bayer/Flamsteed designations (`starnames.json`), genitives (`constellations.json`), constellation lines, boundaries, Milky Way (GeoJSON) | GitHub, pinned commit `7e720a3d` | M3 | BSD-3-Clause, © 2015 Olaf Frohn (compilation; upstream catalogues listed in its readme, not separately verified) | yes |
| OpenNGC | Messier, NGC, IC objects with type, size, magnitude, common names | GitHub, pinned commit `be3cd6c5` (`NGC.csv`, `addendum.csv`) | M3 | CC-BY-SA-4.0 (REUSE `dep5`: all files; README) | yes |
| Open-Meteo | Hourly cloud cover (low/mid/high), humidity, wind | REST, no key; cached in memory 1 h; off when `ASTRA_OFFLINE=1` | M3 | CC BY 4.0, free API for non-commercial use only, < 10,000 calls/day (terms page, read 2026-12-13) | yes (terms); attribution wording: see below |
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

## Catalogue build (M3a)

`backend/scripts/build_catalogue.py` downloads the files listed in
`backend/scripts/catalogue/sources.py` into `data/catalogue/` (git-ignored, read-only), checks
each pinned SHA-256, and loads them into Postgres. Each source's URL, checksum, licence and
attribution are also stored in the `catalogue_source` table, and every `celestial_object` row
points to its source, so the object page shows where each value came from.

Two URLs are not content-addressed: the IAU-CSN file (updated in place by the WGSN) and the
Hipparcos mirror. If either changes, the checksum fails and the build stops; re-pin only after
looking at what changed.

### Committed test excerpts (`backend/tests/fixtures/catalogue/`)

Generated by `backend/scripts/catalogue/make_excerpts.py`. Each keeps whole, unmodified rows of
its source and starts with a header giving the source URL, the full file's SHA-256, the
attribution, the licence, and the statement that it is an excerpt that remains under that
licence ('#' lines in text files, an `"_attribution"` member in JSON files).

| Excerpt | Source | Licence | Contents |
| --- | --- | --- | --- |
| `hip_main.excerpt.dat` | Hipparcos (ESA 1997, VizieR I/239) | CC-BY-NC-3.0 IGO | 11 stars used in tests + HIP 421 (no astrometry) |
| `IAU-CSN.excerpt.txt` | IAU WGSN, IAU-CSN | CC BY (version not stated) | 9 names, with the file's own header |
| `NGC.excerpt.csv`, `addendum.excerpt.csv` | OpenNGC (Mattia Verga) | CC-BY-SA-4.0 | 11 + 3 rows (incl. a `Dup` and a `NonEx` entry) |
| `starnames.excerpt.json`, `constellations.excerpt.json` | d3-celestial (Olaf Frohn) | BSD-3-Clause | 10 star entries, 11 constellations |
| `constellations.lines.excerpt.json`, `constellations.borders.excerpt.json`, `mw.excerpt.json` | d3-celestial (Olaf Frohn) | BSD-3-Clause | lines of Ori, CMa, UMi; 12 boundary features; Milky Way level 5 (whole features) |

The Hipparcos licence is non-commercial. ASTRA is a personal, non-commercial project; if that
ever changes, the Hipparcos-derived data and its excerpt must be reconsidered.

### OpenNGC share-alike: my reading (not legal advice)

CC BY-SA 4.0 §2(a)(1)(A) lets anyone "reproduce and Share the Licensed Material, in whole or in
part". A selection of unmodified rows is the Licensed Material shared *in part*; it is not
"Adapted Material" (material "translated, altered, arranged, transformed, or otherwise
modified"). The conditions that apply (§3(a)) are attribution, a copyright/licence notice with
the licence URI, and an indication of any modification; the excerpt header provides all three and
says rows were selected and a header added. If selecting rows were held to be "arranging" (and
so an adaptation), the only extra duty would be to license the excerpt under CC BY-SA 4.0,
which it already is, so the conclusion does not depend on that distinction.

Consequences as I read them:

- The excerpt files themselves stay under CC BY-SA 4.0 and must keep their header.
- Share-alike (§3(b)) applies only to Adapted Material that we *share*. Our code that parses
  OpenNGC is not adapted material, so the repository's code is not affected.
- The Postgres catalogue that `build_catalogue.py` builds locally is never shared, so nothing
  more applies to it. If we ever publish an export derived from OpenNGC (for example a catalogue
  file or a dataset in a release), that export must be released under CC BY-SA 4.0 (or a
  compatible licence) with attribution.
- The repository has no LICENSE file yet. If one is added, the excerpts keep their own licences.

### Milky Way outline on the sky map

The sky map draws d3-celestial's `mw.json` (5 brightness levels) after Ramer-Douglas-Peucker
simplification at 0.3° (30,676 → 2,225 vertices). This is a display simplification of a
decorative outline; the source file is unchanged.

### Open-Meteo forecast

Terms (https://open-meteo.com/en/terms, read 2026-12-13): the free API is for non-commercial use,
under 10,000 calls per day, 5,000 per hour and 600 per minute, and the data is under CC BY 4.0.
ASTRA calls it at most once per hour per location (in-memory cache), only when `ASTRA_OFFLINE=0`.
The UI credits "Weather data by Open-Meteo.com" with a link. The licence page
(https://open-meteo.com/en/license) is rendered by JavaScript and could not be read by script, so
its exact requested attribution wording is **not verified**; check it in a browser.

A forecast is a model prediction from an external source: not a measurement, and not a
published reference value. Decision of 2026-12-13: label it `data_class='derived'` with
`source='open-meteo'`, the model, and the model run's initialisation time. To make the run time
recordable, ASTRA pins one model, **ECMWF IFS 0.25°** (`models=ecmwf_ifs025`; native 3-hourly step,
interpolated to hourly by Open-Meteo), and reads `last_run_initialisation_time` from
`https://api.open-meteo.com/data/ecmwf_ifs025/static/meta.json`. The default "best_match" blend
publishes no single run time (its meta.json returns 404). Missing hours are never filled.

Note: ADR-007 defines `derived` as "computed by ASTRA from other data"; an external model
prediction is recorded under it by decision, with its source fields making the origin explicit.

The test fixture `backend/tests/fixtures/weather/open_meteo_chennai.json` is a real response
recorded on 2026-12-13, trimmed to 12 hours, with the attribution in a `_note` field.
