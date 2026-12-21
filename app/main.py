"""Fuel Route API — a small, honest fuel-cost calculation API.

It estimates fuel needed, cost, range and refuel stops for a trip
distance you supply. It does NOT do live routing, maps, traffic or
live fuel prices: distance, mileage and price are inputs.

Run locally:
    uvicorn app.main:app --reload
Then open http://127.0.0.1:8000/docs for interactive API docs.
"""

from __future__ import annotations

import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.schemas import (
    CompareRequest,
    CompareResponse,
    EstimateRequest,
    EstimateResponse,
)
from app.services import compare_options, estimate_trip

SERVICE_NAME = "fuel-route-api"


def _cors_origins() -> list[str]:
    """Allowed CORS origins from the CORS_ORIGINS env var.

    Comma-separated, e.g. CORS_ORIGINS=https://example.com,http://localhost:5173
    Defaults to local development origins only — never "*" by default.
    """
    raw = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:8000,http://127.0.0.1:8000",
    )
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


app = FastAPI(
    title="Fuel Route API",
    description=(
        "Estimate trip fuel needed, cost, range and refuel stops, and "
        "compare vehicle/fuel options. Calculation only — no live maps, "
        "routing, traffic or fuel prices."
    ),
    version=__version__,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def _error_response(status_code: int, code: str, message: str, details=None):
    body: dict = {"error": {"code": code, "message": message}}
    if details is not None:
        body["error"]["details"] = details
    return JSONResponse(status_code=status_code, content=body)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    details = [
        {
            "field": ".".join(str(part) for part in err["loc"] if part != "body"),
            "message": err["msg"],
            "type": err["type"],
        }
        for err in exc.errors()
    ]
    return _error_response(
        422, "validation_error", "Request validation failed.", details
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    code = "not_found" if exc.status_code == 404 else "http_error"
    return _error_response(exc.status_code, code, str(exc.detail))


@app.exception_handler(Exception)
async def unhandled_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    return _error_response(500, "internal_error", "Internal server error.")


@app.get("/", tags=["meta"])
def root() -> dict:
    return {
        "service": SERVICE_NAME,
        "version": __version__,
        "docs": "/docs",
        "endpoints": ["GET /health", "POST /route/estimate", "POST /route/compare"],
        "note": "Calculation API only — no live maps, routing or fuel prices.",
    }


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok", "service": SERVICE_NAME, "version": __version__}


@app.post("/route/estimate", response_model=EstimateResponse, tags=["route"])
def route_estimate(request: EstimateRequest) -> EstimateResponse:
    """Estimate fuel, cost, range and refuel stops for one trip."""
    return estimate_trip(request)


@app.post("/route/compare", response_model=CompareResponse, tags=["route"])
def route_compare(request: CompareRequest) -> CompareResponse:
    """Compare 2–10 vehicle/fuel options for the same distance.

    Ranked cheapest first by out-of-pocket cost of fuel still to buy.
    """
    cheapest, savings, results = compare_options(
        request.distance_km, request.options
    )
    return CompareResponse(
        distance_km=round(request.distance_km, 3),
        cheapest_option=cheapest,
        savings_vs_most_expensive=savings,
        results=results,
    )


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    uvicorn.run(
        app,
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
    )
