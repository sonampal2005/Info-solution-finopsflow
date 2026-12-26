"""
FinOpsFlow — Day 17: Unit Economics Engine Package.
"""

from unit_economics.aggregator import (
    UnitEconomicsAggregationResult,
    compute_unit_economics,
    load_allocated_billing_for_unit_economics,
)
from unit_economics.calculator import (
    MetricCalculation,
    PeriodUnitEconomics,
    calculate_period_unit_economics,
    calculate_unit_metric,
)
from unit_economics.metrics import (
    DEFAULT_COST_PRECISION,
    DEFAULT_UNIT_PRECISION,
    MetricDefinition,
    MetricStatus,
    MixedCurrencyError,
    UNIT_ECONOMICS_METRICS,
    ensure_single_currency,
    to_decimal,
)
from unit_economics.report_generator import (
    generate_unit_economics_report,
    run_unit_economics_pipeline,
)

__all__ = [
    "DEFAULT_COST_PRECISION",
    "DEFAULT_UNIT_PRECISION",
    "MetricCalculation",
    "MetricDefinition",
    "MetricStatus",
    "MixedCurrencyError",
    "PeriodUnitEconomics",
    "UNIT_ECONOMICS_METRICS",
    "UnitEconomicsAggregationResult",
    "calculate_period_unit_economics",
    "calculate_unit_metric",
    "compute_unit_economics",
    "ensure_single_currency",
    "generate_unit_economics_report",
    "load_allocated_billing_for_unit_economics",
    "run_unit_economics_pipeline",
    "to_decimal",
]
