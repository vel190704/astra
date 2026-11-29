SHELL := /bin/bash
export PATH := $(HOME)/.local/bin:$(PATH)
export UV_PYTHON_INSTALL_DIR ?= $(HOME)/.local/share/uv/python

BACKEND := backend
FRONTEND := frontend
UV := cd $(BACKEND) && uv run
PNPM := cd $(FRONTEND) && pnpm

.PHONY: install lint types test test-network fetch-data golden

install:
	cd $(BACKEND) && uv sync
	$(PNPM) install --frozen-lockfile

lint:
	$(UV) ruff check .
	$(UV) ruff format --check .
	$(UV) lint-imports
	$(PNPM) lint

types:
	$(UV) mypy
	$(PNPM) typecheck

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
