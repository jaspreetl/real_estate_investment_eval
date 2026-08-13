"""Pytest configuration."""

import os
import tempfile
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def test_db(monkeypatch):
    """Use a temporary database for tests."""
    db_dir = Path(tempfile.mkdtemp())
    db_path = db_dir / "test_analyses.db"
    monkeypatch.setenv("UNDERWRITER_DB_PATH", str(db_path))
