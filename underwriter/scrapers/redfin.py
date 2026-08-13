"""Redfin listing scraper."""

from __future__ import annotations

import logging
import re
from typing import Any

from underwriter.models.property import PropertyDetails
from underwriter.scrapers.base import ScrapeError, load_cache, save_cache
from underwriter.scrapers.playwright_helper import fetch_page_json

logger = logging.getLogger(__name__)


def _dig(data: Any, *keys: str, default=None):
    for key in keys:
        if isinstance(data, dict):
            data = data.get(key, default)
        else:
            return default
    return data


def _parse_redfin_json(data: dict, url: str) -> PropertyDetails:
    """Parse Redfin preloaded state JSON."""
    home = _dig(data, "ReactServerAgent", "preloadedData", "property") or {}
    if not home:
        # Try alternate structure
        for key in data:
            val = data[key]
            if isinstance(val, dict):
                if "property" in val:
                    home = val["property"]
                    break
                if "address" in val or "price" in val:
                    home = val
                    break

    address_info = home.get("address") or {}
    street = address_info.get("streetAddress") or home.get("streetLine") or ""
    city = address_info.get("city") or home.get("city") or ""
    state = address_info.get("stateOrProvinceCode") or home.get("state") or ""
    zip_code = address_info.get("zip") or home.get("zip") or ""

    price = home.get("price") or home.get("listPrice") or home.get("latestPrice") or 0
    if isinstance(price, dict):
        price = price.get("value") or 0

    beds = home.get("beds") or home.get("numBeds") or 0
    baths = home.get("baths") or home.get("numBaths") or 0
    sqft = home.get("sqFt") or home.get("sqft") or home.get("lotSqFt") or 0
    year_built = home.get("yearBuilt")
    hoa = home.get("hoa") or home.get("hoaFee") or 0
    if isinstance(hoa, dict):
        hoa = hoa.get("amount") or 0

    taxes = home.get("taxes") or home.get("taxAnnualAmount") or 0
    if isinstance(taxes, dict):
        taxes = taxes.get("amount") or 0

    lat = _dig(home, "latLong", "latitude") or home.get("latitude")
    lon = _dig(home, "latLong", "longitude") or home.get("longitude")
    lot = home.get("lotSize") or home.get("lotSqFt")
    desc = home.get("publicRemarks") or home.get("description") or ""
    zestimate = home.get("avm") or home.get("predictedValue")
    if isinstance(zestimate, dict):
        zestimate = zestimate.get("value")

    return PropertyDetails(
        address=street,
        city=city,
        state=state,
        zip_code=str(zip_code),
        purchase_price=float(price or 0),
        beds=int(beds or 0),
        baths=float(baths or 0),
        sqft=int(sqft or 0),
        property_type="single_family",
        year_built=int(year_built) if year_built else None,
        annual_taxes=float(taxes or 0),
        hoa_monthly=float(hoa or 0) / 12 if hoa and hoa > 1000 else float(hoa or 0),
        lot_sqft=int(lot) if lot else None,
        description=str(desc),
        zestimate=float(zestimate) if zestimate else None,
        latitude=float(lat) if lat else None,
        longitude=float(lon) if lon else None,
        source_url=url,
    )


def scrape_redfin(url: str) -> PropertyDetails:
    """Scrape property details from a Redfin URL."""
    cached = load_cache(url)
    if cached:
        return PropertyDetails(**cached)

    data = fetch_page_json(url, "")
    prop = _parse_redfin_json(data, url)
    if not prop.purchase_price and not prop.address:
        raise ScrapeError("Could not extract property data from Redfin page")
    save_cache(url, prop.model_dump())
    return prop
