"""
FinOpsFlow — Day 17 (Tasks 2, 3 & 6): Unit Economics Metric Definitions & Currency Helpers.

Centralizes supported FinOps unit economics metric definitions, Decimal precision
rules (preventing binary floating-point rounding drift), and strict currency guards.
"""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from enum import Enum
import math
import re


DEFAULT_COST_PRECISION = Decimal("0.01")
DEFAULT_UNIT_PRECISION = Decimal("0.000001")
ISO_CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")


class MixedCurrencyError(ValueError):
    """Raised when unlike currencies are combined without currency-level grouping."""


class MetricStatus(str, Enum):
    """Result status for an individual unit economics metric calculation."""

    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    ZERO_DENOMINATOR = "zero_denominator"
    INVALID_INPUT = "invalid_input"


@dataclass(frozen=True)
class MetricDefinition:
    """Formal specification of one FinOps unit economics metric."""

    metric_key: str
    display_name: str
    formula: str
    numerator_rule: str
    denominator_rule: str
    monthly_aggregation_rule: str


UNIT_ECONOMICS_METRICS: dict[str, MetricDefinition] = {
    "total_cloud_spending": MetricDefinition(
        metric_key="total_cloud_spending",
        display_name="Total Cloud Spending",
        formula="SUM(allocated_effective_cost)",
        numerator_rule="All deduplicated allocated EffectiveCost records in a single currency.",
        denominator_rule="N/A",
        monthly_aggregation_rule="Sum of monthly deduplicated EffectiveCost per currency.",
    ),
    "cost_per_active_user": MetricDefinition(
        metric_key="cost_per_active_user",
        display_name="Cost per Active User",
        formula="Allocated Platform Cost for Active Users / Active Users",
        numerator_rule=(
            "Total allocated EffectiveCost across platform Business Units serving active users "
            "(excluding unallocated records when specified; documented as platform TCO per user)."
        ),
        denominator_rule="Daily Active Users (DAU) for daily; Avg Daily Active Users for monthly when user_id is absent.",
        monthly_aggregation_rule="Monthly Allocated Platform Cost / Monthly Active User Base (never avg of daily ratios).",
    ),
    "cost_per_premium_user": MetricDefinition(
        metric_key="cost_per_premium_user",
        display_name="Cost per Premium User",
        formula="Allocated Cloud Cost for Premium Users / Number of Premium Users",
        numerator_rule=(
            "Allocated EffectiveCost explicitly tagged to a Premium Users tier/unit; "
            "reported as 'unavailable' if Day 16 allocation lacks a dedicated Premium cost bucket."
        ),
        denominator_rule="Active Premium Users (user_tier='premium').",
        monthly_aggregation_rule="Monthly Premium-Allocated Cost / Monthly Premium User Base.",
    ),
    "cost_per_api_request": MetricDefinition(
        metric_key="cost_per_api_request",
        display_name="Cost per API Request",
        formula="Allocated API-Related Cloud Cost / Number of API Requests",
        numerator_rule="Day 16 allocated EffectiveCost for Business Unit 'Core Platform & API'.",
        denominator_rule="Total API request_count from api_requests.csv.",
        monthly_aggregation_rule="Sum of Monthly API Allocated Cost / Sum of Monthly API Requests.",
    ),
    "cost_per_1k_api_requests": MetricDefinition(
        metric_key="cost_per_1k_api_requests",
        display_name="Cost per 1,000 API Requests",
        formula="(Allocated API-Related Cloud Cost / Number of API Requests) * 1000",
        numerator_rule="Day 16 allocated EffectiveCost for Business Unit 'Core Platform & API'.",
        denominator_rule="Total API requests divided by 1,000.",
        monthly_aggregation_rule="Sum of Monthly API Allocated Cost / (Sum of Monthly API Requests / 1000).",
    ),
    "cost_per_transaction": MetricDefinition(
        metric_key="cost_per_transaction",
        display_name="Cost per Transaction",
        formula="Allocated Transaction-Related Cloud Cost / Successful Transactions",
        numerator_rule="Day 16 allocated EffectiveCost for Business Unit 'Commerce & Checkout'.",
        denominator_rule="Total successful_transactions from transactions.csv.",
        monthly_aggregation_rule="Sum of Monthly Commerce Allocated Cost / Sum of Monthly Successful Transactions.",
    ),
}


def validate_currency_code(currency: object) -> str:
    """Normalize and validate an ISO 4217 3-letter currency code."""
    if currency is None:
        raise ValueError("Missing billing currency.")
    code = str(currency).strip().upper()
    if not ISO_CURRENCY_PATTERN.match(code):
        raise ValueError(f"Invalid currency code {currency!r}; expected 3-letter ISO code (e.g., INR, USD).")
    return code


def ensure_single_currency(currencies: set[str] | list[str]) -> str:
    """Verify a calculation operates on exactly one currency; never mix unlike currencies."""
    normalized = {validate_currency_code(c) for c in currencies if c is not None}
    if not normalized:
        raise ValueError("Cannot compute cost total without a billing currency.")
    if len(normalized) > 1:
        raise MixedCurrencyError(
            f"Refusing to add unlike currencies {sorted(normalized)} without FX conversion."
        )
    return next(iter(normalized))


def to_decimal(
    value: object,
    quant: Decimal = DEFAULT_UNIT_PRECISION,
    allow_negative: bool = True,
) -> Decimal | None:
    """
    Safely convert a numeric value into a quantized Decimal, returning None on NaN/Inf/invalid inputs.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None

    if not dec.is_finite():
        return None
    if not allow_negative and dec < Decimal("0"):
        return None

    return dec.quantize(quant, rounding=ROUND_HALF_UP)
