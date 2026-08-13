"""Rich terminal rendering."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from underwriter.models.property import PropertyDetails
from underwriter.models.results import (
    CashFlowBreakdown,
    DealScoreResult,
    InvestmentMetrics,
    NegotiationResult,
    RentalComp,
    RentScenarios,
    ScenarioResult,
)

console = Console()


def render_property(prop: PropertyDetails) -> None:
    table = Table(title="Property Details", show_header=False, box=None)
    table.add_column("Field", style="dim")
    table.add_column("Value")
    rows = [
        ("Address", prop.display_location()),
        ("Purchase price", f"${prop.purchase_price:,.0f}"),
        ("Units", str(prop.num_units)),
        ("Beds / Baths (total)", f"{prop.beds} / {prop.baths}"),
        ("Per unit", prop.unit_summary() if prop.is_multifamily else "—"),
        ("Sq ft (total)", f"{prop.sqft:,}" if prop.has_sqft else "unknown"),
        ("Property type", prop.property_type.replace("_", " ").title()),
        ("Year built", str(prop.year_built or "—")),
        ("Annual taxes", f"${prop.annual_taxes:,.0f}"),
        ("HOA (monthly)", f"${prop.hoa_monthly:,.0f}"),
        ("Lot size", f"{prop.lot_sqft:,} sq ft" if prop.lot_sqft else "—"),
        ("Zestimate", f"${prop.zestimate:,.0f}" if prop.zestimate else "—"),
    ]
    for field, val in rows:
        table.add_row(field, val)
    console.print(table)
    if not prop.has_sqft:
        console.print(
            "[yellow]Sq ft unknown[/yellow] — rental comps will match on beds/baths/distance only."
        )
    if prop.description:
        console.print(Panel(prop.description[:500], title="Description", border_style="dim"))


def render_comps(
    comps: list[RentalComp],
    scenarios: RentScenarios,
    widened: bool,
    note: str = "",
    num_units: int = 2,
) -> None:
    if note:
        console.print(f"[yellow]{note}[/yellow]")
    elif widened:
        console.print("[yellow]Warning: search was widened to find enough comps[/yellow]")

    if not comps:
        console.print("[red]No rental comparables found.[/red]")
        console.print("[dim]Tip: verify unit count, beds/sqft per unit, or enter rent manually.[/dim]")
        return

    table = Table(title="Rental Comparables (Multi-Family — Per Unit)")
    table.add_column("Rental Comp")
    table.add_column("Distance")
    table.add_column("Beds")
    table.add_column("Baths")
    table.add_column("Sq Ft")
    table.add_column("Rent/Unit", justify="right")
    table.add_column(f"Total ({num_units}u)", justify="right")

    for comp in comps:
        table.add_row(
            comp.label,
            f"{comp.distance_miles:.1f} mi",
            str(comp.beds),
            str(comp.baths),
            f"{comp.sqft:,}" if comp.sqft else "—",
            f"${comp.rent_per_unit:,.0f}",
            f"${comp.monthly_rent:,.0f}",
        )
    console.print(table)

    console.print()
    console.print(
        f"[bold]Estimated Market Rent[/bold] "
        f"(based on {scenarios.comp_count} per-unit comps × {num_units} units)"
    )
    console.print(
        f"  Conservative: [cyan]${scenarios.conservative_per_unit:,.0f}[/cyan]/unit → "
        f"[cyan]${scenarios.conservative:,.0f}[/cyan]/mo total"
    )
    console.print(
        f"  Expected:     [green]${scenarios.expected_per_unit:,.0f}[/green]/unit → "
        f"[green]${scenarios.expected:,.0f}[/green]/mo total"
    )
    console.print(
        f"  Aggressive:   [yellow]${scenarios.aggressive_per_unit:,.0f}[/yellow]/unit → "
        f"[yellow]${scenarios.aggressive:,.0f}[/yellow]/mo total"
    )


def render_scenario_matrix(results: list[ScenarioResult]) -> None:
    table = Table(title="Scenario Summary (Primary Assumptions — 3% Down)")
    table.add_column("Rent Scenario")
    table.add_column("Monthly CF", justify="right")
    table.add_column("Cap Rate", justify="right")
    table.add_column("CoC", justify="right")
    table.add_column("Score", justify="right")

    for r in results:
        cf = r.cash_flow.monthly_cash_flow
        cf_style = "green" if cf >= 0 else "red"
        score = r.deal_score.score if r.deal_score else "—"
        table.add_row(
            r.rent_scenario.title(),
            Text(f"${cf:,.0f}", style=cf_style),
            f"{r.metrics.cap_rate:.2%}",
            f"{r.metrics.cash_on_cash:.1%}",
            str(score),
        )
    console.print(table)


def render_cash_flow(
    prop: PropertyDetails,
    rent: float,
    rent_label: str,
    cf: CashFlowBreakdown,
) -> None:
    console.print(Rule(f"Monthly Cash Flow — {rent_label}"))
    console.print(f"[bold]{prop.display_location()}[/bold]\n")
    console.print(f"Purchase price:              ${prop.purchase_price:,.0f}")
    if prop.is_multifamily:
        per_unit = rent / prop.num_units if prop.num_units else rent
        console.print(
            f"Estimated market rent:       ${rent:,.0f}/mo total "
            f"(${per_unit:,.0f}/unit × {prop.num_units} units — {rent_label})"
        )
    else:
        console.print(f"Estimated market rent:       ${rent:,.0f}/mo ({rent_label})")
    console.print()

    console.print("[bold]Monthly Income:[/bold]")
    if prop.is_multifamily:
        console.print(f"  Gross rental income ({prop.num_units} units): ${cf.gross_rental_income:,.0f}")
    else:
        console.print(f"  Gross rental income:         ${cf.gross_rental_income:,.0f}")
    console.print(f"  Vacancy loss:                -${cf.vacancy_loss:,.0f}")
    console.print(f"  Effective rental income:     ${cf.effective_rental_income:,.0f}\n")

    console.print("[bold]Monthly Expenses:[/bold]")
    console.print(f"  Mortgage (P&I):              -${cf.mortgage_pi:,.0f}")
    console.print(f"  Property taxes:              -${cf.property_taxes:,.0f}")
    console.print(f"  Insurance:                   -${cf.insurance:,.0f}")
    console.print(f"  Maintenance reserve:         -${cf.maintenance_reserve:,.0f}")
    console.print(f"  CapEx reserve:               -${cf.capex_reserve:,.0f}")
    console.print(f"  Management fees:             -${cf.management_fees:,.0f}")
    if cf.hoa:
        console.print(f"  HOA:                         -${cf.hoa:,.0f}")
    console.print(f"  Total expenses:              -${cf.total_expenses:,.0f}\n")

    cf_style = "bold green" if cf.monthly_cash_flow >= 0 else "bold red"
    console.print(f"Monthly Cash Flow:           [{cf_style}]${cf.monthly_cash_flow:,.0f}[/{cf_style}]")


def render_metrics(metrics: InvestmentMetrics) -> None:
    console.print(Rule("Investment Metrics"))
    rows = [
        ("NOI (Net Operating Income)", f"${metrics.noi_annual:,.0f}/year"),
        ("Cap Rate", f"{metrics.cap_rate:.2%}"),
        ("Cash-on-Cash Return (Year 1)", f"{metrics.cash_on_cash:.1%}"),
        ("Debt Service Coverage Ratio (DSCR)", f"{metrics.dscr:.2f}"),
        ("Gross Rent Multiplier (GRM)", f"{metrics.grm:.1f}"),
        ("1% Rule", f"{metrics.one_pct_rule:.2%}"),
        ("Break-even Occupancy", f"{metrics.break_even_occupancy:.0%}"),
    ]
    for label, val in rows:
        console.print(f"  {label + ':':<40} {val}")

    console.print(Rule("Financing & Capital"))
    fin_rows = [
        ("Initial cash required", f"${metrics.initial_cash_required:,.0f}"),
        ("  (Down payment + closing costs)", ""),
        ("Loan amount", f"${metrics.loan_amount:,.0f}"),
        ("LTV (Loan-to-Value)", f"{metrics.ltv:.0%}"),
    ]
    for label, val in fin_rows:
        console.print(f"  {label + ':':<40} {val}")

    console.print(Rule("5-Year Projection"))
    proj_rows = [
        ("Projected principal paydown", f"${metrics.projected_principal_paydown_5yr:,.0f}"),
        ("Projected equity gain (appreciation)", f"${metrics.projected_equity_gain_5yr:,.0f}"),
        ("5-year projected total equity", f"${metrics.projected_total_equity_5yr:,.0f}"),
        ("5-year IRR", f"{metrics.irr_5yr:.1%}"),
        ("Equity multiple", f"{metrics.equity_multiple:.2f}×"),
    ]
    for label, val in proj_rows:
        console.print(f"  {label + ':':<40} {val}")


def render_deal_score(deal: DealScoreResult) -> None:
    console.print()
    console.print("═" * 59)
    score_style = "green" if deal.score >= 70 else "yellow" if deal.score >= 55 else "red"
    console.print(f"\nDeal Score: [{score_style}]{deal.score} / 100[/{score_style}] — [bold]{deal.label}[/bold]\n")
    console.print("═" * 59 + "\n")

    for s in deal.strengths:
        console.print(f"[green]✓[/green] {s}")
    for w in deal.weaknesses:
        console.print(f"[red]✗[/red] {w}")
    for w in deal.warnings:
        console.print(f"[yellow]⚠[/yellow] {w}")

    console.print(f"\n[bold]RECOMMENDATION:[/bold]\n{deal.recommendation}")


def render_negotiation(neg: NegotiationResult) -> None:
    console.print(Rule("Negotiation / Acquisition Tool"))
    console.print("\n[bold]Current scenario:[/bold]")
    console.print(f"  At asking price of ${neg.current_price:,.0f}:")
    console.print(f"  → Cash-on-Cash return: {neg.current_coc:.1%}")
    console.print(f"  → Cap rate: {neg.current_cap_rate:.2%}\n")

    console.print("[bold]Price target for your goals:[/bold]")
    if neg.max_price_for_coc:
        console.print(f"\n  To achieve your target {neg.target_coc:.0%} Cash-on-Cash return:")
        console.print(f"  → Maximum purchase price: ${neg.max_price_for_coc:,.0f}")
        console.print(f"  → Price reduction needed: ${neg.coc_reduction_needed:,.0f} ({neg.coc_reduction_pct:.1f}%)")

    if neg.max_price_for_cap:
        console.print(f"\n  To achieve your target {neg.target_cap_rate:.0%} Cap Rate:")
        console.print(f"  → Maximum purchase price: ${neg.max_price_for_cap:,.0f}")
        console.print(f"  → Price reduction needed: ${neg.cap_reduction_needed:,.0f} ({neg.cap_reduction_pct:.1f}%)")


def render_sensitivity(base: ScenarioResult, variants: list[tuple[str, ScenarioResult]]) -> None:
    table = Table(title="Sensitivity Analysis")
    table.add_column("Variant")
    table.add_column("Monthly CF", justify="right")
    table.add_column("Cap Rate", justify="right")
    table.add_column("CoC", justify="right")

    table.add_row(
        "Base case",
        f"${base.cash_flow.monthly_cash_flow:,.0f}",
        f"{base.metrics.cap_rate:.2%}",
        f"{base.metrics.cash_on_cash:.1%}",
    )
    for name, r in variants:
        table.add_row(
            name,
            f"${r.cash_flow.monthly_cash_flow:,.0f}",
            f"{r.metrics.cap_rate:.2%}",
            f"{r.metrics.cash_on_cash:.1%}",
        )
    console.print(table)


def render_history(analyses: list[dict]) -> None:
    if not analyses:
        console.print("[dim]No saved analyses.[/dim]")
        return
    table = Table(title="Saved Analyses")
    table.add_column("ID")
    table.add_column("Date")
    table.add_column("Address")
    table.add_column("Score")
    for a in analyses:
        table.add_row(
            str(a["id"]),
            a["timestamp"][:19],
            a.get("address") or "—",
            str(a.get("deal_score") or "—"),
        )
    console.print(table)
