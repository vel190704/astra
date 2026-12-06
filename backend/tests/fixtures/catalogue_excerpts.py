"""Readers for the committed catalogue excerpts (tests/fixtures/catalogue/)."""

import io
from pathlib import Path
from typing import Any

from skyfield.data import hipparcos

EXCERPTS = Path(__file__).parent / "catalogue"


def strip_comments(path: Path) -> str:
    """The excerpt without its '#' attribution header."""
    return "".join(ln for ln in path.open(encoding="utf-8") if not ln.startswith("#"))


def hip_dataframe() -> Any:
    raw = strip_comments(EXCERPTS / "hip_main.excerpt.dat").encode()
    return hipparcos.load_dataframe(io.BytesIO(raw))
