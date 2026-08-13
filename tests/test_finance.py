"""Tests for financial calculations."""

import pytest

from underwriter.finance.cashflow import calculate_cash_flow
from underwriter.finance.metrics import calculate_metrics
from underwriter.finance.mortgage import monthly_payment, principal_paydown_over_years
from underwriter.finance.negotiation import calculate_negotiation, find_max_price_for_coc
from underwriter.models.assumptions import AssumptionSet
from underwriter.models.property import PropertyDetails


@pytest.fixture
def sample_property() -> PropertyDetails:
    return PropertyDetails(
        address="123 Main St",
        city="Jersey City",
        state="NJ",
        zip_code="07302",
        purchase_price=650_000,
        beds=3,
        baths=2.0,
        sqft=1650,
        annual_taxes=10_920,
        hoa_monthly=0,
    )


@pytest.fixture
def primary_assumptions() -> AssumptionSet:
    return AssumptionSet.primary()


def test_monthly_payment():
    payment = monthly_payment(520_000, 0.065, 30)
    assert 3_200 < payment < 3_400


def test_principal_paydown():
    paydown = principal_paydown_over_years(520_000, 0.065, 30, 5)
    assert 30_000 < paydown < 60_000


def test_cash_flow_structure(sample_property, primary_assumptions):
    cf = calculate_cash_flow(sample_property, primary_assumptions, 5350)
    assert cf.gross_rental_income == 5350
    assert cf.vacancy_loss == pytest.approx(5350 * 0.05)
    assert cf.effective_rental_income == cf.gross_rental_income - cf.vacancy_loss
    assert cf.monthly_cash_flow == cf.effective_rental_income - cf.total_expenses


def test_metrics_cap_rate(sample_property, primary_assumptions):
    cf = calculate_cash_flow(sample_property, primary_assumptions, 5350)
    metrics = calculate_metrics(sample_property, primary_assumptions, 5350, cf)
    assert 0.04 < metrics.cap_rate < 0.10
    assert metrics.loan_amount == pytest.approx(650_000 * 0.97)
    assert metrics.ltv == pytest.approx(0.97)


def test_metrics_dscr(sample_property, primary_assumptions):
    metrics = calculate_metrics(sample_property, primary_assumptions, 5350)
    assert metrics.dscr > 0


def test_one_pct_rule(sample_property, primary_assumptions):
    metrics = calculate_metrics(sample_property, primary_assumptions, 5350)
    expected = 5350 / 650_000
    assert metrics.one_pct_rule == pytest.approx(expected)


def test_negotiation(sample_property, primary_assumptions):
    neg = calculate_negotiation(sample_property, primary_assumptions, 5350)
    assert neg.current_price == 650_000
    assert neg.current_coc != 0
    assert neg.current_cap_rate != 0


def test_find_max_price_for_coc(sample_property, primary_assumptions):
    max_price = find_max_price_for_coc(
        sample_property, primary_assumptions, 5350, 0.08
    )
    if max_price:
        assert max_price < sample_property.purchase_price


def test_primary_is_three_percent_down():
    primary = AssumptionSet.primary()
    assert primary.down_payment_pct == 0.03
    sets = AssumptionSet.default_sets()
    assert len(sets) == 1
    assert sets[0].down_payment_pct == 0.03
