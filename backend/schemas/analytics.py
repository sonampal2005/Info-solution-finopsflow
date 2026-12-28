"""
FinOpsFlow: Pydantic Response Schemas for Analytics APIs.
"""

from typing import Any, Literal
from pydantic import BaseModel, Field


class AppliedFilters(BaseModel):
    start_date: str | None = None
    end_date: str | None = None
    provider: str | None = None
    currency: str | None = None


class CurrencySummaryItem(BaseModel):
    currency: str
    line_items: int
    active_days: int
    provider_count: int
    service_count: int
    account_count: int
    min_date: str | None
    max_date: str | None
    total_billed_cost: float
    total_effective_cost: float


class BusinessUnitBreakdownItem(BaseModel):
    business_unit: str
    currency: str
    allocated_rows: int
    direct_cost: float
    shared_cost: float
    total_cost: float
    share_pct: float


class CostSummaryResponse(BaseModel):
    filters: AppliedFilters
    currency_totals: list[CurrencySummaryItem]
    business_unit_breakdown: list[BusinessUnitBreakdownItem]
    top_services: list[dict[str, Any]]


class ProviderSpendItem(BaseModel):
    provider_name: str
    publisher_name: str
    currency: str
    accounts: int
    services: int
    line_items: int
    total_billed_cost: float
    total_effective_cost: float
    avg_daily_cost: float
    peak_daily_cost: float
    share_of_currency_pct: float


class ProviderComparisonResponse(BaseModel):
    filters: AppliedFilters
    providers: list[ProviderSpendItem]
    resource_drivers: list[dict[str, Any]]


class ServiceSpendResponse(BaseModel):
    filters: AppliedFilters
    services: list[dict[str, Any]]
    categories: list[dict[str, Any]]
    accounts: list[dict[str, Any]]


class CostTrendsResponse(BaseModel):
    filters: AppliedFilters
    granularity: Literal["daily", "monthly"]
    count: int
    series: list[dict[str, Any]]


class UnitEconomicsResponse(BaseModel):
    filters: AppliedFilters
    granularity: Literal["daily", "monthly"]
    overall: list[dict[str, Any]]
    series: list[dict[str, Any]]
    daily: list[dict[str, Any]]
    monthly: list[dict[str, Any]]
    premium_cost_status: str = Field(default="unavailable")
    premium_cost_note: str
