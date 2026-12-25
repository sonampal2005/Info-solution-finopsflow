"""
FinOpsFlow — Day 16 (Tasks 1 & 2): Business Activity & FOCUS Billing Loader.

Reuses Day 3 CSV/Parquet readers (`ingestion/`) and Day 15's Common Business
Activity Schema (`ACTIVITY_ARROW_SCHEMA`) to load:
  1. Synthetic or exported business telemetry (`users.csv`, `api_requests.csv`, `transactions.csv`).
  2. Standardized multi-cloud FOCUS 1.0 billing data (`unified_focus.parquet`).
"""

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import sys

import pandas as pd
import pyarrow as pa

DATA_ENGINE_DIR = Path(__file__).resolve().parents[1]
_data_engine_str = str(DATA_ENGINE_DIR)
if not sys.path or sys.path[0] != _data_engine_str:
    if _data_engine_str in sys.path:
        sys.path.remove(_data_engine_str)
    sys.path.insert(0, _data_engine_str)

from ingestion.csv_reader import read_csv_file
from ingestion.parquet_reader import read_parquet_file
from standardization.schema.activity_schema import ACTIVITY_ARROW_SCHEMA


DEFAULT_TELEMETRY_DIR = Path("data/raw/telemetry")
DEFAULT_UNIFIED_FOCUS_PATH = Path("data/standardized/unified/unified_focus.parquet")

REQUIRED_USERS_COLUMNS = {"date", "user_tier", "region", "environment", "active_users", "new_signups"}
REQUIRED_API_COLUMNS = {"date", "provider_name", "service_name", "endpoint", "environment", "request_count"}
REQUIRED_TX_COLUMNS = {"date", "transaction_type", "user_tier", "environment", "successful_transactions", "gross_transaction_value", "currency"}
REQUIRED_FOCUS_COLUMNS = {
    "ProviderName",
    "ServiceName",
    "ServiceCategory",
    "ChargePeriodStart",
    "BillingCurrency",
    "BilledCost",
    "EffectiveCost",
    "x_SourceRecordId",
}


class ActivitySchemaError(ValueError):
    """Raised when a telemetry or billing dataset is missing required columns."""


@dataclass(frozen=True)
class BusinessActivityBundle:
    """Loaded business telemetry tables plus unified schema table and daily driver weights."""

    users_df: pd.DataFrame
    api_requests_df: pd.DataFrame
    transactions_df: pd.DataFrame
    unified_activity_df: pd.DataFrame
    unified_activity_arrow: pa.Table
    daily_driver_weights: dict[str, dict[str, dict[str, float]]]
    source_row_counts: dict[str, int]


def _validate_columns(df: pd.DataFrame, required: set[str], label: str) -> None:
    missing = sorted(required - set(df.columns))
    if missing:
        raise ActivitySchemaError(f"{label} missing required columns: {missing}")


def _parse_activity_dates(df: pd.DataFrame, label: str) -> pd.Series:
    parsed = pd.to_datetime(df["date"], errors="coerce", format="%Y-%m-%d")
    if parsed.isna().any():
        bad_idx = df.index[parsed.isna()].tolist()[:5]
        raise ActivitySchemaError(f"{label} has invalid 'date' values at rows {bad_idx}")
    return parsed.dt.date


def _to_decimal_4(value: float | int) -> Decimal:
    return Decimal(str(round(float(value), 4)))


def _build_unified_activity_df(
    users_df: pd.DataFrame,
    api_df: pd.DataFrame,
    tx_df: pd.DataFrame,
) -> pd.DataFrame:
    """Normalize users, api_requests, and transactions into the Day 15 Common Business Activity Schema."""
    records: list[dict[str, object]] = []

    for row in users_df.itertuples(index=False):
        act_date = row.activity_date
        act_month = act_date.strftime("%Y-%m")
        metric_name = "premium_users" if str(row.user_tier).strip().lower() == "premium" else "active_users"
        records.append(
            {
                "activity_date": act_date,
                "activity_month": act_month,
                "activity_domain": "users",
                "activity_metric": metric_name,
                "metric_value": _to_decimal_4(row.active_users),
                "metric_unit": "users",
                "provider_name": None,
                "service_name": None,
                "segment": f"{row.user_tier}:{row.region}",
                "environment": str(row.environment).strip(),
                "source_file": "users.csv",
            }
        )

    for row in api_df.itertuples(index=False):
        act_date = row.activity_date
        records.append(
            {
                "activity_date": act_date,
                "activity_month": act_date.strftime("%Y-%m"),
                "activity_domain": "api_requests",
                "activity_metric": "api_requests",
                "metric_value": _to_decimal_4(row.request_count),
                "metric_unit": "requests",
                "provider_name": str(row.provider_name).strip(),
                "service_name": str(row.service_name).strip(),
                "segment": str(row.endpoint).strip(),
                "environment": str(row.environment).strip(),
                "source_file": "api_requests.csv",
            }
        )

    for row in tx_df.itertuples(index=False):
        act_date = row.activity_date
        records.append(
            {
                "activity_date": act_date,
                "activity_month": act_date.strftime("%Y-%m"),
                "activity_domain": "transactions",
                "activity_metric": "successful_transactions",
                "metric_value": _to_decimal_4(row.successful_transactions),
                "metric_unit": "transactions",
                "provider_name": None,
                "service_name": None,
                "segment": f"{row.transaction_type}:{row.user_tier}",
                "environment": str(row.environment).strip(),
                "source_file": "transactions.csv",
            }
        )

    return pd.DataFrame(records)


