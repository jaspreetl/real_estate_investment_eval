"""URL router for listing scrapers."""

from __future__ import annotations

import re
from enum import Enum

from underwriter.models.property import PropertyDetails
from underwriter.scrapers.base import ScrapeError
from underwriter.scrapers.redfin import scrape_redfin
from underwriter.scrapers.realtor import scrape_realtor
from underwriter.scrapers.zillow import scrape_zillow
from underwriter.utils.multifamily import enrich_multifamily


class ListingSite(str, Enum):
    ZILLOW = "zillow"
    REDFIN = "redfin"
    REALTOR = "realtor"
    UNKNOWN = "unknown"


def detect_site(url: str) -> ListingSite:
    """Detect listing site from URL."""
    url_lower = url.lower()
    if "zillow.com" in url_lower:
        return ListingSite.ZILLOW
    if "redfin.com" in url_lower:
        return ListingSite.REDFIN
    if "realtor.com" in url_lower:
        return ListingSite.REALTOR
    return ListingSite.UNKNOWN


def is_valid_listing_url(url: str) -> bool:
    """Check if URL looks like a supported listing URL."""
    if detect_site(url) == ListingSite.UNKNOWN:
        return False
    patterns = [
        r"zillow\.com/homedetails/",
        r"zillow\.com/.*/\d+_zpid",
        r"redfin\.com/.*/home/",
        r"realtor\.com/realestateandhomes-detail/",
    ]
    return any(re.search(p, url, re.I) for p in patterns)


def scrape_listing(url: str) -> PropertyDetails:
    """Scrape property details from a listing URL."""
    site = detect_site(url)
    if site == ListingSite.ZILLOW:
        prop = scrape_zillow(url)
    elif site == ListingSite.REDFIN:
        prop = scrape_redfin(url)
    elif site == ListingSite.REALTOR:
        prop = scrape_realtor(url)
    else:
        raise ScrapeError(f"Unsupported listing URL: {url}")
    return enrich_multifamily(prop)
