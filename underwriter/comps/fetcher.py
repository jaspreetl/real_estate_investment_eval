"""Rental comp fetching."""

from __future__ import annotations

import logging
import statistics
from typing import Any

from underwriter.comps.filter import haversine_miles, select_best_comps
from underwriter.models.property import PropertyDetails
from underwriter.models.results import RentalComp, RentScenarios

logger = logging.getLogger(__name__)


def _geocode_address(address: str) -> tuple[float | None, float | None]:
    """Geocode address via Nominatim (free, 1 req/sec)."""
    import time

    import requests

    for query in _geocode_queries(address):
        try:
            time.sleep(1.1)
            resp = requests.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": query, "format": "json", "limit": 1},
                headers={"User-Agent": "real-estate-underwriter/1.0"},
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
            if data:
                return float(data[0]["lat"]), float(data[0]["lon"])
        except Exception as e:
            logger.warning("Geocoding failed for %r: %s", query, e)
    return None, None


def _geocode_queries(address: str) -> list[str]:
    """Build fallback geocode queries from most to least specific."""
    parts = [p.strip() for p in address.split(",") if p.strip()]
    queries = [address]
    if len(parts) >= 3:
        queries.append(", ".join(parts[-3:]))
    if len(parts) >= 2:
        queries.append(", ".join(parts[-2:]))
    return queries


def ensure_coordinates(prop: PropertyDetails) -> PropertyDetails:
    """Ensure property has lat/lon for comp distance calculations."""
    if prop.latitude is not None and prop.longitude is not None:
        return prop
    lat, lon = _geocode_address(prop.full_address)
    if lat and lon:
        return prop.model_copy(update={"latitude": lat, "longitude": lon})
    return prop


def _unit_matches_subject(
    beds: int,
    baths: float,
    sqft: int,
    subject: PropertyDetails,
    *,
    sqft_tolerance: float = 0.25,
) -> bool:
    """Check if a comp unit roughly matches the subject (per-unit for multi-family).

    Unknown sqft on either side is ignored — beds/baths still apply.
    """
    target_beds = round(subject.beds_per_unit) if subject.is_multifamily else subject.beds
    target_baths = subject.baths_per_unit if subject.is_multifamily else subject.baths
    target_sqft = subject.sqft_per_unit if (subject.has_sqft and subject.is_multifamily) else (
        subject.sqft if subject.has_sqft else 0
    )

    if target_beds and beds > 0 and abs(beds - target_beds) > 1:
        return False
    if target_baths and baths > 0 and abs(baths - target_baths) > 0.5:
        return False
    # Only compare sqft when both sides are known
    if target_sqft and sqft > 0:
        low = target_sqft * (1 - sqft_tolerance)
        high = target_sqft * (1 + sqft_tolerance)
        if not (low <= sqft <= high):
            return False
    return True


