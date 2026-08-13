"""Zillow listing scraper."""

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


def _parse_zillow_json(data: dict, url: str) -> PropertyDetails:
    """Parse Zillow __NEXT_DATA__ JSON into PropertyDetails."""
    props = _dig(data, "props", "pageProps") or {}
    gdp = props.get("gdpClientCache") or props.get("componentProps") or props

    # Try various Zillow data structures
    home = None
    if isinstance(gdp, dict):
        for val in gdp.values():
            if isinstance(val, dict) and ("address" in val or "price" in val or "bedrooms" in val):
                home = val
                break
        if home is None:
            home = props.get("initialData") or props

    if not home:
        home = props

    address = _dig(home, "address") or {}
    if isinstance(address, str):
        street = address
        city = state = zip_code = ""
    else:
        street = address.get("streetAddress") or address.get("street") or ""
        city = address.get("city") or ""
        state = address.get("state") or ""
        zip_code = address.get("zipcode") or address.get("zip") or ""

    price = (
        home.get("price")
        or home.get("unformattedPrice")
        or _dig(home, "hdpUrl", default=0)
    )
    if isinstance(price, str):
        price = float(re.sub(r"[^\d.]", "", price) or 0)

    beds = home.get("bedrooms") or home.get("beds") or 0
    baths = home.get("bathrooms") or home.get("baths") or 0
    sqft = home.get("livingArea") or home.get("sqft") or home.get("livingAreaValue") or 0
    year_built = home.get("yearBuilt")
    hoa = home.get("monthlyHoaFee") or home.get("hoaFee") or 0

    tax_history = home.get("taxHistory") or []
    annual_taxes = 0.0
    if tax_history and isinstance(tax_history, list):
        latest = tax_history[0] if tax_history else {}
        annual_taxes = latest.get("taxPaid") or latest.get("value") or 0

    zestimate = home.get("zestimate") or _dig(home, "zestimate", "amount")
    lat = home.get("latitude") or _dig(home, "latLong", "latitude")
    lon = home.get("longitude") or _dig(home, "latLong", "longitude")
    lot = home.get("lotSize") or home.get("lotAreaValue")
    desc = home.get("description") or ""

    prop_type = home.get("homeType") or home.get("propertyType") or "single_family"

    return PropertyDetails(
        address=street,
        city=city,
        state=state,
        zip_code=str(zip_code),
        purchase_price=float(price or 0),
        beds=int(beds or 0),
        baths=float(baths or 0),
        sqft=int(sqft or 0),
        property_type=str(prop_type).lower().replace(" ", "_"),
        year_built=int(year_built) if year_built else None,
        annual_taxes=float(annual_taxes or 0),
        hoa_monthly=float(hoa or 0),
        lot_sqft=int(lot) if lot else None,
        description=str(desc),
        zestimate=float(zestimate) if zestimate else None,
        latitude=float(lat) if lat else None,
        longitude=float(lon) if lon else None,
        source_url=url,
    )


def scrape_zillow(url: str) -> PropertyDetails:
    """Scrape property details from a Zillow URL."""
    cached = load_cache(url)
    if cached:
        return PropertyDetails(**cached)

    data = fetch_page_json(url, "")
    prop = _parse_zillow_json(data, url)
    if not prop.purchase_price and not prop.address:
        raise ScrapeError("Could not extract property data from Zillow page")
    save_cache(url, prop.model_dump())
    return prop
