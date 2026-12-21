"""Pure fuel calculations.

Kept separate from the HTTP layer so the maths can be unit-tested
directly and reused without FastAPI.

Definitions used throughout:
- ``fuel_needed_l``: total fuel the trip burns = distance / mileage.
- ``fuel_to_buy_l``: fuel still to purchase after using what is
  already in the tank = max(0, fuel_needed - current_fuel).
- ``estimated_trip_fuel_cost``: value of all fuel burned on the trip.
- ``fuel_to_buy_cost``: out-of-pocket cost of the fuel still to buy.
- ``refuel_stops``: number of fuel purchases needed, assuming each
  stop can add up to a full tank. Starting empty and needing exactly
  one tank is therefore 1 stop; starting with a full tank and needing
  exactly one tank is 0 stops.
"""

from __future__ import annotations

import math

from app.schemas import (
    CompareOption,
    CompareResult,
    EstimateRequest,
    EstimateResponse,
)

_EPSILON = 1e-9


def _refuel_stops(fuel_to_buy_l: float, tank_capacity_l: float) -> int:
    if fuel_to_buy_l <= _EPSILON:
        return 0
    # Subtract a tiny epsilon so an exact-tank trip (e.g. 40.0 / 40)
    # is one stop, not two, despite floating-point noise.
    return math.ceil(fuel_to_buy_l / tank_capacity_l - _EPSILON)


def estimate_trip(request: EstimateRequest) -> EstimateResponse:
    fuel_needed = request.distance_km / request.mileage_kmpl
    fuel_to_buy = max(0.0, fuel_needed - request.current_fuel_l)
    remaining = max(0.0, request.current_fuel_l - fuel_needed)

    return EstimateResponse(
        distance_km=round(request.distance_km, 3),
        mileage_kmpl=round(request.mileage_kmpl, 3),
        fuel_price=round(request.fuel_price, 2),
        tank_capacity_l=round(request.tank_capacity_l, 3),
        current_fuel_l=round(request.current_fuel_l, 3),
        fuel_needed_l=round(fuel_needed, 3),
        fuel_to_buy_l=round(fuel_to_buy, 3),
        estimated_trip_fuel_cost=round(fuel_needed * request.fuel_price, 2),
        fuel_to_buy_cost=round(fuel_to_buy * request.fuel_price, 2),
        range_on_current_fuel_km=round(
            request.current_fuel_l * request.mileage_kmpl, 3
        ),
        range_on_full_tank_km=round(
            request.tank_capacity_l * request.mileage_kmpl, 3
        ),
        refuel_stops=_refuel_stops(fuel_to_buy, request.tank_capacity_l),
        can_complete_without_refuel=fuel_to_buy <= _EPSILON,
        fuel_remaining_on_arrival_l=round(remaining, 3),
    )


def compare_options(
    distance_km: float, options: list[CompareOption]
) -> tuple[str, float, list[CompareResult]]:
    """Rank options by out-of-pocket cost (fuel still to buy).

    Ties break on total trip fuel cost, then name, so ranking is
    deterministic. Returns (cheapest name, savings vs most
    expensive option, ranked results).
    """
    rows = []
    for option in options:
        fuel_needed = distance_km / option.mileage_kmpl
        fuel_to_buy = max(0.0, fuel_needed - option.current_fuel_l)
        rows.append(
            {
                "name": option.name,
                "mileage_kmpl": option.mileage_kmpl,
                "fuel_price": option.fuel_price,
                "fuel_needed_l": fuel_needed,
                "fuel_to_buy_l": fuel_to_buy,
                "estimated_trip_fuel_cost": fuel_needed * option.fuel_price,
                "fuel_to_buy_cost": fuel_to_buy * option.fuel_price,
                "range_on_full_tank_km": (
                    option.tank_capacity_l * option.mileage_kmpl
                    if option.tank_capacity_l is not None
                    else None
                ),
                "refuel_stops": (
                    _refuel_stops(fuel_to_buy, option.tank_capacity_l)
                    if option.tank_capacity_l is not None
                    else None
                ),
            }
        )

    rows.sort(
        key=lambda r: (
            round(r["fuel_to_buy_cost"], 2),
            round(r["estimated_trip_fuel_cost"], 2),
            r["name"].lower(),
        )
    )

    results = [
        CompareResult(
            rank=index + 1,
            name=row["name"],
            mileage_kmpl=round(row["mileage_kmpl"], 3),
            fuel_price=round(row["fuel_price"], 2),
            fuel_needed_l=round(row["fuel_needed_l"], 3),
            fuel_to_buy_l=round(row["fuel_to_buy_l"], 3),
            estimated_trip_fuel_cost=round(row["estimated_trip_fuel_cost"], 2),
            fuel_to_buy_cost=round(row["fuel_to_buy_cost"], 2),
            range_on_full_tank_km=(
                round(row["range_on_full_tank_km"], 3)
                if row["range_on_full_tank_km"] is not None
                else None
            ),
            refuel_stops=row["refuel_stops"],
        )
        for index, row in enumerate(rows)
    ]

    savings = round(
        rows[-1]["fuel_to_buy_cost"] - rows[0]["fuel_to_buy_cost"], 2
    )
    return results[0].name, savings, results
