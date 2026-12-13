# ASTRA API image, built in CI only to prove the backend installs and runs in a clean
# environment with WeasyPrint's system libraries (docker/api, decided 2026-12-13: Dockerfile
# only, no compose service, no ADR).
#
# LICENCE NOTE: this image is never published (no registry push, in CI or elsewhere). It
# contains the pillow-heif binary wheel, which bundles x265 (GPL-2.0) and libheif/libde265
# (LGPL-3.0); the wheel as a whole is GPLv2 (docs/dependencies.md). Publishing the image
# would mean distributing GPL code, with the source-offer obligations that brings. Do not
# push it without resolving that first.
#
# Build:  docker build -f docker/api/Dockerfile -t astra-api .
# Run:    docker run --rm -p 127.0.0.1:8000:8000 -v "$PWD/data:/data" \
#           -e ASTRA_DATABASE_URL=... astra-api        (bind to localhost only, ADR-010)

FROM python:3.12-slim-bookworm

# WeasyPrint (PDF export) needs Pango, HarfBuzz (with subset) and fontconfig, plus a font.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b libharfbuzz-subset0 libfontconfig1 \
      fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never

WORKDIR /app/backend
# Dependencies first (cached layer), then the project itself.
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY backend/ ./
RUN uv sync --locked --no-dev

RUN useradd --system --uid 10001 astra && mkdir /data && chown astra /data
USER astra
ENV ASTRA_DATA_DIR=/data ASTRA_LOG_JSON=1 PATH="/app/backend/.venv/bin:$PATH"
EXPOSE 8000
CMD ["uvicorn", "astra_api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
