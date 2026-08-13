"""Analysis result models."""

from __future__ import annotations

from pydantic import BaseModel


class RentalComp(BaseModel):
    """A comparable rental property."""

    label: str
    address: str
    distance_miles: float
    beds: int
    baths: float
    sqft: int
    rent_per_unit: float
    num_units: int = 1
    monthly_rent: float = 0.0  # total building rent used in analysis


class RentScenarios(BaseModel):
    """Three rent scenarios derived from comps."""

    conservative: float
    expected: float
    aggressive: float
    conservative_per_unit: float = 0.0
    expected_per_unit: float = 0.0
    aggressive_per_unit: float = 0.0
    comp_count: int
    num_units: int = 1

    @classmethod
    def from_rents(
        cls,
        rents: list[float],
        *,
        num_units: int = 1,
        per_unit: bool = False,
    ) -> RentScenarios:
        import numpy as np

        if not rents:
            return cls(
                conservative=0.0,
                expected=0.0,
                aggressive=0.0,
                comp_count=0,
                num_units=num_units,
            )
        arr = np.array(rents)
        p25 = float(np.percentile(arr, 25))
        med = float(np.median(arr))
        p75 = float(np.percentile(arr, 75))
        if per_unit:
            return cls(
                conservative_per_unit=p25,
                expected_per_unit=med,
                aggressive_per_unit=p75,
                conservative=p25 * num_units,
                expected=med * num_units,
                aggressive=p75 * num_units,
                comp_count=len(rents),
                num_units=num_units,
            )
        return cls(
            conservative=p25,
            expected=med,
            aggressive=p75,
            conservative_per_unit=p25 / num_units if num_units else p25,
            expected_per_unit=med / num_units if num_units else med,
            aggressive_per_unit=p75 / num_units if num_units else p75,
            comp_count=len(rents),
            num_units=num_units,
        )


class CashFlowBreakdown(BaseModel):
    """Monthly cash flow breakdown."""

    gross_rental_income: float
    vacancy_loss: float
    effective_rental_income: float
    mortgage_pi: float
    property_taxes: float
    insurance: float
    maintenance_reserve: float
    capex_reserve: float
    management_fees: float
    hoa: float
    total_expenses: float
    monthly_cash_flow: float


class InvestmentMetrics(BaseModel):
    """Full investment metrics."""

    noi_annual: float
    cap_rate: float
    cash_on_cash: float
    dscr: float
    grm: float
    one_pct_rule: float
    break_even_occupancy: float
    initial_cash_required: float
    down_payment: float
    closing_costs: float
    loan_amount: float
    ltv: float
    projected_principal_paydown_5yr: float
    projected_equity_gain_5yr: float
    projected_total_equity_5yr: float
    irr_5yr: float
    equity_multiple: float


class DealScoreResult(BaseModel):
    """Deal score and recommendation."""

    score: int
    label: str
    strengths: list[str]
    weaknesses: list[str]
    warnings: list[str]
    recommendation: str


class ScenarioResult(BaseModel):
    """Complete result for one rent × assumption combination."""

    rent_scenario: str
    assumption_name: str
    monthly_rent: float
    cash_flow: CashFlowBreakdown
    metrics: InvestmentMetrics
    deal_score: DealScoreResult | None = None


class NegotiationResult(BaseModel):
    """Price negotiation targets."""

    current_price: float
    current_coc: float
    current_cap_rate: float
    max_price_for_coc: float | None
    coc_reduction_needed: float | None
    coc_reduction_pct: float | None
    max_price_for_cap: float | None
    cap_reduction_needed: float | None
    cap_reduction_pct: float | None
    target_coc: float
    target_cap_rate: float
