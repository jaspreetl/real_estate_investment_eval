"""Monthly cash flow calculations."""

from __future__ import annotations

from underwriter.finance.mortgage import monthly_payment
from underwriter.models.assumptions import AssumptionSet
from underwriter.models.property import PropertyDetails
from underwriter.models.results import CashFlowBreakdown


def calculate_cash_flow(
    prop: PropertyDetails,
    assumptions: AssumptionSet,
    monthly_rent: float,
) -> CashFlowBreakdown:
    """Calculate monthly cash flow breakdown."""
    purchase = prop.purchase_price
    down = purchase * assumptions.down_payment_pct
    loan = purchase - down
    closing = purchase * assumptions.closing_costs_pct

    gross = monthly_rent
    vacancy_loss = gross * assumptions.vacancy_pct
    effective = gross - vacancy_loss

    mortgage_pi = monthly_payment(loan, assumptions.interest_rate, assumptions.loan_term_years)
    taxes = prop.annual_taxes / 12
    insurance = prop.insurance_annual / 12
    maintenance = gross * assumptions.maintenance_pct
    capex = gross * assumptions.capex_pct
    management = gross * assumptions.management_pct
    hoa = prop.hoa_monthly

    opex_ex_mortgage = taxes + insurance + maintenance + capex + management + hoa
    total_expenses = mortgage_pi + opex_ex_mortgage
    monthly_cf = effective - total_expenses

    return CashFlowBreakdown(
        gross_rental_income=gross,
        vacancy_loss=vacancy_loss,
        effective_rental_income=effective,
        mortgage_pi=mortgage_pi,
        property_taxes=taxes,
        insurance=insurance,
        maintenance_reserve=maintenance,
        capex_reserve=capex,
        management_fees=management,
        hoa=hoa,
        total_expenses=total_expenses,
        monthly_cash_flow=monthly_cf,
    )
