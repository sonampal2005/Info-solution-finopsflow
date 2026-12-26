"""
FinOpsFlow — Day 17 (Tasks 2 & 3): Unit Economics Calculation Engine.

Implements core unit economics formulas with exact Decimal arithmetic,
zero-division protection, invalid-input handling, and explicit reporting of
unavailable allocation categories without inventing synthetic costs.
"""

from dataclasses import asdict, dataclass
from decimal import Decimal, ROUND_HALF_UP

from unit_economics.metrics import (
    DEFAULT_COST_PRECISION,
    DEFAULT_UNIT_PRECISION,
    MetricStatus,
    to_decimal,
    validate_currency_code,
)


@dataclass(frozen=True)
class MetricCalculation:
    """Result for one unit economics ratio or cost metric."""

    metric_key: str
    status: str
    value: Decimal | None
    numerator_cost: Decimal | None
    denominator: Decimal | None
    currency: str
    note: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "metric_key": self.metric_key,
            "status": self.status,
            "value": str(self.value) if self.value is not None else None,
            "numerator_cost": str(self.numerator_cost) if self.numerator_cost is not None else None,
            "denominator": str(self.denominator) if self.denominator is not None else None,
            "currency": self.currency,
            "note": self.note,
        }


@dataclass(frozen=True)
class PeriodUnitEconomics:
    """Complete unit economics snapshot for a single date, month, or overall period in one currency."""

    period_label: str
    period_type: str  # 'daily' | 'monthly' | 'overall'
    currency: str
    total_cloud_spending: Decimal
    active_user_allocated_cost: Decimal | None
    premium_user_allocated_cost: Decimal | None
    api_allocated_cost: Decimal | None
    transaction_allocated_cost: Decimal | None
    analytics_allocated_cost: Decimal | None
    unallocated_cloud_cost: Decimal
    active_users: int | float | None
    premium_users: int | float | None
    api_requests: int | float | None
    successful_transactions: int | float | None
    cost_per_active_user: MetricCalculation
    cost_per_premium_user: MetricCalculation
    cost_per_api_request: MetricCalculation
    cost_per_1k_api_requests: MetricCalculation
    cost_per_transaction: MetricCalculation
    warnings: list[str]

    def to_flat_dict(self) -> dict[str, object]:
        """Return a flat JSON/CSV-friendly representation preserving currency & precision."""
        return {
            "period_label": self.period_label,
            "period_type": self.period_type,
            "currency": self.currency,
            "total_cloud_spending": str(self.total_cloud_spending.quantize(DEFAULT_COST_PRECISION, rounding=ROUND_HALF_UP)),
            "active_user_allocated_cost": (
                str(self.active_user_allocated_cost.quantize(DEFAULT_COST_PRECISION, rounding=ROUND_HALF_UP))
                if self.active_user_allocated_cost is not None
                else None
            ),
            "premium_user_allocated_cost": (
                str(self.premium_user_allocated_cost.quantize(DEFAULT_COST_PRECISION, rounding=ROUND_HALF_UP))
                if self.premium_user_allocated_cost is not None
                else None
            ),
            "api_allocated_cost": (
                str(self.api_allocated_cost.quantize(DEFAULT_COST_PRECISION, rounding=ROUND_HALF_UP))
                if self.api_allocated_cost is not None
                else None
            ),
            "transaction_allocated_cost": (
                str(self.transaction_allocated_cost.quantize(DEFAULT_COST_PRECISION, rounding=ROUND_HALF_UP))
                if self.transaction_allocated_cost is not None
                else None
            ),
            "analytics_allocated_cost": (
                str(self.analytics_allocated_cost.quantize(DEFAULT_COST_PRECISION, rounding=ROUND_HALF_UP))
                if self.analytics_allocated_cost is not None
                else None
            ),
            "unallocated_cloud_cost": str(self.unallocated_cloud_cost.quantize(DEFAULT_COST_PRECISION, rounding=ROUND_HALF_UP)),
            "active_users": self.active_users,
            "premium_users": self.premium_users,
            "api_requests": self.api_requests,
            "successful_transactions": self.successful_transactions,
            "cost_per_active_user": str(self.cost_per_active_user.value) if self.cost_per_active_user.value is not None else None,
            "cost_per_active_user_status": self.cost_per_active_user.status,
            "cost_per_premium_user": str(self.cost_per_premium_user.value) if self.cost_per_premium_user.value is not None else None,
            "cost_per_premium_user_status": self.cost_per_premium_user.status,
            "cost_per_api_request": str(self.cost_per_api_request.value) if self.cost_per_api_request.value is not None else None,
            "cost_per_api_request_status": self.cost_per_api_request.status,
            "cost_per_1k_api_requests": str(self.cost_per_1k_api_requests.value) if self.cost_per_1k_api_requests.value is not None else None,
            "cost_per_transaction": str(self.cost_per_transaction.value) if self.cost_per_transaction.value is not None else None,
            "cost_per_transaction_status": self.cost_per_transaction.status,
            "warnings": "; ".join(self.warnings) if self.warnings else None,
        }


