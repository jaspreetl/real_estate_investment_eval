"""Main CLI application."""

from __future__ import annotations

import sys

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from underwriter.cli import prompts, render
from underwriter.comps.fetcher import fetch_rental_comps
from underwriter.finance import run_scenario, run_scenario_matrix
from underwriter.finance.negotiation import calculate_negotiation
from underwriter.models.assumptions import AssumptionSet
from underwriter.models.property import PropertyDetails
from underwriter.models.results import RentScenarios
from underwriter.scoring.deal_score import calculate_deal_score
from underwriter.scrapers.base import ScrapeError
from underwriter.scrapers.router import is_valid_listing_url, scrape_listing
from underwriter.storage.db import list_analyses, save_analysis

console = Console()


def _fetch_property(url: str) -> PropertyDetails:
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        progress.add_task("Extracting property details...", total=None)
        return scrape_listing(url)


def _fetch_comps(prop: PropertyDetails):
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        progress.add_task("Fetching rental comparables...", total=None)
        return fetch_rental_comps(prop)


def run_analysis() -> None:
    """Run the full interactive analysis workflow."""
    console.print("\n[bold cyan]Real Estate Investment Underwriter[/bold cyan]\n")

    url = prompts.prompt_url().strip()
    if not url:
        console.print("[red]No URL provided.[/red]")
        return

    prop: PropertyDetails
    if is_valid_listing_url(url):
        try:
            prop = _fetch_property(url)
        except ScrapeError as e:
            console.print(f"[yellow]Scraping failed: {e}[/yellow]")
            console.print("Falling back to manual entry...")
            prop = prompts.prompt_manual_property()
    else:
        console.print("[yellow]Unrecognized URL format. Enter details manually.[/yellow]")
        prop = prompts.prompt_manual_property()

    render.render_property(prop)

    if prop.num_units < 2:
        console.print("[yellow]Tip: Set number of units ≥ 2 for multi-family analysis.[/yellow]")

    if not prop.has_sqft:
        prop = prompts.prompt_optional_sqft(prop)
        if prop.has_sqft:
            render.render_property(prop)

    if prompts.prompt_yes_no("Edit any field?", default=False):
        prop = prompts.edit_property(prop)
        render.render_property(prop)

    comps, scenarios, widened, comp_note = _fetch_comps(prop)
    render.render_comps(comps, scenarios, widened, comp_note, num_units=prop.num_units)

    assumption_sets = AssumptionSet.default_sets()
    assumptions = assumption_sets[0]
    rents = {
        "Conservative": scenarios.conservative,
        "Expected": scenarios.expected,
        "Aggressive": scenarios.aggressive,
    }

    # Use expected rent if no comps found
    if scenarios.comp_count == 0:
        console.print("[yellow]No rental comps found. Enter expected monthly rent manually.[/yellow]")
        if prop.is_multifamily:
            per_unit = float(input("Expected rent per unit ($): ").strip() or "0")
            manual_rent = per_unit * prop.num_units
            console.print(f"  → Total building rent: ${manual_rent:,.0f}/mo ({prop.num_units} units)")
        else:
            manual_rent = float(input("Expected monthly rent ($): ").strip() or "0")
        rents = {"Conservative": manual_rent * 0.95, "Expected": manual_rent, "Aggressive": manual_rent * 1.05}
        scenarios = RentScenarios.from_rents(
            [manual_rent / prop.num_units],
            num_units=prop.num_units,
            per_unit=True,
        )

    results = run_scenario_matrix(prop, assumption_sets, rents)

    # Score each scenario
    for r in results:
        r.deal_score = calculate_deal_score(
            r.metrics,
            r.cash_flow.monthly_cash_flow,
            r.cash_flow.gross_rental_income,
            scenarios.comp_count,
            prop,
            assumptions,
        )

    render.render_scenario_matrix(results)

    # Primary view: Expected rent × primary assumptions (3% down)
    primary_idx = next(
        (i for i, r in enumerate(results) if r.rent_scenario == "Expected"),
        0,
    )
    primary = results[primary_idx]

    render.render_cash_flow(prop, primary.monthly_rent, "Expected scenario", primary.cash_flow)
    render.render_metrics(primary.metrics)

    if primary.deal_score:
        render.render_deal_score(primary.deal_score)

    neg = calculate_negotiation(prop, assumptions, rents["Expected"])
    render.render_negotiation(neg)

    if prompts.prompt_yes_no("Run sensitivity analysis?", default=False):
        _run_sensitivity(prop, assumptions, rents["Expected"])

    if prompts.prompt_yes_no("Adjust assumptions?", default=False):
        assumptions = prompts.edit_assumptions(assumptions)
        assumption_sets = [assumptions]
        console.print("[green]Assumptions updated. Re-run analysis to see changes.[/green]")

    if prompts.prompt_yes_no("View another rent scenario in detail?", default=False):
        idx = prompts.select_scenario(results)
        r = results[idx]
        render.render_cash_flow(prop, r.monthly_rent, r.rent_scenario, r.cash_flow)
        render.render_metrics(r.metrics)
        if r.deal_score:
            render.render_deal_score(r.deal_score)

    if prompts.prompt_yes_no("Save analysis?", default=False):
        aid = save_analysis(
            property_json=prop.model_dump(),
            assumptions_json=[a.model_dump() for a in assumption_sets],
            comps_json=[c.model_dump() for c in comps],
            results_json=[r.model_dump() for r in results],
            deal_score=primary.deal_score.score if primary.deal_score else None,
        )
        console.print(f"[green]Analysis saved (ID: {aid})[/green]")


def _run_sensitivity(prop: PropertyDetails, assumptions: AssumptionSet, base_rent: float) -> None:
    """Run sensitivity analysis varying rent, vacancy, and price."""
    base = run_scenario(prop, assumptions, base_rent, "Expected")
    variants: list[tuple[str, object]] = []

    # Rent ±10%
    for label, factor in [("Rent -10%", 0.9), ("Rent +10%", 1.1)]:
        variants.append((label, run_scenario(prop, assumptions, base_rent * factor, label)))

    # Vacancy ±2%
    for label, delta in [("Vacancy -2%", -0.02), ("Vacancy +2%", 0.02)]:
        adj = assumptions.model_copy(update={"vacancy_pct": max(0, assumptions.vacancy_pct + delta)})
        variants.append((label, run_scenario(prop, adj, base_rent, label)))

    # Price ±5%
    for label, factor in [("Price -5%", 0.95), ("Price +5%", 1.05)]:
        adj_prop = prop.model_copy(update={"purchase_price": prop.purchase_price * factor})
        variants.append((label, run_scenario(adj_prop, assumptions, base_rent, label)))

    render.render_sensitivity(base, variants)  # type: ignore[arg-type]


def show_history() -> None:
    """Show saved analyses."""
    analyses = list_analyses()
    render.render_history(analyses)


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "history":
        show_history()
    else:
        run_analysis()


if __name__ == "__main__":
    main()
