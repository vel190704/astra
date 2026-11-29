SHELL := /bin/bash
export PATH := $(HOME)/.local/bin:$(PATH)
export UV_PYTHON_INSTALL_DIR ?= $(HOME)/.local/share/uv/python

BACKEND := backend
UV := cd $(BACKEND) && uv run

.PHONY: install lint types test test-network fetch-data golden

install:
	cd $(BACKEND) && uv sync

lint:
	$(UV) ruff check .
	$(UV) ruff format --check .
	$(UV) lint-imports

types:
	$(UV) mypy

test:
	$(UV) pytest

test-network:
	$(UV) pytest -m network --force-enable-socket

fetch-data:
	$(UV) python scripts/fetch_ephemeris.py

golden:
	$(UV) python scripts/make_golden.py
	@echo "Now review: git diff backend/tests/science/golden/"
