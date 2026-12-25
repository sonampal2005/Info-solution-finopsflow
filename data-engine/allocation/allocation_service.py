"""
FinOpsFlow — Day 16: Cost Allocation Pipeline Orchestrator & CLI.

Connects:
  1. Business activity loader (`users.csv`, `api_requests.csv`, `transactions.csv`)
  2. Unified FOCUS 1.0 billing Parquet (`unified_focus.parquet`)
  3. Cost allocation engine + Decimal reconciliation validator

Outputs:
  - data/standardized/allocated/allocated_focus.parquet
  - data/standardized/allocated/business_activity.parquet
  - data/standardized/allocated/allocation_validation_report.json
"""

import json
from pathlib import Path
import sys

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

DATA_ENGINE_DIR = Path(__file__).resolve().parents[1]
_data_engine_str = str(DATA_ENGINE_DIR)
if not sys.path or sys.path[0] != _data_engine_str:
    if _data_engine_str in sys.path:
        sys.path.remove(_data_engine_str)
    sys.path.insert(0, _data_engine_str)

from allocation.activity_loader import (
    DEFAULT_TELEMETRY_DIR,
    DEFAULT_UNIFIED_FOCUS_PATH,
    load_business_activities,
    load_standardized_focus_billing,
)
from allocation.cost_allocator import AllocationValidationReport, allocate_cloud_costs


DEFAULT_ALLOCATED_DIR = Path("data/standardized/allocated")

ALLOCATED_FOCUS_SCHEMA = pa.schema(
    [
        pa.field("allocation_id", pa.string(), nullable=False),
        pa.field("source_record_id", pa.string(), nullable=False),
        pa.field("billing_date", pa.date32(), nullable=False),
        pa.field("billing_month", pa.string(), nullable=False),
        pa.field("provider_name", pa.string(), nullable=False),
        pa.field("billing_account_id", pa.string(), nullable=False),
        pa.field("service_name", pa.string(), nullable=False),
        pa.field("service_category", pa.string(), nullable=False),
        pa.field("resource_id", pa.string(), nullable=False),
        pa.field("billing_currency", pa.string(), nullable=False),
        pa.field("rule_id", pa.string(), nullable=False),
        pa.field("business_unit", pa.string(), nullable=False),
        pa.field("allocation_strategy", pa.string(), nullable=False),
        pa.field("allocation_driver", pa.string(), nullable=False),
        pa.field("allocation_weight", pa.float64(), nullable=False),
        pa.field("source_billed_cost", pa.decimal128(18, 6), nullable=False),
        pa.field("source_effective_cost", pa.decimal128(18, 6), nullable=False),
        pa.field("allocated_billed_cost", pa.decimal128(18, 6), nullable=False),
        pa.field("allocated_effective_cost", pa.decimal128(18, 6), nullable=False),
        pa.field("is_shared_cost", pa.bool_(), nullable=False),
        pa.field("is_unallocated", pa.bool_(), nullable=False),
    ]
)


def run_cost_allocation(
    telemetry_dir: str | Path = DEFAULT_TELEMETRY_DIR,
    focus_parquet_path: str | Path = DEFAULT_UNIFIED_FOCUS_PATH,
    output_dir: str | Path = DEFAULT_ALLOCATED_DIR,
) -> dict[str, object]:
    """Execute Day 16 business activity integration, cost allocation, and validation export."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    activity_bundle = load_business_activities(telemetry_dir)
    focus_df = load_standardized_focus_billing(focus_parquet_path)
    result = allocate_cloud_costs(focus_df, activity_bundle)

    allocated_path = out_dir / "allocated_focus.parquet"
    activity_path = out_dir / "business_activity.parquet"
    report_path = out_dir / "allocation_validation_report.json"

    allocated_table = pa.Table.from_pandas(
        result.allocated_df, schema=ALLOCATED_FOCUS_SCHEMA, preserve_index=False
    )
    pq.write_table(allocated_table, allocated_path, compression="snappy")
    pq.write_table(activity_bundle.unified_activity_arrow, activity_path, compression="snappy")

    summary = {
        "telemetry_row_counts": activity_bundle.source_row_counts,
        "outputs": {
            "allocated_focus_parquet": str(allocated_path),
            "allocated_parquet_bytes": allocated_path.stat().st_size,
            "business_activity_parquet": str(activity_path),
            "business_activity_parquet_bytes": activity_path.stat().st_size,
            "validation_report_json": str(report_path),
        },
        "validation_report": result.report.to_dict(),
    }
    report_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    report = run_cost_allocation()
    print(json.dumps(report, indent=2))
