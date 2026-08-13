"""Price negotiation calculations."""

from __future__ import annotations

from underwriter.finance.cashflow import calculate_cash_flow
from underwriter.finance.metrics import calculate_metrics
from underwriter.models.assumptions import AssumptionSet
from underwriter.models.property import PropertyDetails
from underwriter.models.results import NegotiationResult


def _metrics_at_price(
    prop: PropertyDetails,
    assumptions: AssumptionSet,
    monthly_rent: float,
    price: float,
) -> tuple[float, float]:
    """Return (coc, cap_rate) at a given purchase price."""
    adjusted = prop.model_copy(update={"purchase_price": price})
    cf = calculate_cash_flow(adjusted, assumptions, monthly_rent)
    metrics = calculate_metrics(adjusted, assumptions, monthly_rent, cf)
    return metrics.cash_on_cash, metrics.cap_rate


def find_max_price_for_coc(
    prop: PropertyDetails,
    assumptions: AssumptionSet,
    monthly_rent: float,
    target_coc: float,
    low: float = 50000,
    high: float | None = None,
    tolerance: float = 0.001,
) -> float | None:
    """Binary search for max purchase price achieving target CoC."""
    if high is None:
        high = prop.purchase_price * 1.5
    if high <= low:
        return None

    coc_at_low, _ = _metrics_at_price(prop, assumptions, monthly_rent, low)
    if coc_at_low < target_coc:
        return None

    for _ in range(50):
        mid = (low + high) / 2
        coc, _ = _metrics_at_price(prop, assumptions, monthly_rent, mid)
        if abs(coc - target_coc) < tolerance:
            return mid
        if coc >= target_coc:
            low = mid
        else:
            high = mid
    return low


def find_max_price_for_cap_rate(
    prop: PropertyDetails,
    assumptions: AssumptionSet,
    monthly_rent: float,
    target_cap: float,
    low: float = 50000,
    high: float | None = None,
    tolerance: float = 0.001,
) -> float | None:
    """Binary search for max purchase price achieving target cap rate."""
    if high is None:
        high = prop.purchase_price * 1.5
    if high <= low:
        return None

    _, cap_at_low = _metrics_at_price(prop, assumptions, monthly_rent, low)
    if cap_at_low < target_cap:
        return None

    for _ in range(50):
        mid = (low + high) / 2
        _, cap = _metrics_at_price(prop, assumptions, monthly_rent, mid)
        if abs(cap - target_cap) < tolerance:
            return mid
        if cap >= target_cap:
            low = mid
        else:
            high = mid
    return low


def calculate_negotiation(
    prop: PropertyDetails,
    assumptions: AssumptionSet,
    monthly_rent: float,
) -> NegotiationResult:
    """Calculate negotiation price targets."""
    current_coc, current_cap = _metrics_at_price(
        prop, assumptions, monthly_rent, prop.purchase_price
    )
    target_coc = assumptions.target_coc_return
    target_cap = assumptions.target_cap_rate

    max_coc = find_max_price_for_coc(prop, assumptions, monthly_rent, target_coc)
    max_cap = find_max_price_for_cap_rate(prop, assumptions, monthly_rent, target_cap)

    price = prop.purchase_price
    coc_reduction = price - max_coc if max_coc else None
    coc_pct = (coc_reduction / price * 100) if max_coc and price > 0 else None
    cap_reduction = price - max_cap if max_cap else None
    cap_pct = (cap_reduction / price * 100) if max_cap and price > 0 else None

    return NegotiationResult(
        current_price=price,
        current_coc=current_coc,
        current_cap_rate=current_cap,
        max_price_for_coc=max_coc,
        coc_reduction_needed=coc_reduction,
        coc_reduction_pct=coc_pct,
        max_price_for_cap=max_cap,
        cap_reduction_needed=cap_reduction,
        cap_reduction_pct=cap_pct,
        target_coc=target_coc,
        target_cap_rate=target_cap,
    )
