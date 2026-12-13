SHELL := /bin/bash
export PATH := $(HOME)/.local/bin:$(PATH)
export UV_PYTHON_INSTALL_DIR ?= $(HOME)/.local/share/uv/python

BACKEND := backend
FRONTEND := frontend
UV := cd $(BACKEND) && uv run
PNPM := cd $(FRONTEND) && pnpm

.PHONY: help install dev db migrate lint types test test-network e2e fetch-data catalogue golden openapi check-contract backup backup-verify restore

help:
	@echo "install       uv sync + pnpm install + pre-commit hooks"
	@echo "dev           Postgres (Docker) + migrations + API :8000 + web :5173, with reload"
	@echo "test          offline backend + frontend tests"
	@echo "test-network  live archive tests (JPL Horizons, Open-Meteo)"
	@echo "e2e           Playwright tests (own servers on :8001/:5174, own fresh astra_e2e database)"
	@echo "lint | types  linters | mypy + tsc + OpenAPI client regeneration"
	@echo "fetch-data    download and verify DE440s into data/ephemeris"
	@echo "catalogue     download (pinned, verified) and load stars + deep-sky objects into Postgres"
	@echo "golden        regenerate golden files from Horizons (review the diff!)"
	@echo "backup        pg_dump (container, 17) + blobs + manifest into data/backups/<UTC time>/"
	@echo "backup-verify check a backup: hashes, scratch restore, row counts (DIR=..., default latest)"
	@echo "restore       restore DIR=... into a NEW database INTO=...; blobs copied, never overwritten"

install:
	cd $(BACKEND) && uv sync
	$(PNPM) install --frozen-lockfile
	$(UV) pre-commit install

db:
	docker compose up -d --wait db

migrate: db
	$(UV) alembic upgrade head

# API and web run natively with hot reload; Ctrl-C stops both (Postgres keeps running).
dev: migrate
	@trap 'kill 0' EXIT; \
	(cd $(BACKEND) && uv run uvicorn astra_api.main:create_app --factory --reload \
		--host 127.0.0.1 --port 8000) & \
	(cd $(FRONTEND) && pnpm dev) & \
	wait

lint:
	$(UV) ruff check .
	$(UV) ruff format --check .
	$(UV) lint-imports
	$(PNPM) lint

types: openapi
	$(UV) mypy
	$(PNPM) typecheck

# Regenerate the OpenAPI document and the TypeScript client from the app (no server needed).
openapi:
	$(UV) python -m astra_api.openapi_dump > ../$(FRONTEND)/openapi.json
	$(PNPM) gen:api >/dev/null

# CI: fail if the committed contract differs from what the code generates (ADR-008).
CONTRACT := $(FRONTEND)/openapi.json $(FRONTEND)/src/api/schema.d.ts
check-contract: openapi
	@test -z "$$(git status --porcelain -- $(CONTRACT))" || { \
		echo "OpenAPI contract is out of date: run 'make types' and commit the result."; \
		git --no-pager diff --stat -- $(CONTRACT); exit 1; }

test: db
	$(UV) pytest
	$(PNPM) test

# Never migrates or touches the dev database: Playwright recreates astra_e2e itself.
e2e: db
	$(PNPM) e2e

test-network:
	$(UV) pytest -m network --force-enable-socket

fetch-data:
	$(UV) python scripts/fetch_ephemeris.py

catalogue: migrate
	$(UV) python scripts/build_catalogue.py

golden:
	$(UV) python scripts/make_golden.py
	@echo "Now review: git diff backend/tests/science/golden/"

# Backups (README, "Backups"). Postgres tools run inside the db container (pg_dump 17).
backup: db
	$(UV) python scripts/backup.py backup

backup-verify: db
	$(UV) python scripts/backup.py verify $(or $(DIR),latest)

restore: db
	@test -n "$(DIR)" -a -n "$(INTO)" || { echo "usage: make restore DIR=<backup dir> INTO=<new database>"; exit 2; }
	$(UV) python scripts/backup.py restore $(DIR) --into $(INTO)
