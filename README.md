# Fuel Route API

![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-e92063)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow)

A small, honest **fuel-cost calculation API** built with FastAPI. Give it a
trip distance, your vehicle's mileage, the fuel price and your tank size, and
it estimates how much fuel you need, what it will cost, how far you can go on
the fuel you already have, and how many refuel stops to plan for. It can also
compare several vehicle/fuel options for the same trip and rank them cheapest
first.

> **What this is not:** there is no live routing, maps, traffic or live fuel
> pricing here. Distance, mileage and price are inputs *you* supply; the API
> does the arithmetic carefully and validates the inputs. See
> [Limitations](#limitations).

**Live demo (browser calculator):** https://dev-p-riya.github.io/fuel-route.html

## Features

- `GET /health` — service status for uptime checks.
- `POST /route/estimate` — fuel needed, fuel still to buy, trip cost,
  out-of-pocket cost, range on current fuel and on a full tank, refuel stops,
  and whether you can finish without refuelling.
- `POST /route/compare` — rank 2–10 vehicle/fuel options for one distance,
  cheapest first, with savings versus the most expensive option.
- Strict input validation with Pydantic (positive values, current fuel cannot
  exceed tank capacity) and structured JSON errors with clear `422` responses.
- Interactive OpenAPI docs at `/docs` (Swagger UI) and `/redoc`.
- CORS origins configured by environment variable — no wildcard by default.
- No database, no secrets, no external API calls. Pure calculation, fully
  unit-tested.

## How the calculation works

| Quantity | Formula |
|---|---|
| Fuel needed (L) | `distance_km / mileage_kmpl` |
| Fuel to buy (L) | `max(0, fuel_needed − current_fuel_l)` |
| Estimated trip fuel cost | `fuel_needed × fuel_price` |
| Fuel-to-buy cost | `fuel_to_buy × fuel_price` |
| Range on current fuel (km) | `current_fuel_l × mileage_kmpl` |
| Range on full tank (km) | `tank_capacity_l × mileage_kmpl` |
| Refuel stops | `ceil(fuel_to_buy / tank_capacity_l)` — purchases needed, assuming each stop can add up to a full tank |

So starting empty and needing exactly one tank is **1 stop**, while starting
with a full tank and needing exactly one tank is **0 stops**. Compare ranking
is by out-of-pocket fuel-to-buy cost (ties break on total trip cost, then
name), which matters when options start with different fuel already aboard.

## Architecture

```text
fuel_route_api/
├── app/
│   ├── __init__.py      # package + version
│   ├── main.py          # FastAPI app, routes, CORS, structured errors
│   ├── schemas.py       # Pydantic request/response models + validation
│   └── services.py      # pure calculation logic (no HTTP)
├── tests/
│   └── test_api.py      # pytest + TestClient: maths, edges, validation
├── requirements.txt     # runtime dependencies
├── requirements-dev.txt # runtime + pytest/httpx
├── .env.example         # documented configuration (no secrets)
├── Dockerfile           # optional container run
├── CONTRIBUTING.md
└── LICENSE              # MIT
```

The split is deliberate: `services.py` holds pure functions that can be
tested without HTTP, `schemas.py` owns validation, and `main.py` only wires
them to routes.

## Setup

Requires Python 3.11+.

### Linux / macOS

```bash
git clone https://github.com/dev-p-riya/fuel_route_api.git
cd fuel_route_api
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Windows (PowerShell)

```powershell
git clone https://github.com/dev-p-riya/fuel_route_api.git
cd fuel_route_api
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/docs to try the API in your browser.

### Configuration

Configuration is by environment variable (see `.env.example`); there are no
secrets to manage.

| Variable | Default | Purpose |
|---|---|---|
| `CORS_ORIGINS` | `http://localhost:8000,http://127.0.0.1:8000` | Comma-separated browser origins allowed to call the API |
| `HOST` | `127.0.0.1` | Bind host when running `python -m app.main` |
| `PORT` | `8000` | Bind port when running `python -m app.main` |

Example: `CORS_ORIGINS=https://dev-p-riya.github.io uvicorn app.main:app`

### Docker (optional)

```bash
docker build -t fuel-route-api .
docker run --rm -p 8000:8000 fuel-route-api
```

## API examples

### Health check

```bash
curl http://127.0.0.1:8000/health
```

```json
{"status": "ok", "service": "fuel-route-api", "version": "1.0.0"}
```

### Estimate a trip

400 km at 20 km/l, fuel at ₹100/l, 40 L tank, 5 L already in the tank:

```bash
curl -X POST http://127.0.0.1:8000/route/estimate \
  -H "Content-Type: application/json" \
  -d '{
    "distance_km": 400,
    "mileage_kmpl": 20,
    "fuel_price": 100,
    "tank_capacity_l": 40,
    "current_fuel_l": 5
  }'
```

```json
{
  "distance_km": 400.0,
  "mileage_kmpl": 20.0,
  "fuel_price": 100.0,
  "tank_capacity_l": 40.0,
  "current_fuel_l": 5.0,
  "fuel_needed_l": 20.0,
  "fuel_to_buy_l": 15.0,
  "estimated_trip_fuel_cost": 2000.0,
  "fuel_to_buy_cost": 1500.0,
  "range_on_current_fuel_km": 100.0,
  "range_on_full_tank_km": 800.0,
  "refuel_stops": 1,
  "can_complete_without_refuel": false,
  "fuel_remaining_on_arrival_l": 0.0
}
```

`current_fuel_l` is optional and defaults to `0`.

### Compare vehicle / fuel options

```bash
curl -X POST http://127.0.0.1:8000/route/compare \
  -H "Content-Type: application/json" \
  -d '{
    "distance_km": 400,
    "options": [
      {"name": "Petrol hatchback", "mileage_kmpl": 20, "fuel_price": 100, "tank_capacity_l": 40},
      {"name": "Diesel sedan", "mileage_kmpl": 25, "fuel_price": 90, "tank_capacity_l": 45},
      {"name": "Old SUV", "mileage_kmpl": 10, "fuel_price": 100, "tank_capacity_l": 60}
    ]
  }'
```

```json
{
  "distance_km": 400.0,
  "cheapest_option": "Diesel sedan",
  "savings_vs_most_expensive": 2560.0,
  "results": [
    {"rank": 1, "name": "Diesel sedan", "mileage_kmpl": 25.0, "fuel_price": 90.0,
     "fuel_needed_l": 16.0, "fuel_to_buy_l": 16.0,
     "estimated_trip_fuel_cost": 1440.0, "fuel_to_buy_cost": 1440.0,
     "range_on_full_tank_km": 1125.0, "refuel_stops": 1},
    {"rank": 2, "name": "Petrol hatchback", "mileage_kmpl": 20.0, "fuel_price": 100.0,
     "fuel_needed_l": 20.0, "fuel_to_buy_l": 20.0,
     "estimated_trip_fuel_cost": 2000.0, "fuel_to_buy_cost": 2000.0,
     "range_on_full_tank_km": 800.0, "refuel_stops": 1},
    {"rank": 3, "name": "Old SUV", "mileage_kmpl": 10.0, "fuel_price": 100.0,
     "fuel_needed_l": 40.0, "fuel_to_buy_l": 40.0,
     "estimated_trip_fuel_cost": 4000.0, "fuel_to_buy_cost": 4000.0,
     "range_on_full_tank_km": 600.0, "refuel_stops": 1}
  ]
}
```

In each compare option, `tank_capacity_l` is optional (range/stops come back
as `null` without it) and `current_fuel_l` defaults to `0`.

### Validation errors

Invalid input returns `422` with a structured error naming each bad field:

```bash
curl -X POST http://127.0.0.1:8000/route/estimate \
  -H "Content-Type: application/json" \
  -d '{"distance_km": 0, "mileage_kmpl": 20, "fuel_price": 100, "tank_capacity_l": 40}'
```

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed.",
    "details": [
      {"field": "distance_km",
       "message": "Input should be greater than 0",
       "type": "greater_than"}
    ]
  }
}
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

The suite covers the core calculations, edge cases (already enough fuel,
exact-tank trips from empty and from full, multi-stop long trips, fractional
values), validation (zero/negative values, current fuel above tank capacity,
missing/wrong-typed fields) and compare ranking (including current-fuel and
no-tank-capacity options).

## Limitations

- **No live maps or routing.** You supply the distance; the API does not
  geocode places, plan routes, or know about traffic, road conditions or
  detours.
- **No live fuel prices.** You supply the price per litre; prices vary by
  city and change over time.
- **Mileage is assumed constant.** Real mileage varies with speed, load,
  terrain, weather, AC use and driving style, so treat results as estimates
  and keep a safety margin — don't plan to arrive on an empty tank.
- **Refuel stops are a count, not locations.** The API does not know where
  fuel stations are along your route.
- Currency is unit-agnostic: costs come back in whatever currency
  `fuel_price` was given in.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

MIT — see [LICENSE](LICENSE).
