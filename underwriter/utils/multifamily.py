"""Multi-family property helpers."""

from __future__ import annotations

import re

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from underwriter.models.property import PropertyDetails

MULTIFAMILY_TYPES = {
    "multi_family",
    "duplex_triplex",
    "multi-family",
    "duplex",
    "triplex",
    "fourplex",
}


def infer_num_units(description: str = "", property_type: str = "") -> int | None:
    """Infer unit count from listing description or property type."""
    text = f"{description} {property_type}".lower()
    patterns = [
        (r"\bfourplex\b|\b4[\s-]?plex\b|\bfour[\s-]family\b", 4),
        (r"\btriplex\b|\b3[\s-]?plex\b|\btriple[\s-]decker\b|\bthree[\s-]family\b", 3),
        (r"\bduplex\b|\b2[\s-]?plex\b|\btwo[\s-]family\b|\b2[\s-]family\b|\bdouble[\s-]decker\b", 2),
    ]
    for pattern, units in patterns:
        if re.search(pattern, text):
            return units
    match = re.search(r"(\d+)\s*(?:unit|family|apt|apartment)s?\b", text)
    if match:
        count = int(match.group(1))
        if 2 <= count <= 20:
            return count
    if property_type.lower().replace("-", "_") in MULTIFAMILY_TYPES:
        return 2
    return None


def is_multifamily_property(property_type: str, num_units: int) -> bool:
    """Return True if property should be analyzed as multi-family."""
    if num_units >= 2:
        return True
    normalized = property_type.lower().replace("-", "_")
    return normalized in MULTIFAMILY_TYPES


def enrich_multifamily(prop: "PropertyDetails") -> "PropertyDetails":
    """Apply multi-family defaults from listing text and property type."""
    inferred = infer_num_units(prop.description, prop.property_type)
    updates: dict = {}
    if inferred and prop.num_units < 2:
        updates["num_units"] = inferred
    normalized = prop.property_type.lower().replace("-", "_")
    if is_multifamily_property(normalized, updates.get("num_units", prop.num_units)):
        updates["property_type"] = "multi_family"
    if updates:
        return prop.model_copy(update=updates)
    return prop
