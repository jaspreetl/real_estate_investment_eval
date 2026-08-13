"""Tests for multi-family helpers."""

from underwriter.utils.multifamily import enrich_multifamily, infer_num_units, is_multifamily_property
from underwriter.models.property import PropertyDetails


def test_infer_fourplex():
    assert infer_num_units("4-unit fourplex investment", "") == 4


def test_enrich_from_description():
    prop = PropertyDetails(
        address="1 Main",
        description="Well maintained duplex, both units renovated",
        property_type="single_family",
        num_units=2,
    )
    enriched = enrich_multifamily(prop)
    assert enriched.num_units == 2
    assert enriched.property_type == "multi_family"


def test_is_multifamily_by_units():
    assert is_multifamily_property("single_family", 2) is True
