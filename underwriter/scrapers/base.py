"""Scraper base utilities."""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

CACHE_DIR = Path.home() / ".cache" / "re-underwriter"


def cache_key(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def load_cache(url: str) -> dict | None:
    path = CACHE_DIR / f"{cache_key(url)}.json"
    if path.exists():
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError:
            return None
    return None


def save_cache(url: str, data: dict) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"{cache_key(url)}.json"
    path.write_text(json.dumps(data, indent=2))


class ScrapeError(Exception):
    """Raised when scraping fails."""

    pass
