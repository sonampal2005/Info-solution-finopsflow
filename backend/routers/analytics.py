"""
FinOpsFlow: FastAPI Analytics Endpoints.

Exposes DuckDB analytical marts via REST APIs:
  - GET /api/cost/summary
  - GET /api/cost/providers
  - GET /api/cost/services
  - GET /api/cost/trends
  - GET /api/unit-economics
"""

from datetime import date
import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from backend.db.duckdb_service import (
    fetch_cost_summary,
    fetch_cost_trends,
    fetch_provider_spending,
    fetch_service_spending,
    fetch_unit_economics,
    get_health_status,
)
from backend.schemas.analytics import (
    AppliedFilters,
    CostSummaryResponse,
    CostTrendsResponse,
    ProviderComparisonResponse,
    ServiceSpendResponse,
    UnitEconomicsResponse,
)


router = APIRouter(prefix="/api", tags=["Analytics"])
ISO_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


def _validate_filters(
    start_date: date | None,
    end_date: date | None,
    currency: str | None,
) -> str | None:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "invalid_date_range",
                "message": f"start_date ({start_date.isoformat()}) cannot be after end_date ({end_date.isoformat()}).",
            },
        )

    if currency is None:
        return None

    clean_curr = currency.strip().upper()
    if not ISO_CURRENCY_RE.match(clean_curr):
        raise HTTPException(
            status_code=400,
            detail={
                "error": "invalid_currency",
                "message": f"Invalid currency '{currency}'. Expected a 3-letter ISO 4217 code (e.g., INR).",
            },
        )
    return clean_curr


@router.get("/health", tags=["Health"], summary="DuckDB & API Health Check")
def health_check() -> dict[str, object]:
    """Verify FastAPI is running and DuckDB analytics marts are reachable read-only."""
    return get_health_status()


@router.get(
    "/cost/summary",
    response_model=CostSummaryResponse,
    summary="Total Cloud Spending & Business Unit Summary",
)
def get_cost_summary(
    start_date: date | None = Query(default=None, description="Inclusive start date (YYYY-MM-DD)"),
    end_date: date | None = Query(default=None, description="Inclusive end date (YYYY-MM-DD)"),
    provider: Literal["AWS", "Azure"] | None = Query(default=None, description="Filter by cloud provider"),
    currency: str | None = Query(default=None, description="Filter by 3-letter ISO currency (e.g., INR)"),
) -> CostSummaryResponse:
    clean_currency = _validate_filters(start_date, end_date, currency)
    payload = fetch_cost_summary(
        start_date=start_date,
        end_date=end_date,
        provider=provider,
        currency=clean_currency,
    )
    return CostSummaryResponse(
        filters=AppliedFilters(
            start_date=start_date.isoformat() if start_date else None,
            end_date=end_date.isoformat() if end_date else None,
            provider=provider,
            currency=clean_currency,
        ),
        **payload,
    )


@router.get(
    "/cost/providers",
    response_model=ProviderComparisonResponse,
    summary="AWS vs. Azure Provider Spending & Resource Drivers",
)
def get_provider_costs(
    start_date: date | None = Query(default=None, description="Inclusive start date (YYYY-MM-DD)"),
    end_date: date | None = Query(default=None, description="Inclusive end date (YYYY-MM-DD)"),
    provider: Literal["AWS", "Azure"] | None = Query(default=None, description="Optional provider filter"),
    currency: str | None = Query(default=None, description="Filter by 3-letter ISO currency (e.g., INR)"),
) -> ProviderComparisonResponse:
    clean_currency = _validate_filters(start_date, end_date, currency)
    payload = fetch_provider_spending(
        start_date=start_date,
        end_date=end_date,
        provider=provider,
        currency=clean_currency,
    )
    return ProviderComparisonResponse(
        filters=AppliedFilters(
            start_date=start_date.isoformat() if start_date else None,
            end_date=end_date.isoformat() if end_date else None,
            provider=provider,
            currency=clean_currency,
        ),
        **payload,
    )


@router.get(
    "/cost/services",
    response_model=ServiceSpendResponse,
    summary="Service, Category, and Account Spending Breakdown",
)
def get_service_costs(
    start_date: date | None = Query(default=None, description="Inclusive start date (YYYY-MM-DD)"),
    end_date: date | None = Query(default=None, description="Inclusive end date (YYYY-MM-DD)"),
    provider: Literal["AWS", "Azure"] | None = Query(default=None, description="Filter by cloud provider"),
    service_category: str | None = Query(default=None, description="Filter by FOCUS 1.0 ServiceCategory"),
    currency: str | None = Query(default=None, description="Filter by 3-letter ISO currency (e.g., INR)"),
    limit: int = Query(default=50, ge=1, le=200, description="Max service rows to return"),
) -> ServiceSpendResponse:
    clean_currency = _validate_filters(start_date, end_date, currency)
    payload = fetch_service_spending(
        start_date=start_date,
        end_date=end_date,
        provider=provider,
        service_category=service_category,
        currency=clean_currency,
        limit=limit,
    )
    return ServiceSpendResponse(
        filters=AppliedFilters(
            start_date=start_date.isoformat() if start_date else None,
            end_date=end_date.isoformat() if end_date else None,
            provider=provider,
            currency=clean_currency,
        ),
        **payload,
    )


@router.get(
    "/cost/trends",
    response_model=CostTrendsResponse,
    summary="Daily or Monthly Cloud Spending Trend",
)
def get_cost_trends(
    granularity: Literal["daily", "monthly"] = Query(default="daily", description="Time bucket granularity"),
    start_date: date | None = Query(default=None, description="Inclusive start date (YYYY-MM-DD)"),
    end_date: date | None = Query(default=None, description="Inclusive end date (YYYY-MM-DD)"),
    provider: Literal["AWS", "Azure"] | None = Query(default=None, description="Filter by cloud provider"),
    currency: str | None = Query(default=None, description="Filter by 3-letter ISO currency (e.g., INR)"),
) -> CostTrendsResponse:
    clean_currency = _validate_filters(start_date, end_date, currency)
    series = fetch_cost_trends(
        granularity=granularity,
        start_date=start_date,
        end_date=end_date,
        provider=provider,
        currency=clean_currency,
    )
    return CostTrendsResponse(
        filters=AppliedFilters(
            start_date=start_date.isoformat() if start_date else None,
            end_date=end_date.isoformat() if end_date else None,
            provider=provider,
            currency=clean_currency,
        ),
        granularity=granularity,
        count=len(series),
        series=series,
    )


@router.get(
    "/unit-economics",
    response_model=UnitEconomicsResponse,
    summary="Unit Economics Metrics (Cost per Active User, API Request & Transaction)",
)
def get_unit_economics(
    granularity: Literal["daily", "monthly"] = Query(default="daily", description="Series granularity"),
    start_date: date | None = Query(default=None, description="Inclusive start date (YYYY-MM-DD)"),
    end_date: date | None = Query(default=None, description="Inclusive end date (YYYY-MM-DD)"),
    currency: str | None = Query(default=None, description="Filter by 3-letter ISO currency (e.g., INR)"),
) -> UnitEconomicsResponse:
    clean_currency = _validate_filters(start_date, end_date, currency)
    payload = fetch_unit_economics(
        granularity=granularity,
        start_date=start_date,
        end_date=end_date,
        currency=clean_currency,
    )
    return UnitEconomicsResponse(
        filters=AppliedFilters(
            start_date=start_date.isoformat() if start_date else None,
            end_date=end_date.isoformat() if end_date else None,
            provider=None,
            currency=clean_currency,
        ),
        **payload,
    )
