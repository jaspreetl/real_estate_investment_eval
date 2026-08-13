"""CLI prompts and user input."""

from __future__ import annotations

import questionary
from questionary import Style

from underwriter.models.assumptions import AssumptionSet
from underwriter.models.property import PropertyDetails

CUSTOM_STYLE = Style([
    ("qmark", "fg:cyan bold"),
    ("question", "bold"),
    ("answer", "fg:cyan bold"),
])


def prompt_url() -> str:
    return questionary.text(
        "Paste Zillow/Redfin/Realtor.com URL:",
        style=CUSTOM_STYLE,
    ).ask() or ""


def prompt_yes_no(message: str, default: bool = False) -> bool:
    return questionary.confirm(message, default=default, style=CUSTOM_STYLE).ask() or False


def _parse_optional_int(raw: str, default: int = 0) -> int:
    """Parse an optional integer; blank / 'unknown' / 'n/a' → default."""
    cleaned = raw.strip().lower()
    if not cleaned or cleaned in {"unknown", "n/a", "na", "-", "none"}:
        return default
    return int(cleaned.replace(",", ""))


def prompt_manual_property() -> PropertyDetails:
    """Manual property entry fallback."""
    print("\nEnter multi-family property details:\n")
    address = input("Address: ").strip()
    city = input("City: ").strip()
    state = input("State: ").strip()
    zip_code = input("ZIP: ").strip()
    price = float(input("Purchase price ($): ").strip() or "0")
    num_units = int(input("Number of units (e.g. 2 for duplex): ").strip() or "2")
    beds = int(input("Total beds (all units): ").strip() or "0")
    baths = float(input("Total baths (all units): ").strip() or "0")
    sqft_raw = input("Total sq ft (all units, blank if unknown): ").strip()
    sqft = _parse_optional_int(sqft_raw, 0)
    taxes = float(input("Annual property taxes ($): ").strip() or "0")
    hoa = float(input("Monthly HOA ($, 0 if none): ").strip() or "0")
    year = input("Year built (optional): ").strip()
    return PropertyDetails(
        address=address,
        city=city,
        state=state,
        zip_code=zip_code,
        purchase_price=price,
        num_units=num_units,
        beds=beds,
        baths=baths,
        sqft=sqft,
        annual_taxes=taxes,
        hoa_monthly=hoa,
        year_built=int(year) if year else None,
        property_type="multi_family",
    )


def edit_property(prop: PropertyDetails) -> PropertyDetails:
    """Allow user to edit property fields."""
    fields = [
        ("address", "Address", str),
        ("city", "City", str),
        ("state", "State", str),
        ("zip_code", "ZIP", str),
        ("purchase_price", "Purchase price ($)", float),
        ("num_units", "Number of units", int),
        ("beds", "Total beds (all units)", int),
        ("baths", "Total baths (all units)", float),
        ("sqft", "Total sq ft (all units, blank=unknown)", lambda x: _parse_optional_int(x, 0)),
        ("annual_taxes", "Annual taxes ($)", float),
        ("hoa_monthly", "Monthly HOA ($)", float),
        ("year_built", "Year built", lambda x: int(x) if x else None),
    ]
    data = prop.model_dump()
    for key, label, cast in fields:
        current = data.get(key, "")
        display = "unknown" if key == "sqft" and not current else current
        val = input(f"{label} [{display}]: ").strip()
        if val:
            data[key] = cast(val)
        elif key == "sqft" and val == "":
            # Keep existing unless user typed something; blank keeps current
            pass
    return PropertyDetails(**data)


def prompt_optional_sqft(prop: PropertyDetails) -> PropertyDetails:
    """If sq ft is missing, optionally collect it or continue without."""
    if prop.has_sqft:
        return prop
    print("\nSquare footage is not available on this listing.")
    print("Comps can still be matched by beds/baths/distance.")
    raw = input("Enter total sq ft if known (or press Enter to continue without): ").strip()
    if not raw:
        return prop
    sqft = _parse_optional_int(raw, 0)
    if sqft > 0:
        return prop.model_copy(update={"sqft": sqft})
    return prop


def edit_assumptions(assumptions: AssumptionSet) -> AssumptionSet:
    """Allow user to edit assumption fields."""
    fields = [
        ("down_payment_pct", "Down payment % (e.g. 20 for 20%)", lambda x: float(x) / 100),
        ("interest_rate", "Interest rate % (e.g. 6.5)", lambda x: float(x) / 100),
        ("loan_term_years", "Loan term (years)", int),
        ("closing_costs_pct", "Closing costs % (e.g. 3)", lambda x: float(x) / 100),
        ("vacancy_pct", "Vacancy % (e.g. 5)", lambda x: float(x) / 100),
        ("maintenance_pct", "Maintenance % (e.g. 5)", lambda x: float(x) / 100),
        ("capex_pct", "CapEx % (e.g. 5)", lambda x: float(x) / 100),
        ("management_pct", "Management % (e.g. 8)", lambda x: float(x) / 100),
        ("target_coc_return", "Target CoC % (e.g. 8)", lambda x: float(x) / 100),
        ("target_cap_rate", "Target cap rate % (e.g. 8)", lambda x: float(x) / 100),
    ]
    data = assumptions.model_dump()
    print(f"\nEditing: {assumptions.name}\n")
    for key, label, cast in fields:
        current = data.get(key, 0)
        display = current * 100 if "pct" in key or "rate" in key and key != "loan_term_years" else current
        val = input(f"{label} [{display}]: ").strip()
        if val:
            data[key] = cast(val)
    return AssumptionSet(**data)


def select_scenario(results: list) -> int:
    """Let user pick a scenario for detailed view."""
    choices = [
        f"{r.rent_scenario} × {r.assumption_name}"
        for r in results
    ]
    choice = questionary.select(
        "Select scenario for detailed view:",
        choices=choices,
        style=CUSTOM_STYLE,
    ).ask()
    if choice:
        return choices.index(choice)
    return 0
