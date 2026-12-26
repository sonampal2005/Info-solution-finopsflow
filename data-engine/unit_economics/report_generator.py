"""
FinOpsFlow — Day 17 (Tasks 7 & 9): Unit Economics Summary Report & End-to-End Runner.

Connects the complete Day 15 -> Day 16 -> Day 17 pipeline:
  Billing Data -> FOCUS Standardized Data -> Cost Allocation -> Business Activity Data
  -> Unit Economics Engine -> Daily/Monthly Metrics -> JSON, CSV & Markdown Reports.
"""

from dataclasses import asdict
import json
from pathlib import Path
import sys

import pandas as pd

DATA_ENGINE_DIR = Path(__file__).resolve().parents[1]
_data_engine_str = str(DATA_ENGINE_DIR)
if not sys.path or sys.path[0] != _data_engine_str:
    if _data_engine_str in sys.path:
        sys.path.remove(_data_engine_str)
    sys.path.insert(0, _data_engine_str)

from allocation.activity_loader import DEFAULT_TELEMETRY_DIR, load_business_activities
from allocation.allocation_service import DEFAULT_ALLOCATED_DIR, run_cost_allocation
from unit_economics.aggregator import (
    DEFAULT_ALLOCATED_FOCUS_PATH,
    UnitEconomicsAggregationResult,
    compute_unit_economics,
    load_allocated_billing_for_unit_economics,
)
from unit_economics.metrics import UNIT_ECONOMICS_METRICS


DEFAULT_UNIT_ECON_OUTPUT_DIR = Path("data/standardized/unit_economics")


