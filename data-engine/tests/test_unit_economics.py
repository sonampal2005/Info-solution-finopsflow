"""
FinOpsFlow — Day 17 (Task 8): Unit Economics Engine Automated Test Suite.

Covers all required calculation, edge-case, currency, aggregation, and
manual hand-verified mathematical scenarios.
"""

from datetime import date
from decimal import Decimal
import math
from pathlib import Path
import sys

import pandas as pd
import pytest

DATA_ENGINE_DIR = Path(__file__).resolve().parents[1]
if str(DATA_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(DATA_ENGINE_DIR))

from unit_economics.aggregator import (
    API_BUSINESS_UNIT,
    ANALYTICS_BUSINESS_UNIT,
    PREMIUM_BUSINESS_UNIT,
    TRANSACTION_BUSINESS_UNIT,
    compute_unit_economics,
)
from unit_economics.calculator import calculate_unit_metric
from unit_economics.metrics import MetricStatus, MixedCurrencyError, ensure_single_currency
from unit_economics.report_generator import generate_unit_economics_report, run_unit_economics_pipeline


def _make_alloc_rows(rows: list[dict[str, object]]) -> pd.DataFrame:
    defaults = {
        "allocation_id": None,
        "source_record_id": "src-1",
        "billing_date": date(2026, 12, 1),
        "billing_month": "2026-12",
        "provider_name": "AWS",
        "billing_account_id": "111122223333",
        "service_name": "AWSLambda",
        "service_category": "Compute",
        "resource_id": "r-1",
        "billing_currency": "INR",
        "rule_id": "rule-1",
        "business_unit": API_BUSINESS_UNIT,
        "allocation_strategy": "direct_attribution",
        "allocation_driver": "direct",
        "allocation_weight": 1.0,
        "source_billed_cost": Decimal("100.000000"),
        "source_effective_cost": Decimal("100.000000"),
        "allocated_billed_cost": Decimal("100.000000"),
        "allocated_effective_cost": Decimal("100.000000"),
        "is_shared_cost": False,
        "is_unallocated": False,
    }
    built = []
    for idx, r in enumerate(rows):
        merged = {**defaults, **r}
        if merged["allocation_id"] is None:
            merged["allocation_id"] = f"alloc-{idx}"
        built.append(merged)
    return pd.DataFrame(built)


def _make_users(rows: list[dict[str, object]]) -> pd.DataFrame:
    return pd.DataFrame(rows)


def _make_api(rows: list[dict[str, object]]) -> pd.DataFrame:
    return pd.DataFrame(rows)


def _make_tx(rows: list[dict[str, object]]) -> pd.DataFrame:
    return pd.DataFrame(rows)


def test_normal_valid_billing_and_activity_manual_reconciliation() -> None:
    """Validate manual math: 100,000 total (40k API + 20k Tx + 15k Premium + 25k Analytics)."""
    alloc_df = _make_alloc_rows(
        [
            {"business_unit": API_BUSINESS_UNIT, "allocated_effective_cost": Decimal("40000.000000")},
            {"business_unit": TRANSACTION_BUSINESS_UNIT, "allocated_effective_cost": Decimal("20000.000000")},
            {"business_unit": PREMIUM_BUSINESS_UNIT, "allocated_effective_cost": Decimal("15000.000000")},
            {"business_unit": ANALYTICS_BUSINESS_UNIT, "allocated_effective_cost": Decimal("25000.000000")},
        ]
    )
    users_df = _make_users(
        [
            {"date": "2026-12-01", "user_tier": "free", "active_users": 7500},
            {"date": "2026-12-01", "user_tier": "premium", "active_users": 2500},
        ]
    )
    api_df = _make_api([{"date": "2026-12-01", "request_count": 500000}])
    tx_df = _make_tx([{"date": "2026-12-01", "successful_transactions": 20000}])

    res = compute_unit_economics(alloc_df, users_df, api_df, tx_df)
    ov = res.overall_metrics[0]

    assert ov.total_cloud_spending == Decimal("100000.000000")
    assert ov.cost_per_active_user.value == Decimal("10.000000")       # 100,000 / 10,000
    assert ov.cost_per_premium_user.value == Decimal("6.000000")       # 15,000 / 2,500
    assert ov.cost_per_api_request.value == Decimal("0.080000")        # 40,000 / 500,000
    assert ov.cost_per_1k_api_requests.value == Decimal("80.000000")
    assert ov.cost_per_transaction.value == Decimal("1.000000")        # 20,000 / 20,000


