"""Tests that need the real DE440s file fail loudly (not skip) when it is absent."""

from functools import cache

import pytest

from astra_api.core.config import get_settings
from astra_science.ephemeris import Ephemeris, EphemerisNotFoundError, load_ephemeris


@cache
def _load() -> Ephemeris:
    # Loaded once per test session: the kernel and IERS timescale are immutable.
    return load_ephemeris(get_settings().ephemeris_dir)


def require_ephemeris() -> Ephemeris:
    try:
        return _load()
    except EphemerisNotFoundError as exc:
        pytest.fail(f"{exc}", pytrace=False)
