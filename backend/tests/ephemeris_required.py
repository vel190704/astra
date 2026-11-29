"""Tests that need the real DE440s file fail loudly (not skip) when it is absent."""

import pytest

from astra_api.core.config import get_settings
from astra_science.ephemeris import Ephemeris, EphemerisNotFoundError, load_ephemeris


def require_ephemeris() -> Ephemeris:
    try:
        return load_ephemeris(get_settings().ephemeris_dir)
    except EphemerisNotFoundError as exc:
        pytest.fail(f"{exc}", pytrace=False)