def test_zero_denominators_handled_safely() -> None:
    """Zero active users, zero premium users, zero API requests, and zero transactions never raise."""
    alloc_df = _make_alloc_rows(
        [
            {"business_unit": API_BUSINESS_UNIT, "allocated_effective_cost": Decimal("500.000000")},
            {"business_unit": TRANSACTION_BUSINESS_UNIT, "allocated_effective_cost": Decimal("250.000000")},
            {"business_unit": PREMIUM_BUSINESS_UNIT, "allocated_effective_cost": Decimal("100.000000")},
        ]
    )
    users_df = _make_users([{"date": "2026-12-01", "user_tier": "premium", "active_users": 0}])
    api_df = _make_api([{"date": "2026-12-01", "request_count": 0}])
    tx_df = _make_tx([{"date": "2026-12-01", "successful_transactions": 0}])

    res = compute_unit_economics(alloc_df, users_df, api_df, tx_df)
    day = res.daily_metrics[0]

    assert day.cost_per_active_user.status == MetricStatus.ZERO_DENOMINATOR.value
    assert day.cost_per_active_user.value is None
    assert day.cost_per_premium_user.status == MetricStatus.ZERO_DENOMINATOR.value
    assert day.cost_per_api_request.status == MetricStatus.ZERO_DENOMINATOR.value
    assert day.cost_per_transaction.status == MetricStatus.ZERO_DENOMINATOR.value
    assert res.diagnostics.invalid_denominators_count == 3


def test_missing_activity_and_missing_billing_dates() -> None:
    """Billing date with no activity and activity date with no billing are both flagged cleanly."""
    alloc_df = _make_alloc_rows(
        [
            {"billing_date": date(2026, 12, 1), "allocated_effective_cost": Decimal("1000.000000")},
            {"billing_date": date(2026, 12, 2), "allocation_id": "a2", "allocated_effective_cost": Decimal("1500.000000")},
        ]
    )
    users_df = _make_users(
        [
            {"date": "2026-12-01", "user_tier": "free", "active_users": 100},
            {"date": "2026-12-03", "user_tier": "free", "active_users": 120},
        ]
    )
    api_df = _make_api([{"date": "2026-12-01", "request_count": 1000}])
    tx_df = _make_tx([{"date": "2026-12-01", "successful_transactions": 50}])

    res = compute_unit_economics(alloc_df, users_df, api_df, tx_df)
    assert res.diagnostics.missing_activity_dates == ["2026-12-02"]
    assert res.diagnostics.missing_billing_dates == ["2026-12-03"]
    day2 = [d for d in res.daily_metrics if d.period_label == "2026-12-02"][0]
    assert day2.cost_per_active_user.status == MetricStatus.UNAVAILABLE.value
    assert day2.cost_per_premium_user.status == MetricStatus.UNAVAILABLE.value


def test_duplicate_billing_records_deduplicated() -> None:
    """Duplicate allocation_id rows are deduplicated so costs are never double-counted."""
    alloc_df = _make_alloc_rows(
        [
            {"allocation_id": "dup-1", "business_unit": API_BUSINESS_UNIT, "allocated_effective_cost": Decimal("600.000000")},
            {"allocation_id": "dup-1", "business_unit": API_BUSINESS_UNIT, "allocated_effective_cost": Decimal("600.000000")},
        ]
    )
    users_df = _make_users([{"date": "2026-12-01", "user_tier": "free", "active_users": 100}])
    api_df = _make_api([{"date": "2026-12-01", "request_count": 1000}])
    tx_df = _make_tx([{"date": "2026-12-01", "successful_transactions": 20}])

    res = compute_unit_economics(alloc_df, users_df, api_df, tx_df)
    assert res.diagnostics.duplicate_billing_rows_dropped == 1
    assert res.overall_metrics[0].total_cloud_spending == Decimal("600.000000")


def test_multiple_currencies_isolated_and_guard_raises() -> None:
    """Separate currency outputs are produced for INR and USD; mixing them raises MixedCurrencyError."""
    with pytest.raises(MixedCurrencyError):
        ensure_single_currency(["INR", "USD"])

    alloc_df = _make_alloc_rows(
        [
            {"allocation_id": "c1", "billing_currency": "INR", "business_unit": API_BUSINESS_UNIT, "allocated_effective_cost": Decimal("1000.000000")},
            {"allocation_id": "c2", "billing_currency": "USD", "business_unit": API_BUSINESS_UNIT, "allocated_effective_cost": Decimal("250.000000")},
        ]
    )
    users_df = _make_users([{"date": "2026-12-01", "user_tier": "free", "active_users": 100}])
    api_df = _make_api([{"date": "2026-12-01", "request_count": 1000}])
    tx_df = _make_tx([{"date": "2026-12-01", "successful_transactions": 10}])

    res = compute_unit_economics(alloc_df, users_df, api_df, tx_df)
    assert res.diagnostics.currencies_detected == ["INR", "USD"]
    assert res.diagnostics.unsupported_currency_conversion_note is not None
    by_curr = {o.currency: o for o in res.overall_metrics}
    assert by_curr["INR"].total_cloud_spending == Decimal("1000.000000")
    assert by_curr["USD"].total_cloud_spending == Decimal("250.000000")


