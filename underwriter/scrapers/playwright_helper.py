"""Playwright session helper."""

from __future__ import annotations

import json
import logging
import re
from contextlib import contextmanager
from typing import Generator

from underwriter.scrapers.base import ScrapeError

logger = logging.getLogger(__name__)

TIMEOUT_MS = 15000


@contextmanager
def playwright_page() -> Generator:
    """Context manager for Playwright browser page."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
        )
        page = context.new_page()
        try:
            yield page
        finally:
            context.close()
            browser.close()


def fetch_page_json(url: str, script_pattern: str) -> dict:
    """Load URL and extract JSON from script tag."""
    last_error = None
    for attempt in range(2):
        try:
            with playwright_page() as page:
                page.goto(url, timeout=TIMEOUT_MS, wait_until="domcontentloaded")
                page.wait_for_timeout(2000)
                content = page.content()

                # Try __NEXT_DATA__
                match = re.search(
                    r'<script id="__NEXT_DATA__" type="application/json">(.+?)</script>',
                    content,
                    re.DOTALL,
                )
                if match:
                    return json.loads(match.group(1))

                # Try pattern from script_pattern
                if script_pattern:
                    match = re.search(script_pattern, content, re.DOTALL)
                    if match:
                        return json.loads(match.group(1))

                # Try PRELOADED_STATE
                match = re.search(
                    r"window\.__PRELOADED_STATE__\s*=\s*(\{.+?\});?\s*</script>",
                    content,
                    re.DOTALL,
                )
                if match:
                    return json.loads(match.group(1))

                raise ScrapeError("No embedded JSON found on page")
        except Exception as e:
            last_error = e
            logger.warning("Scrape attempt %d failed: %s", attempt + 1, e)
    raise ScrapeError(f"Failed to scrape {url}: {last_error}")
