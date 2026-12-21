"""API tests: calculations, edge cases, validation and ranking."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

BASE = {
    "distance_km": 400,
    "mileage_kmpl": 20,
    "fuel_price": 100,
    "tank_capacity_l": 40,
    "current_fuel_l": 5,
}


def estimate(**overrides):
    payload = {**BASE, **overrides}
    return client.post("/route/estimate", json=payload)


# --- health / root -------------------------------------------------------

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "fuel-route-api"


def test_root_lists_endpoints():
    response = client.get("/")
    assert response.status_code == 200
    assert "POST /route/estimate" in response.json()["endpoints"]


def test_unknown_route_is_structured_404():
    response = client.get("/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


# --- estimate calculations ----------------------------------------------

def test_estimate_basic_calculation():
    # 400 km at 20 km/l = 20 l needed; 5 l already in tank.
    response = estimate()
    assert response.status_code == 200
    body = response.json()
    assert body["fuel_needed_l"] == 20.0
    assert body["fuel_to_buy_l"] == 15.0
    assert body["estimated_trip_fuel_cost"] == 2000.0
    assert body["fuel_to_buy_cost"] == 1500.0
    assert body["range_on_current_fuel_km"] == 100.0
    assert body["range_on_full_tank_km"] == 800.0
    assert body["refuel_stops"] == 1
    assert body["can_complete_without_refuel"] is False
    assert body["fuel_remaining_on_arrival_l"] == 0.0


def test_estimate_current_fuel_defaults_to_zero():
    payload = {k: v for k, v in BASE.items() if k != "current_fuel_l"}
    response = client.post("/route/estimate", json=payload)
    assert response.status_code == 200
    assert response.json()["current_fuel_l"] == 0.0
    assert response.json()["fuel_to_buy_l"] == 20.0


def test_already_enough_fuel_needs_no_stop_or_purchase():
    # 100 km at 20 km/l = 5 l needed, 10 l in tank.
    body = estimate(distance_km=100, current_fuel_l=10).json()
    assert body["fuel_needed_l"] == 5.0
    assert body["fuel_to_buy_l"] == 0.0
    assert body["fuel_to_buy_cost"] == 0.0
    assert body["refuel_stops"] == 0
    assert body["can_complete_without_refuel"] is True
    assert body["fuel_remaining_on_arrival_l"] == 5.0


def test_exact_tank_from_empty_is_one_stop():
    # 800 km at 20 km/l = exactly one 40 l tank.
    body = estimate(distance_km=800, current_fuel_l=0).json()
    assert body["fuel_needed_l"] == 40.0
    assert body["fuel_to_buy_l"] == 40.0
    assert body["refuel_stops"] == 1


def test_exact_tank_from_full_is_zero_stops():
    body = estimate(distance_km=800, current_fuel_l=40).json()
    assert body["fuel_to_buy_l"] == 0.0
    assert body["refuel_stops"] == 0
    assert body["can_complete_without_refuel"] is True
    assert body["fuel_remaining_on_arrival_l"] == 0.0


def test_long_trip_needs_multiple_stops():
    # 2000 km at 20 km/l = 100 l; empty 40 l tank -> 3 purchases.
    body = estimate(distance_km=2000, current_fuel_l=0).json()
    assert body["fuel_needed_l"] == 100.0
    assert body["refuel_stops"] == 3


def test_fractional_values_are_rounded_sensibly():
    body = estimate(
        distance_km=333, mileage_kmpl=17, fuel_price=94.5, current_fuel_l=0
    ).json()
    assert body["fuel_needed_l"] == pytest.approx(19.588, abs=0.001)
    assert body["estimated_trip_fuel_cost"] == pytest.approx(1851.09, abs=0.01)


# --- validation -----------------------------------------------------------

@pytest.mark.parametrize(
    "field,value",
    [
        ("distance_km", 0),
        ("distance_km", -10),
        ("mileage_kmpl", 0),
        ("mileage_kmpl", -5),
        ("fuel_price", 0),
        ("fuel_price", -1),
        ("tank_capacity_l", 0),
        ("tank_capacity_l", -40),
        ("current_fuel_l", -1),
    ],
)
def test_non_positive_values_return_422(field, value):
    response = estimate(**{field: value})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert any(field in d["field"] for d in error["details"])


def test_current_fuel_above_tank_capacity_returns_422():
    response = estimate(current_fuel_l=41)  # tank is 40 l
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_missing_required_field_returns_422():
    payload = {k: v for k, v in BASE.items() if k != "distance_km"}
    response = client.post("/route/estimate", json=payload)
    assert response.status_code == 422
    assert any(
        "distance_km" in d["field"]
        for d in response.json()["error"]["details"]
    )


def test_wrong_type_returns_422():
    response = estimate(distance_km="far")
    assert response.status_code == 422


# --- compare --------------------------------------------------------------

COMPARE = {
    "distance_km": 400,
    "options": [
        {
            "name": "Petrol hatchback",
            "mileage_kmpl": 20,
            "fuel_price": 100,
            "tank_capacity_l": 40,
        },
        {
            "name": "Diesel sedan",
            "mileage_kmpl": 25,
            "fuel_price": 90,
            "tank_capacity_l": 45,
        },
        {
            "name": "Old SUV",
            "mileage_kmpl": 10,
            "fuel_price": 100,
            "tank_capacity_l": 60,
        },
    ],
}


def test_compare_ranks_cheapest_first():
    response = client.post("/route/compare", json=COMPARE)
    assert response.status_code == 200
    body = response.json()
    # Diesel: 16 l * 90 = 1440; Petrol: 20 l * 100 = 2000; SUV: 40 l * 100 = 4000.
    assert body["cheapest_option"] == "Diesel sedan"
    assert [r["name"] for r in body["results"]] == [
        "Diesel sedan",
        "Petrol hatchback",
        "Old SUV",
    ]
    assert [r["rank"] for r in body["results"]] == [1, 2, 3]
    assert body["results"][0]["fuel_to_buy_cost"] == 1440.0
    assert body["savings_vs_most_expensive"] == 2560.0


def test_compare_accounts_for_current_fuel():
    payload = {
        "distance_km": 400,
        "options": [
            {"name": "A", "mileage_kmpl": 20, "fuel_price": 100,
             "tank_capacity_l": 40, "current_fuel_l": 20},
            {"name": "B", "mileage_kmpl": 25, "fuel_price": 90,
             "tank_capacity_l": 45, "current_fuel_l": 0},
        ],
    }
    body = client.post("/route/compare", json=payload).json()
    # A needs nothing more to buy (20 l needed, 20 l aboard) -> cheapest.
    assert body["cheapest_option"] == "A"
    assert body["results"][0]["fuel_to_buy_l"] == 0.0
    assert body["results"][0]["refuel_stops"] == 0


def test_compare_without_tank_capacity_returns_null_stops():
    payload = {
        "distance_km": 100,
        "options": [
            {"name": "A", "mileage_kmpl": 20, "fuel_price": 100},
            {"name": "B", "mileage_kmpl": 10, "fuel_price": 100},
        ],
    }
    body = client.post("/route/compare", json=payload).json()
    assert body["cheapest_option"] == "A"
    assert body["results"][0]["refuel_stops"] is None
    assert body["results"][0]["range_on_full_tank_km"] is None


def test_compare_requires_at_least_two_options():
    payload = {
        "distance_km": 100,
        "options": [{"name": "Only", "mileage_kmpl": 20, "fuel_price": 100}],
    }
    assert client.post("/route/compare", json=payload).status_code == 422


def test_compare_rejects_invalid_option_values():
    payload = {
        "distance_km": 100,
        "options": [
            {"name": "A", "mileage_kmpl": 0, "fuel_price": 100},
            {"name": "B", "mileage_kmpl": 10, "fuel_price": 100},
        ],
    }
    response = client.post("/route/compare", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_compare_rejects_zero_distance():
    payload = {**COMPARE, "distance_km": 0}
    assert client.post("/route/compare", json=payload).status_code == 422