def _listing_rent_options(prop: Any, subject: PropertyDetails) -> list[tuple[float, int, float, int]]:
    """Extract rent/bed/bath/sqft tuples from a HomeHarvest property."""
    options: list[tuple[float, int, float, int]] = []

    desc = getattr(prop, "description", None)
    desc_beds = int(getattr(desc, "beds", 0) or 0) if desc else 0
    desc_baths = float(getattr(desc, "baths_full", 0) or 0) if desc else 0.0
    if desc:
        desc_baths += float(getattr(desc, "baths_half", 0) or 0) * 0.5
    desc_sqft = int(getattr(desc, "sqft", 0) or 0) if desc else 0

    list_price = getattr(prop, "list_price", None)
    if list_price and list_price > 0:
        options.append((float(list_price), desc_beds, desc_baths, desc_sqft))
        return options

    units = getattr(prop, "units", None) or []
    for unit in units:
        rent = getattr(unit, "list_price", None)
        if not rent or rent <= 0:
            continue
        ud = getattr(unit, "description", None)
        beds = int(getattr(ud, "beds", 0) or 0) if ud else 0
        baths = float(getattr(ud, "baths", 0) or 0) if ud else 0.0
        sqft = int(getattr(ud, "sqft", 0) or 0) if ud else 0
        if _unit_matches_subject(beds, baths, sqft, subject):
            options.append((float(rent), beds, baths, sqft))

    if options:
        return options

    # Building-level price range — pick units matching bed count or use midpoint
    lmin = getattr(prop, "list_price_min", None)
    lmax = getattr(prop, "list_price_max", None)
    if lmin or lmax:
        matching_units = []
        for unit in units:
            ud = getattr(unit, "description", None)
            if not ud:
                continue
            beds = int(getattr(ud, "beds", 0) or 0)
            baths = float(getattr(ud, "baths", 0) or 0)
            sqft = int(getattr(ud, "sqft", 0) or 0)
            rent = getattr(unit, "list_price", None)
            if subject.beds_per_unit and beds == round(subject.beds_per_unit):
                if rent and rent > 0:
                    matching_units.append(float(rent))
                elif sqft > 0:
                    matching_units.append(None)  # placeholder

        if matching_units:
            priced = [r for r in matching_units if r is not None]
            if priced:
                rent = statistics.median(priced)
                options.append((
                    rent,
                    round(subject.beds_per_unit) if subject.beds_per_unit else 0,
                    subject.baths_per_unit if subject.baths_per_unit else 0.0,
                    int(subject.sqft_per_unit) if subject.has_sqft else 0,
                ))
                return options

        low = float(lmin or lmax)
        high = float(lmax or lmin)
        rent = (low + high) / 2
        options.append((
            rent,
            desc_beds or (round(subject.beds_per_unit) if subject.beds_per_unit else 0),
            desc_baths or (subject.baths_per_unit if subject.baths_per_unit else 0.0),
            desc_sqft or (int(subject.sqft_per_unit) if subject.has_sqft else 0),
        ))

    return options


def _property_to_comps(prop: Any, subject: PropertyDetails) -> list[RentalComp]:
    """Convert a HomeHarvest property into one or more RentalComp entries."""
    addr_obj = getattr(prop, "address", None)
    address = ""
    if addr_obj:
        address = getattr(addr_obj, "formatted_address", "") or getattr(addr_obj, "full_line", "") or str(addr_obj)

    sub_lat = subject.latitude or 0.0
    sub_lon = subject.longitude or 0.0
    lat = getattr(prop, "latitude", None)
    lon = getattr(prop, "longitude", None)

    dist = 0.0
    if lat and lon and sub_lat and sub_lon:
        dist = haversine_miles(sub_lat, sub_lon, float(lat), float(lon))

    rent_options = _listing_rent_options(prop, subject)
    if not rent_options:
        return []

    comps: list[RentalComp] = []
    for rent, beds, baths, sqft in rent_options:
        comps.append(
            RentalComp(
                label="",
                address=address,
                distance_miles=round(dist, 1),
                beds=beds,
                baths=baths,
                sqft=sqft,
                rent_per_unit=rent,
                num_units=1,
                monthly_rent=rent * subject.num_units,
            )
        )
    return comps


def _search_queries(prop: PropertyDetails) -> list[str]:
    """Build location queries from most to least specific."""
    queries: list[str] = []
    if prop.full_address:
        queries.append(prop.full_address)
    if prop.address and prop.city:
        queries.append(f"{prop.address}, {prop.city}, {prop.state} {prop.zip_code}".strip())
    if prop.city and prop.state:
        queries.append(f"{prop.city}, {prop.state} {prop.zip_code}".strip())
    if prop.zip_code:
        queries.append(prop.zip_code)
    # dedupe preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for q in queries:
        q = q.strip(", ")
        if q and q not in seen:
            seen.add(q)
            unique.append(q)
    return unique


def _homeharvest_kwargs(prop: PropertyDetails, radius: float, *, strict: bool) -> dict:
    kwargs: dict = {
        "listing_type": "for_rent",
        "radius": radius,
        "return_type": "pydantic",
    }
    if prop.is_multifamily:
        kwargs["property_type"] = ["multi_family", "duplex_triplex"]

    target_beds = round(prop.beds_per_unit) if prop.is_multifamily else prop.beds
    target_baths = prop.baths_per_unit if prop.is_multifamily else prop.baths
    # Only send sqft bounds when subject sqft is known
    target_sqft = 0.0
    if prop.has_sqft:
        target_sqft = prop.sqft_per_unit if prop.is_multifamily else float(prop.sqft)

    if strict and target_beds:
        kwargs["beds_min"] = max(1, target_beds - 1) if target_beds > 1 else target_beds
        kwargs["beds_max"] = target_beds + 1
    if strict and target_baths:
        kwargs["baths_min"] = max(0, target_baths - 0.5)
        kwargs["baths_max"] = target_baths + 1.5
    if strict and target_sqft:
        kwargs["sqft_min"] = int(target_sqft * 0.75)
        kwargs["sqft_max"] = int(target_sqft * 1.25)
    return kwargs


