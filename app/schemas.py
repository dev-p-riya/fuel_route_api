"""Request and response schemas.

Validation lives here so invalid input fails fast with a clear 422
before any calculation runs. All quantities must be positive (fuel
already in the tank may be zero), and you cannot start with more
fuel than the tank holds.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator


class EstimateRequest(BaseModel):
    """Inputs for a single trip estimate."""

    distance_km: float = Field(..., gt=0, description="Trip distance in kilometres.")
    mileage_kmpl: float = Field(
        ..., gt=0, description="Vehicle mileage in kilometres per litre."
    )
    fuel_price: float = Field(
        ..., gt=0, description="Fuel price per litre, in your local currency."
    )
    tank_capacity_l: float = Field(
        ..., gt=0, description="Fuel tank capacity in litres."
    )
    current_fuel_l: float = Field(
        default=0.0,
        ge=0,
        description="Fuel already in the tank in litres. Defaults to 0.",
    )

    @model_validator(mode="after")
    def current_fuel_fits_in_tank(self) -> "EstimateRequest":
        if self.current_fuel_l > self.tank_capacity_l:
            raise ValueError(
                "current_fuel_l cannot be greater than tank_capacity_l"
            )
        return self


class EstimateResponse(BaseModel):
    distance_km: float
    mileage_kmpl: float
    fuel_price: float
    tank_capacity_l: float
    current_fuel_l: float
    fuel_needed_l: float
    fuel_to_buy_l: float
    estimated_trip_fuel_cost: float
    fuel_to_buy_cost: float
    range_on_current_fuel_km: float
    range_on_full_tank_km: float
    refuel_stops: int
    can_complete_without_refuel: bool
    fuel_remaining_on_arrival_l: float


class CompareOption(BaseModel):
    """One vehicle / fuel option to compare for the same trip."""

    name: str = Field(..., min_length=1, max_length=80)
    mileage_kmpl: float = Field(..., gt=0)
    fuel_price: float = Field(..., gt=0)
    tank_capacity_l: float | None = Field(default=None, gt=0)
    current_fuel_l: float = Field(default=0.0, ge=0)

    @model_validator(mode="after")
    def current_fuel_fits_in_tank(self) -> "CompareOption":
        if (
            self.tank_capacity_l is not None
            and self.current_fuel_l > self.tank_capacity_l
        ):
            raise ValueError(
                "current_fuel_l cannot be greater than tank_capacity_l"
            )
        return self


class CompareRequest(BaseModel):
    distance_km: float = Field(..., gt=0)
    options: list[CompareOption] = Field(..., min_length=2, max_length=10)


class CompareResult(BaseModel):
    rank: int
    name: str
    mileage_kmpl: float
    fuel_price: float
    fuel_needed_l: float
    fuel_to_buy_l: float
    estimated_trip_fuel_cost: float
    fuel_to_buy_cost: float
    range_on_full_tank_km: float | None
    refuel_stops: int | None


class CompareResponse(BaseModel):
    distance_km: float
    cheapest_option: str
    savings_vs_most_expensive: float
    results: list[CompareResult]
