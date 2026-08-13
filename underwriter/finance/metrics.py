"""Investment metrics calculations."""

from __future__ import annotations

from underwriter.finance.cashflow import calculate_cash_flow
from underwriter.finance.mortgage import monthly_payment, principal_paydown_over_years
from underwriter.finance.projection import calculate_5yr_projection
from underwriter.models.assumptions import AssumptionSet
from underwriter.models.property import PropertyDetails
from underwriter.models.results import CashFlowBreakdown, InvestmentMetrics


def calculate_metrics(
    prop: PropertyDetails,
    assumptions: AssumptionSet,
    monthly_rent: float,
    cash_flow: CashFlowBreakdown | None = None,
) -> InvestmentMetrics:
    """Calculate all investment metrics."""
    if cash_flow is None:
        cash_flow = calculate_cash_flow(prop, assumptions, monthly_rent)

    purchase = prop.purchase_price
    down = purchase * assumptions.down_payment_pct
    closing = purchase * assumptions.closing_costs_pct
    initial_cash = down + closing
    loan = purchase - down

    annual_debt_service = cash_flow.mortgage_pi * 12
    annual_opex_ex_debt = (
        (cash_flow.property_taxes + cash_flow.insurance + cash_flow.maintenance_reserve
         + cash_flow.capex_reserve + cash_flow.management_fees + cash_flow.hoa) * 12
    )
    noi = cash_flow.effective_rental_income * 12 - annual_opex_ex_debt
    annual_cf = cash_flow.monthly_cash_flow * 12

    cap_rate = noi / purchase if purchase > 0 else 0.0
    coc = annual_cf / initial_cash if initial_cash > 0 else 0.0
    dscr = noi / annual_debt_service if annual_debt_service > 0 else 0.0
    grm = purchase / (monthly_rent * 12) if monthly_rent > 0 else 0.0
    one_pct = monthly_rent / purchase if purchase > 0 else 0.0

    # Break-even occupancy: costs at 100% occupancy / gross rent
    fixed_at_full_occ = (
        cash_flow.mortgage_pi + cash_flow.property_taxes + cash_flow.insurance
        + cash_flow.hoa + (monthly_rent * (assumptions.maintenance_pct + assumptions.capex_pct + assumptions.management_pct))
    )
    break_even = fixed_at_full_occ / monthly_rent if monthly_rent > 0 else 1.0

    paydown = principal_paydown_over_years(loan, assumptions.interest_rate, assumptions.loan_term_years, 5)
    proj = calculate_5yr_projection(prop, assumptions, monthly_rent, initial_cash, loan, cash_flow)

    return InvestmentMetrics(
        noi_annual=noi,
        cap_rate=cap_rate,
        cash_on_cash=coc,
        dscr=dscr,
        grm=grm,
        one_pct_rule=one_pct,
        break_even_occupancy=break_even,
        initial_cash_required=initial_cash,
        down_payment=down,
        closing_costs=closing,
        loan_amount=loan,
        ltv=loan / purchase if purchase > 0 else 0.0,
        projected_principal_paydown_5yr=paydown,
        projected_equity_gain_5yr=proj["equity_gain"],
        projected_total_equity_5yr=proj["total_equity"],
        irr_5yr=proj["irr"],
        equity_multiple=proj["equity_multiple"],
    )
