"""End-to-end smoke test for the underwriting pipeline."""

from __future__ import annotations

import json
import time
from pathlib import Path

from underwriter.comps.filter import filter_comps
from underwriter.finance import run_scenario, run_scenario_matrix
from underwriter.finance.negotiation import calculate_negotiation
from underwriter.models.assumptions import AssumptionSet
from underwriter.models.property import PropertyDetails
from underwriter.models.results import RentalComp, RentScenarios
from underwriter.scoring.deal_score import calculate_deal_score
from underwriter.scrapers.router import detect_site, is_valid_listing_url
from underwriter.storage.db import init_db, list_analyses, save_analysis

FIXTURE = Path(__file__).parent / "fixtures" / "sample_property.json"


def test_url_detection():
    assert detect_site("https://www.zillow.com/homedetails/123/456_zpid/").value == "zillow"
    assert detect_site("https://www.redfin.com/NJ/Jersey-City/home/123").value == "redfin"
    assert detect_site("https://www.realtor.com/realestateandhomes-detail/123").value == "realtor"
    assert is_valid_listing_url("https://www.zillow.com/homedetails/123/456_zpid/")


def test_full_pipeline():
    data = json.loads(FIXTURE.read_text())
    prop = PropertyDetails(**data).model_copy(
        update={"num_units": 2, "beds": 4, "sqft": 2400, "property_type": "multi_family"}
    )

    comps = [
        RentalComp(label="Comp 1", address="200 Oak St", distance_miles=0.2, beds=2, baths=1, sqft=1200, rent_per_unit=2650, num_units=2, monthly_rent=5300),
        RentalComp(label="Comp 2", address="300 Pine Ave", distance_miles=0.4, beds=2, baths=1, sqft=1200, rent_per_unit=2775, num_units=2, monthly_rent=5550),
        RentalComp(label="Comp 3", address="400 Elm Dr", distance_miles=0.3, beds=2, baths=1, sqft=1200, rent_per_unit=2575, num_units=2, monthly_rent=5150),
    ]
    filtered = filter_comps(comps, prop)
    assert len(filtered) == 3

    rents_list = [c.monthly_rent for c in filtered]
    scenarios = RentScenarios.from_rents(rents_list, num_units=prop.num_units, per_unit=False)
    assert scenarios.expected > 0

    rents = {
        "Conservative": scenarios.conservative,
        "Expected": scenarios.expected,
        "Aggressive": scenarios.aggressive,
    }
    assumption_sets = AssumptionSet.default_sets()
    results = run_scenario_matrix(prop, assumption_sets, rents)
    assert len(results) == 3

    primary = next(r for r in results if r.rent_scenario == "Expected")
    deal = calculate_deal_score(
        primary.metrics,
        primary.cash_flow.monthly_cash_flow,
        primary.cash_flow.gross_rental_income,
        scenarios.comp_count,
        prop,
        assumption_sets[0],
    )
    assert 0 <= deal.score <= 100

    neg = calculate_negotiation(prop, assumption_sets[0], rents["Expected"])
    assert neg.current_price == prop.purchase_price

    init_db()
    aid = save_analysis(
        property_json=prop.model_dump(),
        assumptions_json=[a.model_dump() for a in assumption_sets],
        comps_json=[c.model_dump() for c in filtered],
        results_json=[r.model_dump() for r in results],
        deal_score=deal.score,
    )
    assert aid > 0
    history = list_analyses()
    assert any(h["id"] == aid for h in history)


def test_pipeline_speed():
    """Verify pipeline completes in under 30 seconds."""
    data = json.loads(FIXTURE.read_text())
    prop = PropertyDetails(**data)
    assumption_sets = AssumptionSet.default_sets()
    rents = {"Conservative": 5100, "Expected": 5350, "Aggressive": 5600}

    start = time.time()
    results = run_scenario_matrix(prop, assumption_sets, rents)
    for r in results:
        calculate_deal_score(
            r.metrics, r.cash_flow.monthly_cash_flow,
            r.cash_flow.gross_rental_income, 3, prop, assumption_sets[0],
        )
    elapsed = time.time() - start
    assert elapsed < 30, f"Pipeline took {elapsed:.1f}s"
    print(f"Pipeline completed in {elapsed:.2f}s")


if __name__ == "__main__":
    test_url_detection()
    print("✓ URL detection")
    test_full_pipeline()
    print("✓ Full pipeline")
    test_pipeline_speed()
    print("✓ Speed check")
    print("\nAll smoke tests passed.")