def _format_markdown_report(
    agg_result: UnitEconomicsAggregationResult,
    activity_counts: dict[str, int],
) -> str:
    """Render a concise, readable Markdown report from UnitEconomicsAggregationResult."""
    lines: list[str] = [
        "# FinOpsFlow — Unit Economics Summary Report (Day 17)",
        "",
        "## 1. Overall Summary & Unit Economics (By Currency)",
        "",
    ]

    for ov in agg_result.overall_metrics:
        flat = ov.to_flat_dict()
        lines.extend(
            [
                f"### Currency: `{ov.currency}`",
                "",
                "| Metric | Value | Status / Notes |",
                "|---|---:|---|",
                f"| Total Cloud Spending | {flat['total_cloud_spending']} {ov.currency} | Deduplicated Day 16 EffectiveCost |",
                f"| Platform Active-User Cost | {flat['active_user_allocated_cost']} {ov.currency} | Core + Commerce + Analytics (excl. unallocated) |",
                f"| API Allocated Cost (`Core Platform & API`) | {flat['api_allocated_cost']} {ov.currency} | Numerator for Cost per API Request |",
                f"| Commerce Allocated Cost (`Commerce & Checkout`) | {flat['transaction_allocated_cost']} {ov.currency} | Numerator for Cost per Transaction |",
                f"| Analytics Allocated Cost (`Data & Analytics`) | {flat['analytics_allocated_cost']} {ov.currency} | Analytics compute, SQL & storage |",
                f"| Avg Daily Active Users | {flat['active_users']} | Avg daily DAU (monthly unique user_id absent) |",
                f"| Avg Daily Premium Users | {flat['premium_users']} | Avg daily premium DAU |",
                f"| Total API Requests | {flat['api_requests']} | Sum across window |",
                f"| Total Successful Transactions | {flat['successful_transactions']} | Sum across window |",
                f"| Cost per Active User | {flat['cost_per_active_user'] or 'Unavailable'} | `{flat['cost_per_active_user_status']}` |",
                f"| Cost per Premium User | {flat['cost_per_premium_user'] or 'Unavailable'} | `{flat['cost_per_premium_user_status']}` |",
                f"| Cost per API Request | {flat['cost_per_api_request'] or 'Unavailable'} | `{flat['cost_per_api_request_status']}` |",
                f"| Cost per 1,000 API Requests | {flat['cost_per_1k_api_requests'] or 'Unavailable'} | `{flat['cost_per_api_request_status']}` |",
                f"| Cost per Transaction | {flat['cost_per_transaction'] or 'Unavailable'} | `{flat['cost_per_transaction_status']}` |",
                "",
            ]
        )

    lines.extend(
        [
            "## 2. Monthly Unit Economics",
            "",
            "| Month | Currency | Total Cost | Avg DAU | API Requests | Transactions | Cost/User | Cost/1k API | Cost/Tx |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for m in agg_result.monthly_metrics:
        f = m.to_flat_dict()
        lines.append(
            f"| {f['period_label']} | {f['currency']} | {f['total_cloud_spending']} | "
            f"{f['active_users']} | {f['api_requests']} | {f['successful_transactions']} | "
            f"{f['cost_per_active_user'] or 'N/A'} | {f['cost_per_1k_api_requests'] or 'N/A'} | {f['cost_per_transaction'] or 'N/A'} |"
        )

    lines.extend(
        [
            "",
            "## 3. Daily Unit Economics",
            "",
            "| Date | Currency | Total Cost | Active Users | API Requests | Transactions | Cost/User | Cost/1k API | Cost/Tx |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for d in agg_result.daily_metrics:
        f = d.to_flat_dict()
        lines.append(
            f"| {f['period_label']} | {f['currency']} | {f['total_cloud_spending']} | "
            f"{f['active_users']} | {f['api_requests']} | {f['successful_transactions']} | "
            f"{f['cost_per_active_user'] or 'N/A'} | {f['cost_per_1k_api_requests'] or 'N/A'} | {f['cost_per_transaction'] or 'N/A'} |"
        )

    diag = agg_result.diagnostics
    lines.extend(
        [
            "",
            "## 4. Allocation Assumptions & Data Quality",
            "",
            f"- **Telemetry Rows Loaded:** `{activity_counts}`",
            f"- **Duplicate Billing Rows Dropped:** `{diag.duplicate_billing_rows_dropped}`",
            f"- **Invalid Cost Rows Skipped:** `{diag.invalid_cost_rows_skipped}`",
            f"- **Unallocated Cost by Currency:** `{diag.unallocated_cloud_cost_by_currency}`",
            f"- **Missing Activity Dates:** `{diag.missing_activity_dates}`",
            f"- **Missing Billing Dates:** `{diag.missing_billing_dates}`",
            f"- **Invalid / Zero Denominators:** `{diag.invalid_denominators_count}`",
            "",
            "### Assumptions",
        ]
    )
    for assumption in agg_result.allocation_assumptions:
        lines.append(f"- {assumption}")

    if diag.calculation_warnings:
        lines.extend(["", "### Warnings"])
        for warn in diag.calculation_warnings:
            lines.append(f"- {warn}")

    return "\n".join(lines) + "\n"


def generate_unit_economics_report(
    agg_result: UnitEconomicsAggregationResult,
    activity_counts: dict[str, int] | None = None,
    output_dir: str | Path = DEFAULT_UNIT_ECON_OUTPUT_DIR,
) -> dict[str, object]:
    """Export JSON, daily/monthly CSV, and Markdown unit economics reports."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    daily_rows = [d.to_flat_dict() for d in agg_result.daily_metrics]
    monthly_rows = [m.to_flat_dict() for m in agg_result.monthly_metrics]
    overall_rows = [o.to_flat_dict() for o in agg_result.overall_metrics]

    daily_csv_path = out_dir / "daily_unit_economics.csv"
    monthly_csv_path = out_dir / "monthly_unit_economics.csv"
    json_path = out_dir / "unit_economics_report.json"
    md_path = out_dir / "unit_economics_summary.md"

    pd.DataFrame(daily_rows).to_csv(daily_csv_path, index=False)
    pd.DataFrame(monthly_rows).to_csv(monthly_csv_path, index=False)

    md_text = _format_markdown_report(agg_result, activity_counts or {})
    md_path.write_text(md_text, encoding="utf-8")

    payload: dict[str, object] = {
        "report_status": "success" if agg_result.overall_metrics else "empty",
        "metric_definitions": {
            k: {
                "display_name": v.display_name,
                "formula": v.formula,
                "numerator_rule": v.numerator_rule,
                "denominator_rule": v.denominator_rule,
            }
            for k, v in UNIT_ECONOMICS_METRICS.items()
        },
        "overall_summary": overall_rows,
        "monthly_analysis": monthly_rows,
        "daily_analysis": daily_rows,
        "data_quality": asdict(agg_result.diagnostics),
        "allocation_assumptions": agg_result.allocation_assumptions,
        "outputs": {
            "json_report": str(json_path),
            "daily_csv": str(daily_csv_path),
            "monthly_csv": str(monthly_csv_path),
            "markdown_summary": str(md_path),
        },
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def run_unit_economics_pipeline(
    telemetry_dir: str | Path = DEFAULT_TELEMETRY_DIR,
    allocated_parquet_path: str | Path = DEFAULT_ALLOCATED_FOCUS_PATH,
    output_dir: str | Path = DEFAULT_UNIT_ECON_OUTPUT_DIR,
    refresh_allocation: bool = True,
) -> dict[str, object]:
    """
    Execute the complete Day 15 -> Day 16 -> Day 17 workflow on actual project datasets.
    """
    if refresh_allocation:
        run_cost_allocation(
            telemetry_dir=telemetry_dir,
            output_dir=Path(allocated_parquet_path).parent if allocated_parquet_path else DEFAULT_ALLOCATED_DIR,
        )

    activity_bundle = load_business_activities(telemetry_dir)
    allocated_df = load_allocated_billing_for_unit_economics(allocated_parquet_path)

    agg_result = compute_unit_economics(
        allocated_df=allocated_df,
        users_df=activity_bundle.users_df,
        api_requests_df=activity_bundle.api_requests_df,
        transactions_df=activity_bundle.transactions_df,
    )
    return generate_unit_economics_report(
        agg_result=agg_result,
        activity_counts=activity_bundle.source_row_counts,
        output_dir=output_dir,
    )


if __name__ == "__main__":
    summary = run_unit_economics_pipeline()
    print(json.dumps(summary, indent=2))