def calculate_unit_metric(
    metric_key: str,
    numerator_cost: object,
    denominator: object,
    currency: str,
    scale_multiplier: Decimal = Decimal("1"),
    unavailable_reason: str | None = None,
) -> MetricCalculation:
    """
    Compute `numerator_cost * scale_multiplier / denominator` with strict Decimal math
    and graceful handling for unavailable categories, missing/invalid values, and zero denominators.
    """
    curr = validate_currency_code(currency)

    if unavailable_reason is not None or numerator_cost is None:
        return MetricCalculation(
            metric_key=metric_key,
            status=MetricStatus.UNAVAILABLE.value,
            value=None,
            numerator_cost=None,
            denominator=to_decimal(denominator, allow_negative=False),
            currency=curr,
            note=unavailable_reason or f"Allocated cost for '{metric_key}' is unavailable.",
        )

    num_dec = to_decimal(numerator_cost, allow_negative=True)
    if num_dec is None:
        return MetricCalculation(
            metric_key=metric_key,
            status=MetricStatus.INVALID_INPUT.value,
            value=None,
            numerator_cost=None,
            denominator=to_decimal(denominator, allow_negative=False),
            currency=curr,
            note=f"Invalid numerator cost {numerator_cost!r} for '{metric_key}'.",
        )

    if denominator is None:
        return MetricCalculation(
            metric_key=metric_key,
            status=MetricStatus.UNAVAILABLE.value,
            value=None,
            numerator_cost=num_dec,
            denominator=None,
            currency=curr,
            note=f"Activity denominator is missing for '{metric_key}'.",
        )

    den_dec = to_decimal(denominator, allow_negative=False)
    if den_dec is None:
        return MetricCalculation(
            metric_key=metric_key,
            status=MetricStatus.INVALID_INPUT.value,
            value=None,
            numerator_cost=num_dec,
            denominator=None,
            currency=curr,
            note=f"Invalid denominator {denominator!r} for '{metric_key}'.",
        )

    if den_dec == Decimal("0"):
        return MetricCalculation(
            metric_key=metric_key,
            status=MetricStatus.ZERO_DENOMINATOR.value,
            value=None,
            numerator_cost=num_dec,
            denominator=den_dec,
            currency=curr,
            note=f"Denominator is 0 for '{metric_key}'; division avoided.",
        )

    ratio = ((num_dec * scale_multiplier) / den_dec).quantize(
        DEFAULT_UNIT_PRECISION, rounding=ROUND_HALF_UP
    )
    return MetricCalculation(
        metric_key=metric_key,
        status=MetricStatus.AVAILABLE.value,
        value=ratio,
        numerator_cost=num_dec,
        denominator=den_dec,
        currency=curr,
        note=None,
    )


def calculate_period_unit_economics(
    period_label: str,
    period_type: str,
    currency: str,
    total_cloud_spending: object,
    active_user_allocated_cost: object,
    premium_user_allocated_cost: object,
    api_allocated_cost: object,
    transaction_allocated_cost: object,
    analytics_allocated_cost: object = Decimal("0"),
    unallocated_cloud_cost: object = Decimal("0"),
    active_users: int | float | None = None,
    premium_users: int | float | None = None,
    api_requests: int | float | None = None,
    successful_transactions: int | float | None = None,
    premium_unavailable_reason: str | None = None,
    extra_warnings: list[str] | None = None,
) -> PeriodUnitEconomics:
    """Calculate all five FinOps unit economics metrics for one currency and period."""
    curr = validate_currency_code(currency)
    total_dec = to_decimal(total_cloud_spending)
    if total_dec is None:
        total_dec = Decimal("0.000000")

    unalloc_dec = to_decimal(unallocated_cloud_cost) or Decimal("0.000000")
    active_cost_dec = to_decimal(active_user_allocated_cost)
    prem_cost_dec = to_decimal(premium_user_allocated_cost)
    api_cost_dec = to_decimal(api_allocated_cost)
    tx_cost_dec = to_decimal(transaction_allocated_cost)
    analytics_cost_dec = to_decimal(analytics_allocated_cost)

    cpau = calculate_unit_metric("cost_per_active_user", active_cost_dec, active_users, curr)
    cppu = calculate_unit_metric(
        "cost_per_premium_user",
        prem_cost_dec,
        premium_users,
        curr,
        unavailable_reason=premium_unavailable_reason if prem_cost_dec is None else None,
    )
    cpar = calculate_unit_metric("cost_per_api_request", api_cost_dec, api_requests, curr)
    cpar_1k = calculate_unit_metric(
        "cost_per_1k_api_requests",
        api_cost_dec,
        api_requests,
        curr,
        scale_multiplier=Decimal("1000"),
    )
    cpt = calculate_unit_metric("cost_per_transaction", tx_cost_dec, successful_transactions, curr)

    warnings = list(extra_warnings or [])
    for calc in (cpau, cppu, cpar, cpt):
        if calc.status != MetricStatus.AVAILABLE.value and calc.note:
            warnings.append(calc.note)

    return PeriodUnitEconomics(
        period_label=period_label,
        period_type=period_type,
        currency=curr,
        total_cloud_spending=total_dec,
        active_user_allocated_cost=active_cost_dec,
        premium_user_allocated_cost=prem_cost_dec,
        api_allocated_cost=api_cost_dec,
        transaction_allocated_cost=tx_cost_dec,
        analytics_allocated_cost=analytics_cost_dec,
        unallocated_cloud_cost=unalloc_dec,
        active_users=active_users,
        premium_users=premium_users,
        api_requests=api_requests,
        successful_transactions=successful_transactions,
        cost_per_active_user=cpau,
        cost_per_premium_user=cppu,
        cost_per_api_request=cpar,
        cost_per_1k_api_requests=cpar_1k,
        cost_per_transaction=cpt,
        warnings=warnings,
    )
