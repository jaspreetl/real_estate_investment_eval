"""Investment assumption models."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AssumptionSet(BaseModel):
    """Financing and operating assumptions for underwriting.

    Primary (default) financing: 3% down — formerly Assumption B.
    """

    name: str = "Primary (3% down)"
    down_payment_pct: float = Field(ge=0, le=1, default=0.03)
    interest_rate: float = Field(ge=0, default=0.065)
    loan_term_years: int = Field(ge=1, default=30)
    closing_costs_pct: float = Field(ge=0, default=0.03)
    vacancy_pct: float = Field(ge=0, le=1, default=0.05)
    maintenance_pct: float = Field(ge=0, le=1, default=0.05)
    capex_pct: float = Field(ge=0, le=1, default=0.05)
    management_pct: float = Field(ge=0, le=1, default=0.08)
    target_coc_return: float = Field(default=0.08, description="Target cash-on-cash for negotiation")
    target_cap_rate: float = Field(default=0.08, description="Target cap rate for negotiation")

    @classmethod
    def primary(cls) -> AssumptionSet:
        """Primary underwriting assumptions (3% down)."""
        return cls(
            name="Primary (3% down)",
            down_payment_pct=0.03,
            interest_rate=0.065,
            loan_term_years=30,
            closing_costs_pct=0.03,
            vacancy_pct=0.05,
            maintenance_pct=0.05,
            capex_pct=0.05,
            management_pct=0.08,
        )

    # Backwards-compatible alias
    @classmethod
    def aggressive(cls) -> AssumptionSet:
        return cls.primary()

    @classmethod
    def default_sets(cls) -> list[AssumptionSet]:
        """Return the single primary assumption set used by the program."""
        return [cls.primary()]


class GlobalSettings(BaseModel):
    """Global defaults not tied to a specific assumption set."""

    insurance_annual_pct: float = 0.0035
    appreciation_rate: float = 0.03