def test_multi_day_and_multi_month_monthly_aggregation_rule() -> None:
    """
    Monthly cost per active user must divide monthly allocated cost by monthly user denominator
    (not average daily ratios, and not sum DAU into fake unique MAU).
    """
    # Month 1 (2026-11): Day 1 cost=100, DAU=10 (ratio=10); Day 2 cost=300, DAU=10 (ratio=30).
    # True monthly cost/avg_DAU = 400 / 10 = 40.00 (NOT avg(10,30)=20 and NOT 400/20=20!).
    # Month 2 (2026-12): Cost=600, DAU=20 -> 600 / 20 = 30.00.
    alloc_df = _make_alloc_rows(
        [
            {"allocation_id": "m1", "billing_date": date(2026, 11, 1), "billing_month": "2026-11", "allocated_effective_cost": Decimal("100.000000")},
            {"allocation_id": "m2", "billing_date": date(2026, 11, 2), "billing_month": "2026-11", "allocated_effective_cost": Decimal("300.000000")},
            {"allocation_id": "m3", "billing_date": date(2026, 12, 1), "billing_month": "2026-12", "allocated_effective_cost": Decimal("600.000000")},
        ]
    )
    users_df = _make_users(
        [
            {"date": "2026-11-01", "user_tier": "free", "active_users": 10},
            {"date": "2026-11-02", "user_tier": "free", "active_users": 10},
            {"date": "2026-12-01", "user_tier": "free", "active_users": 20},
        ]
    )
    api_df = _make_api(
        [
            {"date": "2026-11-01", "request_count": 100},
            {"date": "2026-11-02", "request_count": 300},
            {"date": "2026-12-01", "request_count": 600},
        ]
    )
    tx_df = _make_tx([])

    res = compute_unit_economics(alloc_df, users_df, api_df, tx_df)
    by_month = {m.period_label: m for m in res.monthly_metrics}
    assert by_month["2026-11"].cost_per_active_user.value == Decimal("40.000000")
    assert by_month["2026-11"].cost_per_api_request.value == Decimal("1.000000")
    assert by_month["2026-12"].cost_per_active_user.value == Decimal("30.000000")


def test_empty_datasets_and_invalid_cost_values(tmp_path: Path) -> None:
    """Empty datasets produce an empty report safely; invalid/NaN/Inf costs are excluded and logged."""
    empty_df = pd.DataFrame(columns=["allocation_id", "billing_date", "billing_currency", "business_unit", "allocated_effective_cost", "is_unallocated"])
    empty_res = compute_unit_economics(empty_df, pd.DataFrame(), pd.DataFrame(), pd.DataFrame())
    report_payload = generate_unit_economics_report(empty_res, output_dir=tmp_path)
    assert report_payload["report_status"] == "empty"

    # Invalid cost rows skipped cleanly
    dirty_alloc = _make_alloc_rows(
        [
            {"allocation_id": "v1", "allocated_effective_cost": Decimal("500.000000")},
            {"allocation_id": "v2", "allocated_effective_cost": "not-a-number"},
            {"allocation_id": "v3", "allocated_effective_cost": math.nan},
            {"allocation_id": "v4", "allocated_effective_cost": float("inf")},
        ]
    )
    users_df = _make_users([{"date": "2026-12-01", "user_tier": "free", "active_users": 50}])
    res = compute_unit_economics(dirty_alloc, users_df, pd.DataFrame(), pd.DataFrame())
    assert res.diagnostics.invalid_cost_rows_skipped == 3
    assert res.overall_metrics[0].total_cloud_spending == Decimal("500.000000")
    assert res.overall_metrics[0].cost_per_active_user.value == Decimal("10.000000")

    bad_metric = calculate_unit_metric("cost_per_active_user", "bad", 10, "INR")
    assert bad_metric.status == MetricStatus.INVALID_INPUT.value


def test_end_to_end_pipeline_on_actual_project_data(tmp_path: Path) -> None:
    """End-to-end Day 15 -> Day 16 -> Day 17 run on actual repo sample data reconciles exactly."""
    payload = run_unit_economics_pipeline(output_dir=tmp_path, refresh_allocation=False)
    assert payload["report_status"] == "success"
    ov = payload["overall_summary"][0]
    assert ov["currency"] == "INR"
    assert ov["total_cloud_spending"] == "476250.39"
    assert ov["api_allocated_cost"] == "178803.12"
    assert ov["transaction_allocated_cost"] == "73354.83"
    assert ov["cost_per_premium_user"] is None
    assert ov["cost_per_premium_user_status"] == "unavailable"
    assert len(payload["daily_analysis"]) == 14
    assert len(payload["monthly_analysis"]) == 1
    assert (tmp_path / "unit_economics_report.json").exists()
    assert (tmp_path / "daily_unit_economics.csv").exists()
    assert (tmp_path / "monthly_unit_economics.csv").exists()
    assert (tmp_path / "unit_economics_summary.md").exists()