def _compute_daily_driver_weights(
    users_df: pd.DataFrame,
    api_df: pd.DataFrame,
    tx_df: pd.DataFrame,
) -> dict[str, dict[str, dict[str, float]]]:
    """
    Build per-date Business Unit activity volume maps used by proportional shared-cost rules:
      - `api_requests_by_bu`: maps /v1/compute/analytics -> Data & Analytics, others -> Core Platform & API
      - `transactions_by_bu`: maps report_export -> Data & Analytics, checkout/subscription_renewal -> Commerce & Checkout
      - `active_users_by_tier`: maps user_tier -> daily active_users (for tier reporting)
    """
    weights: dict[str, dict[str, dict[str, float]]] = {
        "api_requests_by_bu": {},
        "transactions_by_bu": {},
        "active_users_by_tier": {},
    }

    for row in api_df.itertuples(index=False):
        d_key = row.activity_date.isoformat()
        bu = "Data & Analytics" if str(row.endpoint).strip() == "/v1/compute/analytics" else "Core Platform & API"
        day_map = weights["api_requests_by_bu"].setdefault(d_key, {})
        day_map[bu] = day_map.get(bu, 0.0) + float(row.request_count)

    for row in tx_df.itertuples(index=False):
        d_key = row.activity_date.isoformat()
        bu = "Data & Analytics" if str(row.transaction_type).strip() == "report_export" else "Commerce & Checkout"
        day_map = weights["transactions_by_bu"].setdefault(d_key, {})
        day_map[bu] = day_map.get(bu, 0.0) + float(row.successful_transactions)

    for row in users_df.itertuples(index=False):
        d_key = row.activity_date.isoformat()
        tier = f"{str(row.user_tier).strip().title()} Tier"
        day_map = weights["active_users_by_tier"].setdefault(d_key, {})
        day_map[tier] = day_map.get(tier, 0.0) + float(row.active_users)

    return weights


def load_business_activities(telemetry_dir: str | Path = DEFAULT_TELEMETRY_DIR) -> BusinessActivityBundle:
    """
    Load users.csv, api_requests.csv, and transactions.csv using Pandas (via Day 3 reader),
    normalize them to the Common Business Activity Schema, and compute daily driver weights.
    """
    base_dir = Path(telemetry_dir)
    users_raw = read_csv_file(base_dir / "users.csv").dataframe
    api_raw = read_csv_file(base_dir / "api_requests.csv").dataframe
    tx_raw = read_csv_file(base_dir / "transactions.csv").dataframe

    _validate_columns(users_raw, REQUIRED_USERS_COLUMNS, "users.csv")
    _validate_columns(api_raw, REQUIRED_API_COLUMNS, "api_requests.csv")
    _validate_columns(tx_raw, REQUIRED_TX_COLUMNS, "transactions.csv")

    users_df = users_raw.copy()
    api_df = api_raw.copy()
    tx_df = tx_raw.copy()

    users_df["activity_date"] = _parse_activity_dates(users_df, "users.csv")
    api_df["activity_date"] = _parse_activity_dates(api_df, "api_requests.csv")
    tx_df["activity_date"] = _parse_activity_dates(tx_df, "transactions.csv")

    for col in ("active_users", "new_signups"):
        users_df[col] = pd.to_numeric(users_df[col], errors="raise")
    api_df["request_count"] = pd.to_numeric(api_df["request_count"], errors="raise")
    tx_df["successful_transactions"] = pd.to_numeric(tx_df["successful_transactions"], errors="raise")
    tx_df["gross_transaction_value"] = pd.to_numeric(tx_df["gross_transaction_value"], errors="raise")

    unified_df = _build_unified_activity_df(users_df, api_df, tx_df)
    unified_arrow = pa.Table.from_pandas(unified_df, schema=ACTIVITY_ARROW_SCHEMA, preserve_index=False)
    driver_weights = _compute_daily_driver_weights(users_df, api_df, tx_df)

    return BusinessActivityBundle(
        users_df=users_df,
        api_requests_df=api_df,
        transactions_df=tx_df,
        unified_activity_df=unified_df,
        unified_activity_arrow=unified_arrow,
        daily_driver_weights=driver_weights,
        source_row_counts={
            "users.csv": len(users_df),
            "api_requests.csv": len(api_df),
            "transactions.csv": len(tx_df),
            "unified_activity": len(unified_df),
        },
    )


def load_standardized_focus_billing(
    parquet_path: str | Path = DEFAULT_UNIFIED_FOCUS_PATH,
) -> pd.DataFrame:
    """
    Load the standardized FOCUS 1.0 unified billing dataset and derive UTC `billing_date`
    and `billing_month` columns for daily business-activity joining.
    """
    dataset = read_parquet_file(parquet_path)
    df = dataset.dataframe.copy()
    _validate_columns(df, REQUIRED_FOCUS_COLUMNS, str(parquet_path))

    charge_ts = pd.to_datetime(df["ChargePeriodStart"], utc=True)
    df["billing_date"] = charge_ts.dt.date
    df["billing_month"] = charge_ts.dt.strftime("%Y-%m")
    return df
