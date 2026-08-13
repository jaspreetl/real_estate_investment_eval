"""Tests for rental comp parsing."""

from types import SimpleNamespace

from underwriter.comps.fetcher import _listing_rent_options, _property_to_comps
from underwriter.models.property import PropertyDetails
from underwriter.utils.multifamily import infer_num_units


def _subject() -> PropertyDetails:
    return PropertyDetails(
        address="123 Main St",
        city="Jersey City",
        state="NJ",
        zip_code="07302",
        num_units=2,
        beds=4,
        baths=2.0,
        sqft=2400,
        latitude=40.7178,
        longitude=-74.0431,
        property_type="multi_family",
    )


def test_infer_duplex():
    assert infer_num_units("Charming duplex with two units", "") == 2


def test_infer_triplex():
    assert infer_num_units("Updated triplex near downtown", "") == 3


def test_list_price_direct():
    prop = SimpleNamespace(
        list_price=5500,
        list_price_min=None,
        list_price_max=None,
        units=None,
        description=SimpleNamespace(beds=2, baths_full=1, baths_half=0, sqft=1200),
    )
    options = _listing_rent_options(prop, _subject())
    assert len(options) == 1
    assert options[0][0] == 5500


def test_property_to_comps_scales_for_duplex():
    prop = SimpleNamespace(
        list_price=2100,
        list_price_min=None,
        list_price_max=None,
        units=None,
        latitude=40.718,
        longitude=-74.044,
        address=SimpleNamespace(formatted_address="456 Oak St, Jersey City, NJ"),
        description=SimpleNamespace(beds=2, baths_full=1, baths_half=0, sqft=1200),
    )
    comps = _property_to_comps(prop, _subject())
    assert len(comps) == 1
    assert comps[0].rent_per_unit == 2100
    assert comps[0].monthly_rent == 4200
