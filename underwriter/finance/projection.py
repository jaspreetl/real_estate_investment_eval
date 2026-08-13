"""5-year projection and IRR calculations."""

from __future__ import annotations

from underwriter.finance.mortgage import remaining_balance
from underwriter.models.assumptions import AssumptionSet
from underwriter.models.property import PropertyDetails
from underwriter.models.results import CashFlowBreakdown


def _npv(rate: float, cash_flows: list[float]) -> float:
    return sum(cf / (1 + rate) ** i for i, cf in enumerate(cash_flows))


def _npv_derivative(rate: float, cash_flows: list[float]) -> float:
    return sum(-i * cf / (1 + rate) ** (i + 1) for i, cf in enumerate(cash_flows) if i > 0)


def calculate_irr(cash_flows: list[float], guess: float = 0.10, max_iter: int = 100) -> float:
    """Calculate IRR using Newton's method."""
    rate = guess
    for _ in range(max_iter):
        npv = _npv(rate, cash_flows)
        deriv = _npv_derivative(rate, cash_flows)
        if abs(deriv) < 1e-10:
            break
        new_rate = rate - npv / deriv
        if abs(new_rate - rate) < 1e-8:
            return new_rate
        rate = new_rate
    return rate


def calculate_5yr_projection(
    prop: PropertyDetails,
    assumptions: AssumptionSet,
    monthly_rent: float,
    initial_cash: float,
    loan: float,
    cash_flow: CashFlowBreakdown,
) -> dict[str, float]:
    """Calculate 5-year equity gain, IRR, and equity multiple."""
    purchase = prop.purchase_price
    annual_cf = cash_flow.monthly_cash_flow * 12
    appreciation = prop.appreciation_rate

    future_value = purchase * (1 + appreciation) ** 5
    equity_gain = future_value - purchase
    remaining_loan = remaining_balance(loan, assumptions.interest_rate, assumptions.loan_term_years, 5)
    paydown = loan - remaining_loan

    total_equity = initial_cash + paydown + equity_gain + (annual_cf * 5)
    exit_equity = future_value - remaining_loan

    cfs = [-initial_cash]
    for year in range(1, 5):
        cfs.append(annual_cf)
    cfs.append(annual_cf + exit_equity - initial_cash + initial_cash)  # year 5: CF + sale proceeds net of initial

    # Simpler: year 5 includes annual CF plus net sale proceeds
    sale_proceeds = exit_equity
    cfs = [-initial_cash] + [annual_cf] * 4 + [annual_cf + sale_proceeds]

    total_distributions = sum(cfs[1:])
    equity_multiple = total_distributions / initial_cash if initial_cash > 0 else 0.0

    try:
        irr = calculate_irr(cfs)
    except (ZeroDivisionError, ValueError):
        irr = 0.0

    return {
        "equity_gain": equity_gain,
        "total_equity": down_payment_equity(initial_cash, paydown, equity_gain, annual_cf),
        "irr": irr,
        "equity_multiple": equity_multiple,
    }


def down_payment_equity(initial_cash: float, paydown: float, appreciation_gain: float, annual_cf: float) -> float:
    """Total projected equity after 5 years."""
    return initial_cash + paydown + appreciation_gain + (annual_cf * 5)
