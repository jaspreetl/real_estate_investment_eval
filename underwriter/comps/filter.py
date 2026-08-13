"""Rental comp filtering and distance calculations."""

from __future__ import annotations

import math

from underwriter.models.property import PropertyDetails
from underwriter.models.results import RentalComp


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance in miles between two coordinates."""
    r = 3959  # Earth radius in miles
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _target_beds(subject: PropertyDetails) -> float:
    if subject.is_multifamily:
        return subject.beds_per_unit
    return float(subject.beds)


def _target_sqft(subject: PropertyDetails) -> float:
    if not subject.has_sqft:
        return 0.0
    if subject.is_multifamily:
        return subject.sqft_per_unit
    return float(subject.sqft)


def _target_baths(subject: PropertyDetails) -> float:
    if subject.is_multifamily:
        return subject.baths_per_unit
    return float(subject.baths)


def filter_comps(
    comps: list[RentalComp],
    subject: PropertyDetails,
    max_distance: float = 0.5,
    sqft_tolerance: float = 0.20,
    bath_tolerance: float = 0.5,
    *,
    require_known_beds: bool = True,
    match_sqft: bool | None = None,
) -> list[RentalComp]:
    """Filter comps by distance, beds, baths, and optionally sqft.

    Missing sqft is treated as unknown, not as a mismatch:
    - If the subject has no sqft, sqft is never used for filtering.
    - If a comp has no sqft, it is kept when the subject *does* have sqft
      (beds/baths/distance still apply).
    """
    if match_sqft is None:
        match_sqft = subject.has_sqft

    if subject.latitude is None or subject.longitude is None:
        return _rank_comps(_dedupe_comps(_scale_comp_totals(comps, subject)), subject)

    filtered: list[RentalComp] = []
    subject_addr = subject.address.lower().strip()
    target_beds = _target_beds(subject)
    target_baths = _target_baths(subject)
    target_sqft = _target_sqft(subject) if match_sqft else 0.0

    for comp in comps:
        if subject_addr and comp.address.lower().strip().startswith(subject_addr):
            continue
        if comp.distance_miles > max_distance:
            continue
        if target_beds and comp.beds > 0:
            bed_delta = abs(comp.beds - round(target_beds))
            if subject.is_multifamily:
                if bed_delta > 1:
                    continue
            elif bed_delta > 0:
                continue
        if target_beds and comp.beds == 0 and require_known_beds:
            continue
        if target_baths and comp.baths > 0 and abs(comp.baths - target_baths) > bath_tolerance:
            continue
        # Only apply sqft when BOTH subject and comp have known values
        if match_sqft and target_sqft and comp.sqft > 0:
            low = target_sqft * (1 - sqft_tolerance)
            high = target_sqft * (1 + sqft_tolerance)
            if not (low <= comp.sqft <= high):
                continue
        filtered.append(comp)

    return _rank_comps(_dedupe_comps(_scale_comp_totals(filtered, subject)), subject)


def _scale_comp_totals(comps: list[RentalComp], subject: PropertyDetails) -> list[RentalComp]:
    """Ensure monthly_rent reflects total income for the subject's unit count."""
    scaled: list[RentalComp] = []
    for comp in comps:
        total = comp.rent_per_unit * subject.num_units
        scaled.append(comp.model_copy(update={"monthly_rent": total, "num_units": subject.num_units}))
    return scaled


def _dedupe_comps(comps: list[RentalComp]) -> list[RentalComp]:
    """Remove duplicate comps by address + per-unit rent."""
    seen: set[tuple[str, float]] = set()
    unique: list[RentalComp] = []
    for comp in comps:
        key = (comp.address.lower().strip(), round(comp.rent_per_unit, 0))
        if key in seen:
            continue
        seen.add(key)
        unique.append(comp)
    return unique


def _rank_comps(comps: list[RentalComp], subject: PropertyDetails) -> list[RentalComp]:
    """Prefer closer comps with known beds/sqft when available."""
    target_beds = round(_target_beds(subject)) if _target_beds(subject) else 0

    def sort_key(comp: RentalComp) -> tuple:
        bed_match = 0 if (comp.beds and target_beds and comp.beds == target_beds) else 1
        has_beds = 0 if comp.beds > 0 else 1
        # Prefer known sqft only when subject has sqft to compare against
        has_sqft = 0 if (not subject.has_sqft or comp.sqft > 0) else 1
        return (bed_match, has_beds, has_sqft, comp.distance_miles, -comp.rent_per_unit)

    return sorted(comps, key=sort_key)


def select_best_comps(
    comps: list[RentalComp],
    subject: PropertyDetails,
    min_comps: int = 3,
) -> tuple[list[RentalComp], float, bool]:
    """Progressively relax filters until enough comps are found."""
    if not comps:
        return [], 0.5, False

    if subject.has_sqft:
        strategies = [
            # (max_dist, sqft_tol_or_None, require_beds, match_sqft)
            (0.5, 0.20, True, True),
            (1.0, 0.20, True, True),
            (1.0, 0.30, True, True),
            (2.0, 0.30, False, True),
            (2.0, None, False, False),  # drop sqft filter if still short
        ]
    else:
        # No subject sqft — match on beds/baths/distance only
        strategies = [
            (0.5, None, True, False),
            (1.0, None, True, False),
            (2.0, None, False, False),
        ]

    for max_dist, sqft_tol, require_beds, match_sqft in strategies:
        filtered = filter_comps(
            comps,
            subject,
            max_distance=max_dist,
            sqft_tolerance=sqft_tol if sqft_tol is not None else 1.0,
            require_known_beds=require_beds,
            match_sqft=match_sqft,
        )
        if len(filtered) >= min_comps:
            relaxed = max_dist > 0.5 or not match_sqft or not require_beds
            return filtered, max_dist, relaxed

    filtered = filter_comps(
        comps,
        subject,
        max_distance=2.0,
        sqft_tolerance=1.0,
        require_known_beds=False,
        match_sqft=False,
    )
    return filtered, 2.0, True
