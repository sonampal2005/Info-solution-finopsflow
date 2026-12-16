"""
FinOpsFlow — Day 7 (Task 1): Centralized Week 1 End-to-End Billing Pipeline.

Connects all Week 1 modules without duplicating logic:
  1. Format detection & ingestion (`ingestion/ingestion_service.py`)
  2. Validation & quarantine (`validation/validation_service.py`)
  3. Cleaning, dedup, type normalization & Parquet write (`processing/processing_service.py`)
  4. DuckDB table loading (`database/table_loader.py`)
  5. Currency-aware SQL analytics (`database/query_executor.py`, `analytics_queries.sql`)
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
from typing import Any, Sequence

# Allow direct execution (`python data-engine/pipeline.py`) without manual PYTHONPATH.
DATA_ENGINE_DIR = Path(__file__).resolve().parent
if str(DATA_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(DATA_ENGINE_DIR))

from database.duckdb_connection import DEFAULT_DB_PATH
from database.query_executor import (
    DEFAULT_QUERIES_PATH,
    execute_named_query,
    execute_query,
    list_tables,
)
from database.table_loader import DEFAULT_PARQUET_TABLES, load_parquet_table
from ingestion.ingestion_service import ingest_billing_file
from processing.cleaner import PROVIDER_CLEANING_CONFIG
from processing.processing_service import DEFAULT_PROCESSED_DIR, process_validated_dataframe
from validation.validation_service import validate_dataframe


DEFAULT_RAW_FILES: list[Path] = [
    Path("data/raw/aws_billing.csv"),
    Path("data/raw/azure_billing.csv"),
]

PROVIDER_TABLE_CONFIG: dict[str, dict[str, str]] = {
    "AWS": {
        "table_name": "aws_billing",
        "cost_column": DEFAULT_PARQUET_TABLES["aws_billing"]["cost_column"],
        "service_column": "ProductCode",
        "currency_column": "lineItem/CurrencyCode",
    },
    "Azure": {
        "table_name": "azure_billing",
        "cost_column": DEFAULT_PARQUET_TABLES["azure_billing"]["cost_column"],
        "service_column": "MeterCategory",
        "currency_column": "BillingCurrency",
    },
}

CROSS_PROVIDER_QUERIES: tuple[str, ...] = (
    "total_spend_by_currency",
    "provider_spend_summary",
    "provider_currency_comparison",
    "dec10_spike_verification",
)


def _sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest to prove raw source files remain untouched."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _provider_duckdb_summary(
    provider_name: str,
    db_path: Path,
) -> dict[str, Any]:
    """Query single-provider spend and top services directly from DuckDB."""
    cfg = PROVIDER_TABLE_CONFIG[provider_name]
    table = cfg["table_name"]
    cost_col = cfg["cost_column"]
    svc_col = cfg["service_column"]
    curr_col = cfg["currency_column"]

    totals_res = execute_query(
        f'SELECT "{curr_col}" AS currency, COUNT(*) AS record_count, '
        f'ROUND(SUM("{cost_col}"), 2) AS total_cost '
        f'FROM "{table}" GROUP BY "{curr_col}" ORDER BY total_cost DESC',
        db_path=db_path,
        read_only=True,
        query_name=f"{table}_totals",
    )
    services_res = execute_query(
        f'SELECT "{svc_col}" AS service_name, "{curr_col}" AS currency, '
        f'COUNT(*) AS record_count, ROUND(SUM("{cost_col}"), 2) AS total_cost '
        f'FROM "{table}" GROUP BY "{svc_col}", "{curr_col}" ORDER BY total_cost DESC',
        db_path=db_path,
        read_only=True,
        query_name=f"{table}_services",
    )
    return {
        "table_name": table,
        "totals_by_currency": totals_res.to_records(),
        "service_breakdown": services_res.to_records(),
        "query_time_ms": round(
            totals_res.execution_time_ms + services_res.execution_time_ms, 2
        ),
    }


def run_file_pipeline(
    source_file: str | Path,
    output_dir: str | Path = DEFAULT_PROCESSED_DIR,
    db_path: str | Path = DEFAULT_DB_PATH,
    provider_name: str | None = None,
    drop_exact_duplicates: bool = False,
    compression: str = "snappy",
) -> dict[str, Any]:
    """
    Execute the complete Week 1 pipeline for a single raw billing file.

    Returns a JSON-serializable execution summary covering ingestion, validation,
    quarantine handling, Parquet processing, DuckDB loading, and SQL verification.
    """
    t_start = time.perf_counter()
    src_path = Path(source_file)
    out_dir = Path(output_dir)
    db_file = Path(db_path)

    raw_hash_before = _sha256_file(src_path) if src_path.is_file() else None

    # 1. Ingestion (format detection + CSV/Parquet read + provider identification)
    ingestion_res = ingest_billing_file(
        src_path, provider_name=provider_name, raise_on_error=True
    )
    assert ingestion_res.dataset is not None
    resolved_provider = ingestion_res.summary.provider_name

    # 2. Validation & quarantine (invalid rows are separated, never silently dropped)
    val_outcome = validate_dataframe(
        df=ingestion_res.dataset.dataframe,
        provider_name=resolved_provider,
        file_name=ingestion_res.summary.file_name,
    )

    quarantine_file: str | None = None
    if not val_outcome.invalid_df.empty:
        out_dir.mkdir(parents=True, exist_ok=True)
        q_path = out_dir / f"quarantine_{resolved_provider.lower()}.csv"
        val_outcome.invalid_df.to_csv(q_path, index=False)
        quarantine_file = str(q_path)

    if val_outcome.valid_df.empty:
        raw_unchanged = raw_hash_before == _sha256_file(src_path)
        return {
            "source_file": str(src_path),
            "provider_name": resolved_provider,
            "status": "failed_validation",
            "raw_file_unchanged": raw_unchanged,
            "ingestion": ingestion_res.summary.to_dict(),
            "validation": val_outcome.report.to_dict(),
            "quarantine_file": quarantine_file,
            "processing": None,
            "duckdb_load": None,
            "provider_analytics": None,
            "execution_time_ms": round((time.perf_counter() - t_start) * 1000, 2),
        }

    # 3. Cleaning, dedup, type normalization & Snappy Parquet write
    proc_meta = process_validated_dataframe(
        valid_df=val_outcome.valid_df,
        provider_name=resolved_provider,
        source_file=src_path,
        source_records=val_outcome.report.total_records,
        invalid_records=val_outcome.report.invalid_records,
        validation_status=val_outcome.report.validation_status,
        output_dir=out_dir,
        drop_exact_duplicates=drop_exact_duplicates,
        compression=compression,
    )

    # 4. Load processed Parquet into DuckDB
    table_cfg = PROVIDER_TABLE_CONFIG[resolved_provider]
    load_res = load_parquet_table(
        table_name=table_cfg["table_name"],
        parquet_path=proc_meta.output_file,
        cost_column=PROVIDER_CLEANING_CONFIG[resolved_provider]["cost_column"],
        db_path=db_file,
    )

    # 5. Provider-level SQL summary in DuckDB
    provider_analytics = _provider_duckdb_summary(resolved_provider, db_file)

    raw_unchanged = raw_hash_before == _sha256_file(src_path)
    pipeline_ok = (
        proc_meta.processing_status == "success"
        and load_res.counts_match
        and raw_unchanged
    )

    return {
        "source_file": str(src_path),
        "provider_name": resolved_provider,
        "status": "success" if pipeline_ok else "failed_verification",
        "raw_file_unchanged": raw_unchanged,
        "ingestion": ingestion_res.summary.to_dict(),
        "validation": val_outcome.report.to_dict(),
        "quarantine_file": quarantine_file,
        "processing": proc_meta.to_dict(),
        "duckdb_load": {
            "table_name": load_res.table_name,
            "parquet_rows": load_res.parquet_rows,
            "duckdb_rows": load_res.duckdb_rows,
            "counts_match": load_res.counts_match,
            "total_cost": load_res.total_cost,
        },
        "provider_analytics": provider_analytics,
        "execution_time_ms": round((time.perf_counter() - t_start) * 1000, 2),
    }


def run_pipeline(
    source_files: Sequence[str | Path] | None = None,
    output_dir: str | Path = DEFAULT_PROCESSED_DIR,
    db_path: str | Path = DEFAULT_DB_PATH,
    queries_file: str | Path = DEFAULT_QUERIES_PATH,
    drop_exact_duplicates: bool = False,
) -> dict[str, Any]:
    """
    Run the centralized Week 1 pipeline across one or more raw billing files.

    When both `aws_billing` and `azure_billing` tables exist in DuckDB, also
    executes the cross-provider currency-aware queries from `analytics_queries.sql`.
    """
    t_total = time.perf_counter()
    files_to_run = list(source_files) if source_files else list(DEFAULT_RAW_FILES)
    db_file = Path(db_path)

    file_results = [
        run_file_pipeline(
            source_file=f,
            output_dir=output_dir,
            db_path=db_file,
            drop_exact_duplicates=drop_exact_duplicates,
        )
        for f in files_to_run
    ]

    cross_provider: dict[str, Any] = {}
    available_tables = set(list_tables(db_path=db_file, read_only=True)) if db_file.exists() else set()
    if {"aws_billing", "azure_billing"}.issubset(available_tables):
        for q_name in CROSS_PROVIDER_QUERIES:
            q_res = execute_named_query(
                q_name,
                sql_file=queries_file,
                db_path=db_file,
                read_only=True,
            )
            cross_provider[q_name] = {
                "execution_time_ms": q_res.execution_time_ms,
                "records": q_res.to_records(),
            }

    overall_ok = all(item["status"] == "success" for item in file_results)

    return {
        "pipeline_status": "success" if overall_ok else "partial_or_failed",
        "files_processed": len(file_results),
        "total_execution_time_ms": round((time.perf_counter() - t_total) * 1000, 2),
        "files": file_results,
        "cross_provider_analytics": cross_provider,
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="FinOpsFlow Week 1 End-to-End Billing Pipeline"
    )
    parser.add_argument(
        "--files",
        nargs="+",
        default=None,
        help="Optional list of raw billing files (defaults to AWS + Azure raw CSVs).",
    )
    parser.add_argument(
        "--output-dir",
        default=str(DEFAULT_PROCESSED_DIR),
        help="Directory for processed Parquet outputs (default: data/processed).",
    )
    parser.add_argument(
        "--db-path",
        default=str(DEFAULT_DB_PATH),
        help="Path to DuckDB database (default: data/finops.duckdb).",
    )
    parser.add_argument(
        "--drop-exact-duplicates",
        action="store_true",
        help="Drop exact duplicate rows while preserving legitimate repeated usage.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    summary = run_pipeline(
        source_files=args.files,
        output_dir=args.output_dir,
        db_path=args.db_path,
        drop_exact_duplicates=args.drop_exact_duplicates,
    )
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
