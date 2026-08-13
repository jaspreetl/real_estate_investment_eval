"""Financial engine orchestration."""

from __future__ import annotations

from underwriter.finance.cashflow import calculate_cash_flow
from underwriter.finance.metrics import calculate_metrics
from underwriter.models.assumptions import AssumptionSet
from underwriter.models.property import PropertyDetails
from underwriter.models.results import ScenarioResult


def run_scenario(
    prop: PropertyDetails,
    assumptions: AssumptionSet,
    monthly_rent: float,
    rent_scenario: str,
) -> ScenarioResult:
    """Run full analysis for one rent × assumption combination."""
    cf = calculate_cash_flow(prop, assumptions, monthly_rent)
    metrics = calculate_metrics(prop, assumptions, monthly_rent, cf)
    return ScenarioResult(
        rent_scenario=rent_scenario,
        assumption_name=assumptions.name,
        monthly_rent=monthly_rent,
        cash_flow=cf,
        metrics=metrics,
    )


def run_scenario_matrix(
    prop: PropertyDetails,
    assumption_sets: list[AssumptionSet],
    rents: dict[str, float],
) -> list[ScenarioResult]:
    """Run all rent × assumption combinations."""
    results = []
    for rent_name, rent in rents.items():
        for assumptions in assumption_sets:
            results.append(run_scenario(prop, assumptions, rent, rent_name))
    return results
