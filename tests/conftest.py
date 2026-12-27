"""Shared helpers/fixtures for the company test suite."""

import dataclasses
import os
import sys
from pathlib import Path

import pytest

# Keep unit tests DB-free: create_app() uses the in-memory store unless a test
# injects an explicit PostgresStore.
os.environ.setdefault("COMPANY_STORE", "memory")

SRC = Path(__file__).resolve().parents[1] / "src"
if SRC.is_dir() and str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def _to_plain(obj):
    """Unwrap dataclass/pydantic containers WITHOUT coercing leaf types.

    Leaves numpy scalars, NaN, Paths etc. untouched so that
    ``json.dumps(..., allow_nan=False)`` reveals non-JSON-safe fields.
    """
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: _to_plain(getattr(obj, f.name)) for f in dataclasses.fields(obj)}
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if isinstance(obj, dict):
        return {k: _to_plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_plain(v) for v in obj]
    return obj


@pytest.fixture
def jsonable():
    """Return helper converting dataclass/pydantic objects to plain dicts."""
    return _to_plain
