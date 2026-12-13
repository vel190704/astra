# Runtime dependencies added after v0.1

Every dependency needs your approval first (CLAUDE.md). This file records why each one is here
and its licence, as read from the installed wheel's metadata. The catalogue *data* licences
live in [science/sources.md](science/sources.md).

| Package | Version | Licence (wheel metadata) | Used for | Since |
|---|---|---|---|---|
| python-multipart | 0.0.34 | Apache-2.0 | FastAPI form/file uploads (journal media) | M4b |
| Pillow | 13.0.0 | MIT-CMU (HPND) | Reading uploaded images, writing the JPEG display copy of HEIC | M4b |
| pillow-heif | 1.9.0 | BSD-3-Clause source; **binary wheel GPLv2** (see below) | Decoding phone HEIC/HEIF photos | M4b |
| Jinja2 | 3.1.6 | BSD-3-Clause | HTML template of the PDF export | M4c |
| WeasyPrint | 70.0 | BSD-3-Clause | PDF export (HTML/CSS to PDF) | M4c |

pandas (BSD-3-Clause) was already a dependency; the CSV export uses it.

WeasyPrint brings in: pydyf, tinycss2, cssselect2 (BSD-3-Clause), tinyhtml5 (MIT), fonttools
(MIT), brotli (MIT), zopfli (Apache-2.0) and **Pyphen**. Pyphen is tri-licensed
GPL-2.0-or-later OR LGPL-2.1-or-later OR MPL-1.1, and ASTRA uses it under MPL-1.1/LGPL. Its
bundled hyphenation dictionaries carry their own licences. WeasyPrint also needs these
**system libraries**: Pango (with pangoft2), HarfBuzz (with harfbuzz-subset) and fontconfig. They
were already present on the development machine, CI's Ubuntu runners have them, and
`docker/api/Dockerfile` installs them.

## Libraries bundled inside the wheels

**pillow-heif** wheels bundle the following, according to the wheel's `LICENSES_bundled.txt`:

| Library | Version | Licence |
|---|---|---|
| libheif | 1.23.7 | LGPL-3.0 |
| libde265 (HEVC decoder) | 1.1.3 | LGPL-3.0 |
| x265 (HEVC encoder) | 4.3 | GPL-2.0 |

Because of x265, pillow-heif's own notice says the binary wheel as a whole is **GPLv2**. ASTRA
only decodes HEIC; it never encodes it. Running it locally imposes no obligations. Obligations
under the GPL arise only if someone *distributes* a built artefact that contains the wheel, for
example if the M4c Docker image were pushed to a public registry. The repository itself contains
no wheel. If that ever happens, publish the corresponding source links (listed in the notice
file) or build the image without pillow-heif.

**Decision (2026-12-13): the Docker image is never published.** `docker/api/Dockerfile` is built
in CI only, to check the backend installs with WeasyPrint's system libraries. No workflow pushes
it to a registry, and the Dockerfile's header repeats this note. Revisit before any push.

**Pillow** wheels bundle libjpeg-turbo, libpng, libtiff, libwebp, libavif, openjpeg, freetype,
harfbuzz, lcms2, zlib/zstd/brotli/xz and libxcb. All are under permissive licences. The full
list is in the wheel's SBOM (`pillow-*.dist-info/sboms/auditwheel.cdx.json`).
