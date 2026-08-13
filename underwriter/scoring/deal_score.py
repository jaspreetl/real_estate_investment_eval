"""Deal scoring and recommendations."""

from __future__ import annotations

from underwriter.finance.cashflow import calculate_cash_flow
from underwriter.finance.metrics import calculate_metrics
from underwriter.models.assumptions import AssumptionSet
from underwriter.models.property import PropertyDetails
from underwriter.models.results import DealScoreResult, InvestmentMetrics


def _score_cap_rate(cap_rate: float) -> float:
    if cap_rate >= 0.08:
        return 100
    if cap_rate >= 0.06:
        return 70
    if cap_rate >= 0.04:
        return 40
    return 10


def _score_coc(coc: float) -> float:
    if coc >= 0.10:
        return 100
    if coc >= 0.08:
        return 80
    if coc >= 0.05:
        return 50
    return 20


def _score_dscr(dscr: float) -> float:
    if dscr >= 1.35:
        return 100
    if dscr >= 1.15:
        return 70
    if dscr >= 1.0:
        return 40
    return 0


def _score_cash_flow(monthly_cf: float, gross_rent: float) -> float:
    if monthly_cf >= 500:
        return 100
    if monthly_cf >= 100:
        return 80
    if monthly_cf >= 0:
        return 60
    if monthly_cf >= -200:
        return 30
    return 10


def _score_one_pct(one_pct: float) -> float:
    if one_pct >= 0.01:
        return 100
    if one_pct >= 0.008:
        return 60
    return 20


def _score_comp_confidence(comp_count: int) -> float:
    if comp_count >= 5:
        return 100
    if comp_count >= 3:
        return 70
    return 30


def _label_for_score(score: int) -> str:
    if score >= 85:
        return "EXCELLENT INVESTMENT"
    if score >= 70:
        return "GOOD INVESTMENT"
    if score >= 55:
        return "FAIR INVESTMENT"
    if score >= 40:
        return "MARGINAL INVESTMENT"
    return "PASS"


def find_break_even_rent(
    prop: PropertyDetails,
    assumptions: AssumptionSet,
    low: float = 500,
    high: float = 20000,
) -> float:
    """Binary search for monthly rent where cash flow = 0."""
    for _ in range(50):
        mid = (low + high) / 2
        cf = calculate_cash_flow(prop, assumptions, mid)
        if abs(cf.monthly_cash_flow) < 1:
            return mid
        if cf.monthly_cash_flow > 0:
            high = mid
        else:
            low = mid
    return (low + high) / 2


def calculate_deal_score(
    metrics: InvestmentMetrics,
    monthly_cash_flow: float,
    gross_rent: float,
    comp_count: int,
    prop: PropertyDetails,
    assumptions: AssumptionSet,
) -> DealScoreResult:
    """Calculate weighted deal score and generate recommendation."""
    weights = {
        "cap_rate": 0.25,
        "coc": 0.25,
        "dscr": 0.20,
        "cash_flow": 0.15,
        "one_pct": 0.10,
        "comps": 0.05,
    }

    scores = {
        "cap_rate": _score_cap_rate(metrics.cap_rate),
        "coc": _score_coc(metrics.cash_on_cash),
        "dscr": _score_dscr(metrics.dscr),
        "cash_flow": _score_cash_flow(monthly_cash_flow, gross_rent),
        "one_pct": _score_one_pct(metrics.one_pct_rule),
        "comps": _score_comp_confidence(comp_count),
    }

    total = sum(scores[k] * weights[k] for k in weights)
    score = int(round(total))

    strengths: list[str] = []
    weaknesses: list[str] = []
    warnings: list[str] = []

    if metrics.cap_rate >= 0.06:
        strengths.append(f"Strong cap rate ({metrics.cap_rate:.2%})")
    else:
        weaknesses.append(f"Low cap rate ({metrics.cap_rate:.2%})")

    if monthly_cash_flow >= 0:
        strengths.append(f"Positive cash flow (+${monthly_cash_flow:,.0f}/mo)")
    else:
        weaknesses.append(f"Negative cash flow (${monthly_cash_flow:,.0f}/mo)")

    if metrics.dscr >= 1.25:
        strengths.append(f"Solid DSCR ({metrics.dscr:.2f})")
    elif metrics.dscr >= 1.0:
        warnings.append(f"DSCR is acceptable ({metrics.dscr:.2f}) but sensitive to vacancy")
    else:
        weaknesses.append(f"DSCR below 1.0 ({metrics.dscr:.2f}) — cannot cover debt service")

    if metrics.cash_on_cash >= 0.08:
        strengths.append(f"Strong cash-on-cash ({metrics.cash_on_cash:.1%})")

    if metrics.one_pct_rule >= 0.01:
        strengths.append(f"Passes 1% rule ({metrics.one_pct_rule:.2%})")

    break_even_rent = find_break_even_rent(prop, assumptions)
    if gross_rent > 0 and break_even_rent < gross_rent:
        warnings.append(
            f"Deal becomes cash-flow negative if achievable rent falls below ~${break_even_rent:,.0f}/month"
        )

    if score >= 70:
        rec = "Reasonable investment opportunity."
        if weaknesses:
            rec += " " + weaknesses[0].split("(")[0].strip().lower() + "."
        if warnings:
            rec += " Vulnerable to rental shortfalls."
        rec += " Negotiate purchase price down to improve margin of safety."
    elif score >= 55:
        rec = "Marginal deal. Requires favorable financing or rent upside to work."
    elif score >= 40:
        rec = "Below average returns. Consider passing unless significant price reduction."
    else:
        rec = "Does not meet investment criteria at current price and assumptions."

    return DealScoreResult(
        score=score,
        label=_label_for_score(score),
        strengths=strengths,
        weaknesses=weaknesses,
        warnings=warnings,
        recommendation=rec,
    )
