SHELL := /bin/bash
export PATH := $(HOME)/.local/bin:$(PATH)
export UV_PYTHON_INSTALL_DIR ?= $(HOME)/.local/share/uv/python

BACKEND := backend
FRONTEND := frontend
UV := cd $(BACKEND) && uv run
PNPM := cd $(FRONTEND) && pnpm

.PHONY: install lint types test test-network fetch-data golden openapi check-contract

install:
	cd $(BACKEND) && uv sync
	$(PNPM) install --frozen-lockfile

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

test:
	$(UV) pytest
	$(PNPM) test

test-network:
	$(UV) pytest -m network --force-enable-socket

fetch-data:
	$(UV) python scripts/fetch_ephemeris.py

golden:
	$(UV) python scripts/make_golden.py
	@echo "Now review: git diff backend/tests/science/golden/"
