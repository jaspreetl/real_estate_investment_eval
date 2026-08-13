"""Realtor.com listing scraper."""

from __future__ import annotations

import logging
import re

from underwriter.models.property import PropertyDetails
from underwriter.scrapers.base import ScrapeError, load_cache, save_cache
from underwriter.scrapers.playwright_helper import fetch_page_json

logger = logging.getLogger(__name__)


def _parse_realtor_homeharvest(url: str) -> PropertyDetails | None:
    """Try HomeHarvest for Realtor.com URLs."""
    try:
        from homeharvest import scrape_property

        props = scrape_property(location=url, return_type="pydantic", extra_property_data=True)
        if not props:
            return None
        p = props[0] if isinstance(props, list) else props

        addr = p.address if hasattr(p, "address") else None
        desc = p.description if hasattr(p, "description") else None

        street = getattr(addr, "street", "") or "" if addr else ""
        city = getattr(addr, "city", "") or "" if addr else ""
        state = getattr(addr, "state", "") or "" if addr else ""
        zip_code = getattr(addr, "zip_code", "") or "" if addr else ""

        beds = getattr(desc, "beds", 0) or 0 if desc else 0
        baths_full = getattr(desc, "baths_full", 0) or 0 if desc else 0
        baths_half = getattr(desc, "baths_half", 0) or 0 if desc else 0
        sqft = getattr(desc, "sqft", 0) or 0 if desc else 0
        year_built = getattr(desc, "year_built", None) if desc else None
        lot_sqft = getattr(desc, "lot_sqft", None) if desc else None
        text = getattr(desc, "text", "") or "" if desc else ""

        tax_val = 0.0
        if hasattr(p, "tax_assessed_value") and p.tax_assessed_value:
            tax_val = float(p.tax_assessed_value) * 0.02  # rough estimate if no tax history

        hoa = getattr(p, "hoa_fee", 0) or 0
        zestimate = getattr(p, "estimated_value", None)

        lat = lon = None
        if hasattr(p, "latitude"):
            lat = p.latitude
            lon = p.longitude

        return PropertyDetails(
            address=street,
            city=city,
            state=state,
            zip_code=str(zip_code),
            purchase_price=float(p.list_price or 0),
            beds=int(beds),
            baths=float(baths_full) + baths_half * 0.5,
            sqft=int(sqft),
            property_type=str(getattr(desc, "type", "single_family") or "single_family"),
            year_built=int(year_built) if year_built else None,
            annual_taxes=tax_val,
            hoa_monthly=float(hoa or 0),
            lot_sqft=int(lot_sqft) if lot_sqft else None,
            description=text,
            zestimate=float(zestimate) if zestimate else None,
            latitude=float(lat) if lat else None,
            longitude=float(lon) if lon else None,
            source_url=url,
        )
    except Exception as e:
        logger.warning("HomeHarvest Realtor scrape failed: %s", e)
        return None


def _parse_realtor_playwright(data: dict, url: str) -> PropertyDetails:
    """Parse Realtor.com page JSON from Playwright."""
    props = data.get("props", {}).get("pageProps", {})
    home = props.get("property") or props.get("initialReduxState", {}).get("propertyDetails", {}) or props

    address = home.get("address") or home.get("location", {}).get("address") or {}
    street = address.get("line") or address.get("street") or ""
    city = address.get("city") or ""
    state = address.get("state_code") or address.get("state") or ""
    zip_code = address.get("postal_code") or address.get("zip") or ""

    price = home.get("list_price") or home.get("price") or 0
    desc = home.get("description") or {}
    beds = desc.get("beds") or home.get("beds") or 0
    baths = desc.get("baths") or home.get("baths") or 0
    sqft = desc.get("sqft") or home.get("sqft") or 0

    return PropertyDetails(
        address=street,
        city=city,
        state=state,
        zip_code=str(zip_code),
        purchase_price=float(price or 0),
        beds=int(beds or 0),
        baths=float(baths or 0),
        sqft=int(sqft or 0),
        source_url=url,
    )


def scrape_realtor(url: str) -> PropertyDetails:
    """Scrape property details from a Realtor.com URL."""
    cached = load_cache(url)
    if cached:
        return PropertyDetails(**cached)

    prop = _parse_realtor_homeharvest(url)
    if prop and (prop.purchase_price or prop.address):
        save_cache(url, prop.model_dump())
        return prop

    data = fetch_page_json(url, "")
    prop = _parse_realtor_playwright(data, url)
    if not prop.purchase_price and not prop.address:
        raise ScrapeError("Could not extract property data from Realtor.com page")
    save_cache(url, prop.model_dump())
    return prop
