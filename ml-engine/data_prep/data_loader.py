"""
FinOpsFlow: Historical Cloud Billing Loader for ML Anomaly Data Preparation.

Reuses existing `data-engine` DuckDB (`database.duckdb_connection`) and Parquet
(`ingestion.parquet_reader`) modules to load historical AWS and Azure spending
records without duplicating ingestion logic.
"""

from pathlib import Path
import sys

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_ENGINE_DIR = REPO_ROOT / "data-engine"

_de_str = str(DATA_ENGINE_DIR)
if not sys.path or sys.path[0] != _de_str:
    if _de_str in sys.path:
        sys.path.remove(_de_str)
    sys.path.insert(0, _de_str)

from database.duckdb_connection import DEFAULT_DB_PATH, get_duckdb_connection  # noqa: E402
from ingestion.parquet_reader import read_parquet_file  # noqa: E402


DEFAULT_UNIFIED_FOCUS_PATH = REPO_ROOT / "data" / "standardized" / "unified" / "unified_focus.parquet"

REQUIRED_SOURCE_COLUMNS = {
    "source_record_id",
    "billing_date",
    "provider_name",
    "service_name",
    "resource_id",
    "billing_currency",
    "effective_cost",
}


def load_historical_billing(
    source: str = "duckdb",
    db_path: str | Path = REPO_ROOT / DEFAULT_DB_PATH,
    parquet_path: str | Path = DEFAULT_UNIFIED_FOCUS_PATH,
) -> pd.DataFrame:
    """
    Load standardized historical AWS & Azure cloud spending data.

    Args:
        source: 'duckdb' (queries `analytics.fct_billing` read-only) or 'parquet'
            (reads `unified_focus.parquet` via `ingestion.parquet_reader`).
    """
    if source == "duckdb":
        sql = """
            SELECT
                source_record_id,
                billing_date,
                provider_name,
                billing_account_id,
                service_name,
                service_category,
                resource_id,
                charge_category,
                billing_currency,
                CAST(effective_cost AS DOUBLE) AS effective_cost
            FROM analytics.fct_billing
            ORDER BY billing_date, provider_name, service_name, resource_id, source_record_id
        """
        with get_duckdb_connection(db_path, read_only=True) as conn:
            df = conn.execute(sql).fetchdf()
        return df

    if source == "parquet":
        raw = read_parquet_file(parquet_path).dataframe.copy()
        charge_ts = pd.to_datetime(raw["ChargePeriodStart"], utc=True)
        df = pd.DataFrame(
            {
                "source_record_id": raw["x_SourceRecordId"].astype(str),
                "billing_date": charge_ts.dt.date,
                "provider_name": raw["ProviderName"].astype(str),
                "billing_account_id": raw["BillingAccountId"].astype(str),
                "service_name": raw["ServiceName"].astype(str),
                "service_category": raw["ServiceCategory"].astype(str),
                "resource_id": raw["ResourceId"].fillna("Unallocated").astype(str),
                "charge_category": raw["ChargeCategory"].astype(str),
                "billing_currency": raw["BillingCurrency"].astype(str),
                "effective_cost": pd.to_numeric(raw["EffectiveCost"], errors="coerce"),
            }
        )
        return df

    raise ValueError(f"Unsupported source '{source}'. Expected 'duckdb' or 'parquet'.")
