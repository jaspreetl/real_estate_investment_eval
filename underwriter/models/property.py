"""Property data models."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from underwriter.utils.multifamily import infer_num_units


class PropertyDetails(BaseModel):
    """Normalized property details from any listing source."""

    address: str = ""
    city: str = ""
    state: str = ""
    zip_code: str = ""
    purchase_price: float = 0.0
    num_units: int = Field(default=2, ge=1, description="Number of rentable units")
    beds: int = 0
    baths: float = 0.0
    sqft: int = 0
    property_type: str = "multi_family"
    year_built: int | None = None
    annual_taxes: float = 0.0
    hoa_monthly: float = 0.0
    lot_sqft: int | None = None
    description: str = ""
    zestimate: float | None = None
    latitude: float | None = None
    longitude: float | None = None
    source_url: str = ""
    insurance_annual_pct: float = Field(default=0.0035, description="Annual insurance as fraction of value")
    appreciation_rate: float = Field(default=0.03, description="Annual appreciation for projections")

    @model_validator(mode="after")
    def _apply_multifamily_defaults(self) -> PropertyDetails:
        """Infer unit count from listing description when mentioned explicitly."""
        if self.description:
            inferred = infer_num_units(self.description, "")
            if inferred and inferred > self.num_units:
                self.num_units = inferred
        return self

    @property
    def full_address(self) -> str:
        parts = [self.address, self.city, self.state, self.zip_code]
        return ", ".join(p for p in parts if p)

    @property
    def insurance_annual(self) -> float:
        return self.purchase_price * self.insurance_annual_pct

    @property
    def is_multifamily(self) -> bool:
        return self.num_units >= 2

    @property
    def beds_per_unit(self) -> float:
        if self.num_units > 0 and self.beds > 0:
            return self.beds / self.num_units
        return float(self.beds)

    @property
    def baths_per_unit(self) -> float:
        if self.num_units > 0 and self.baths > 0:
            return self.baths / self.num_units
        return float(self.baths)

    @property
    def sqft_per_unit(self) -> float:
        if self.num_units > 0 and self.sqft > 0:
            return self.sqft / self.num_units
        return float(self.sqft)

    @property
    def has_sqft(self) -> bool:
        """True when building square footage is known."""
        return self.sqft > 0

    def total_monthly_rent(self, rent_per_unit: float) -> float:
        """Scale per-unit rent to total building rent."""
        return rent_per_unit * self.num_units

    def display_location(self) -> str:
        return f"{self.address} — {self.city}, {self.state}"

    def unit_summary(self) -> str:
        """Short label for unit configuration."""
        if self.is_multifamily:
            sqft_part = (
                f" · ~{self.sqft_per_unit:,.0f} sqft/unit"
                if self.has_sqft
                else " · sqft unknown"
            )
            return (
                f"{self.num_units} units · ~{self.beds_per_unit:.0f} bed / "
                f"~{self.baths_per_unit:.1f} bath per unit{sqft_part}"
            )
        if self.has_sqft:
            return f"{self.beds} bed / {self.baths} bath · {self.sqft:,} sqft"
        return f"{self.beds} bed / {self.baths} bath · sqft unknown"
