"""Load golden JSON files written by scripts/make_golden.py."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

GOLDEN_DIR = Path(__file__).parent / "golden"


def load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((GOLDEN_DIR / name).read_text())
    return data


def utc(iso: str) -> datetime:
    return datetime.fromisoformat(iso)


def row_id(row: dict[str, Any]) -> str:
    return f"{row.get('body', '')}@{row['utc']}"