def fetch_comps_homeharvest(
    prop: PropertyDetails,
    radius: float = 1.0,
    *,
    strict: bool = True,
) -> list[RentalComp]:
    """Fetch rental comps via HomeHarvest with progressive location queries."""
    from homeharvest import scrape_property

    all_comps: list[RentalComp] = []
    kwargs = _homeharvest_kwargs(prop, radius, strict=strict)

    for location in _search_queries(prop):
        try:
            properties = scrape_property(location=location, **kwargs)
        except Exception as e:
            logger.warning("HomeHarvest query failed for %r: %s", location, e)
            continue

        if not isinstance(properties, list):
            continue

        for p in properties:
            all_comps.extend(_property_to_comps(p, prop))

        if len(all_comps) >= 10:
            break

    return all_comps


def _remove_rent_outliers(comps: list[RentalComp]) -> list[RentalComp]:
    """Remove extreme rent outliers using IQR when enough comps exist."""
    if len(comps) < 5:
        return comps
    rents = sorted(c.rent_per_unit for c in comps)
    q1 = rents[len(rents) // 4]
    q3 = rents[(3 * len(rents)) // 4]
    iqr = q3 - q1
    if iqr <= 0:
        return comps
    low = q1 - 1.5 * iqr
    high = q3 + 1.5 * iqr
    filtered = [c for c in comps if low <= c.rent_per_unit <= high]
    return filtered if len(filtered) >= 3 else comps


def fetch_rental_comps(
    prop: PropertyDetails,
) -> tuple[list[RentalComp], RentScenarios, bool, str]:
    """
    Fetch and filter rental comps.

    Returns (comps, rent_scenarios, was_relaxed, search_note).
    """
    prop = ensure_coordinates(prop)

    raw_comps: list[RentalComp] = []

    # Try strict search first, then relaxed
    for strict in (True, False):
        try:
            batch = fetch_comps_homeharvest(prop, radius=2.0, strict=strict)
            raw_comps.extend(batch)
        except Exception as e:
            logger.warning("HomeHarvest fetch failed (strict=%s): %s", strict, e)
        if len(raw_comps) >= 5:
            break

    filtered, max_dist, relaxed = select_best_comps(raw_comps, prop, min_comps=3)
    filtered = _remove_rent_outliers(filtered)

    for i, comp in enumerate(filtered):
        comp.label = f"Comp {i + 1}"

    per_unit_rents = [c.rent_per_unit for c in filtered]
    scenarios = RentScenarios.from_rents(
        per_unit_rents,
        num_units=prop.num_units,
        per_unit=True,
    )

    note_parts: list[str] = []
    if not filtered:
        note_parts.append(
            "No multi-family rental comps found nearby. Verify units/beds or enter rent manually."
        )
    elif not prop.has_sqft:
        note_parts.append(
            "Subject sq ft unknown — comps matched by beds/baths/distance only "
            f"({len(filtered)} comps × {prop.num_units} units)."
        )
    elif relaxed:
        note_parts.append(
            f"Search widened to {max_dist:.1f} mi — found {len(filtered)} per-unit comps "
            f"× {prop.num_units} units."
        )
    elif prop.is_multifamily:
        note_parts.append(
            f"Multi-family analysis: {len(filtered)} per-unit comps scaled to "
            f"{prop.num_units} units for total building rent."
        )
    elif max_dist > 0.5:
        note_parts.append(f"Found {len(filtered)} comps within {max_dist:.1f} mi.")

    unknown_sqft_comps = sum(1 for c in filtered if c.sqft <= 0)
    if filtered and unknown_sqft_comps:
        note_parts.append(
            f"{unknown_sqft_comps}/{len(filtered)} comps also lack sq ft — treated as unknown, not rejected."
        )

    return filtered, scenarios, relaxed, " ".join(note_parts)
