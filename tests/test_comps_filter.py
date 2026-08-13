"""Tests for rental comp filtering."""

import pytest

from underwriter.comps.filter import filter_comps, haversine_miles, select_best_comps
from underwriter.models.property import PropertyDetails
from underwriter.models.results import RentalComp, RentScenarios


def _comp(**kwargs) -> RentalComp:
    defaults = dict(
        label="C1",
        address="456 Oak",
        distance_miles=0.2,
        beds=3,
        baths=2.0,
        sqft=1550,
        rent_per_unit=5000,
        num_units=1,
        monthly_rent=5000,
    )
    defaults.update(kwargs)
    return RentalComp(**defaults)


@pytest.fixture
def subject() -> PropertyDetails:
    return PropertyDetails(
        address="123 Main St",
        city="Test City",
        state="NJ",
        zip_code="07302",
        num_units=1,
        beds=3,
        baths=2.0,
        sqft=1600,
        latitude=40.7128,
        longitude=-74.0060,
    )


@pytest.fixture
def duplex_subject() -> PropertyDetails:
    return PropertyDetails(
        address="123 Main St",
        city="Test City",
        state="NJ",
        zip_code="07302",
        num_units=2,
        beds=4,
        baths=2.0,
        sqft=2400,
        latitude=40.7128,
        longitude=-74.0060,
        property_type="multi_family",
    )


def test_haversine_same_point():
    assert haversine_miles(40.7128, -74.0060, 40.7128, -74.0060) == 0.0


def test_haversine_known_distance():
    dist = haversine_miles(40.7128, -74.0060, 40.7357, -74.1724)
    assert 8 < dist < 15


def test_filter_comps_beds(subject):
    comps = [
        _comp(label="C1", address="456 Oak", beds=3),
        _comp(label="C2", address="789 Pine", beds=2),
        _comp(label="C3", address="123 Main St", beds=3),
    ]
    filtered = filter_comps(comps, subject)
    assert len(filtered) == 1
    assert filtered[0].label == "C1"


def test_subject_missing_sqft_keeps_comps(duplex_subject):
    """When subject has no sqft, comps should still match on beds/baths."""
    subject = duplex_subject.model_copy(update={"sqft": 0})
    comps = [
        _comp(label="C1", address="456 Oak", beds=2, baths=1.0, sqft=0, rent_per_unit=2000),
        _comp(label="C2", address="789 Pine", beds=2, baths=1.0, sqft=1100, rent_per_unit=2100),
        _comp(label="C3", address="999 Elm", beds=2, baths=1.0, sqft=0, rent_per_unit=2050),
    ]
    filtered = filter_comps(comps, subject, match_sqft=False)
    assert len(filtered) == 3
    assert all(c.monthly_rent == c.rent_per_unit * 2 for c in filtered)


def test_comp_missing_sqft_kept_when_subject_has_sqft(duplex_subject):
    """Unknown comp sqft is not a rejection when subject sqft is known."""
    comps = [
        _comp(label="C1", address="456 Oak", beds=2, baths=1.0, sqft=0, rent_per_unit=2000),
        _comp(label="C2", address="789 Pine", beds=2, baths=1.0, sqft=1200, rent_per_unit=2100),
    ]
    filtered = filter_comps(comps, duplex_subject)
    assert len(filtered) == 2
    # Prefer known-sqft comps first when subject has sqft
    assert filtered[0].sqft > 0


def test_select_best_comps_without_subject_sqft(duplex_subject):
    subject = duplex_subject.model_copy(update={"sqft": 0})
    comps = [
        _comp(label="C1", address="456 Oak", distance_miles=0.3, beds=2, baths=1.0, sqft=0, rent_per_unit=2000),
        _comp(label="C2", address="789 Pine", distance_miles=0.4, beds=2, baths=1.0, sqft=0, rent_per_unit=2100),
        _comp(label="C3", address="999 Elm", distance_miles=0.5, beds=2, baths=1.0, sqft=0, rent_per_unit=2050),
    ]
    filtered, max_dist, relaxed = select_best_comps(comps, subject, min_comps=3)
    assert len(filtered) >= 3
    assert max_dist <= 0.5


def test_multifamily_scales_total_rent(duplex_subject):
    comps = [_comp(beds=2, baths=1.0, sqft=1200, rent_per_unit=2000, monthly_rent=2000)]
    filtered = filter_comps(comps, duplex_subject)
    assert len(filtered) == 1
    assert filtered[0].monthly_rent == 4000
    assert filtered[0].rent_per_unit == 2000


def test_filter_keeps_unknown_beds_when_not_required(subject):
    comps = [_comp(beds=0)]
    filtered = filter_comps(comps, subject, require_known_beds=False)
    assert len(filtered) == 1


def test_rent_scenarios_per_unit():
    scenarios = RentScenarios.from_rents([2000, 2100, 2200], num_units=2, per_unit=True)
    assert scenarios.expected_per_unit == 2100
    assert scenarios.expected == 4200


def test_select_best_comps_widens(duplex_subject):
    comps = [
        _comp(label="C1", address="456 Oak", distance_miles=0.7, beds=2, baths=1.0, sqft=1200, rent_per_unit=2000),
        _comp(label="C2", address="789 Pine", distance_miles=0.8, beds=2, baths=1.0, sqft=1180, rent_per_unit=2100),
        _comp(label="C3", address="999 Elm", distance_miles=1.5, beds=2, baths=1.0, sqft=1200, rent_per_unit=2050),
    ]
    filtered, max_dist, relaxed = select_best_comps(comps, duplex_subject, min_comps=3)
    assert len(filtered) >= 3
    assert all(c.monthly_rent == c.rent_per_unit * 2 for c in filtered)

