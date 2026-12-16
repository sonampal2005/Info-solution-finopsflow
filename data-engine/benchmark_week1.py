"""
FinOpsFlow — Day 7 (Task 4): Week 1 Error Handling Tests & Scale Benchmark.

Tests:
  1. Unsupported file extensions (.txt, .json)
  2. Empty and header-only CSV files
  3. Missing required columns (schema failure + quarantine)
  4. Invalid cost & date rows mixed with valid rows (quarantine without silent loss)
  5. 100,000-row full CSV->Parquet->DuckDB pipeline benchmark (time, size, peak RAM)
  6. 10,000,000-row Parquet + DuckDB monthly aggregation benchmark (< 1s target)
"""

import argparse
import json
from pathlib import Path
import sys
import tempfile
import time
import tracemalloc
from typing import Any

import duckdb
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

DATA_ENGINE_DIR = Path(__file__).resolve().parent
if str(DATA_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(DATA_ENGINE_DIR))

from ingestion.csv_reader import InvalidCSVError
from ingestion.file_detector import UnsupportedFileFormatError
from ingestion.ingestion_service import ingest_billing_file
from pipeline import run_file_pipeline


def _assert(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def run_error_handling_tests() -> list[dict[str, str]]:
    """Run automated negative tests verifying error handling and quarantine behavior."""
    results: list[dict[str, str]] = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

        # 1. Unsupported file types (.txt, .json)
        for ext in (".txt", ".json"):
            bad_file = tmp_dir / f"sample{ext}"
            bad_file.write_text("dummy content", encoding="utf-8")

            raised = False
            try:
                ingest_billing_file(bad_file, raise_on_error=True)
            except UnsupportedFileFormatError:
                raised = True
            _assert(raised, f"Expected UnsupportedFileFormatError for {ext}")

            safe_res = ingest_billing_file(bad_file, raise_on_error=False)
            _assert(safe_res.summary.status == "failed", f"Expected failed status for {ext}")

        results.append({"test": "unsupported_extensions (.txt, .json)", "status": "passed"})

        # 2. Empty file & header-only CSV
        empty_csv = tmp_dir / "empty.csv"
        empty_csv.write_text("", encoding="utf-8")
        raised_empty = False
        try:
            ingest_billing_file(empty_csv, raise_on_error=True)
        except InvalidCSVError:
            raised_empty = True
        _assert(raised_empty, "Expected InvalidCSVError for 0-byte CSV")

        header_only_csv = tmp_dir / "header_only.csv"
        header_only_csv.write_text("ProductCode,lineItem/UnblendedCost\n", encoding="utf-8")
        raised_header = False
        try:
            ingest_billing_file(header_only_csv, raise_on_error=True)
        except InvalidCSVError:
            raised_header = True
        _assert(raised_header, "Expected InvalidCSVError for header-only CSV")

        results.append({"test": "empty_and_header_only_csv", "status": "passed"})

        # 3. Missing required columns (quarantine all rows, no silent drop)
        missing_cols_csv = tmp_dir / "missing_cols_aws.csv"
        pd.DataFrame(
            [
                {
                    "identity/LineItemId": "aws-1",
                    "lineItem/UsageAccountId": "111122223333",
                    "lineItem/UsageStartDate": "2026-12-01T00:00:00Z",
                    "lineItem/UsageEndDate": "2026-12-02T00:00:00Z",
                    # Intentionally missing ProductCode and lineItem/UnblendedCost
                    "lineItem/UsageAmount": 10.0,
                    "lineItem/CurrencyCode": "INR",
                }
            ]
        ).to_csv(missing_cols_csv, index=False)

        out_dir_1 = tmp_dir / "out_missing"
        res_missing = run_file_pipeline(
            missing_cols_csv,
            output_dir=out_dir_1,
            db_path=tmp_dir / "missing.duckdb",
            provider_name="AWS",
        )
        _assert(res_missing["status"] == "failed_validation", "Expected failed_validation")
        _assert(
            set(res_missing["validation"]["missing_required_columns"])
            == {"ProductCode", "lineItem/UnblendedCost"},
            "Missing columns mismatch",
        )
        _assert(res_missing["quarantine_file"] is not None, "Expected quarantine CSV")
        _assert(Path(res_missing["quarantine_file"]).exists(), "Quarantine CSV missing on disk")
        results.append({"test": "missing_required_columns_quarantine", "status": "passed"})

        # 4. Mixed valid + invalid cost/date rows (quarantine invalid, process valid)
        aws_sample = pd.read_csv("data/raw/aws_billing.csv", dtype={"lineItem/UsageAccountId": str}).head(5)
        mixed = aws_sample.copy().astype({"lineItem/UnblendedCost": object})
        mixed.loc[1, "lineItem/UnblendedCost"] = "not_a_number"
        mixed.loc[2, "lineItem/UsageStartDate"] = "2026-13-45"
        mixed_csv = tmp_dir / "mixed_aws.csv"
        mixed.to_csv(mixed_csv, index=False)

        out_dir_2 = tmp_dir / "out_mixed"
        res_mixed = run_file_pipeline(
            mixed_csv,
            output_dir=out_dir_2,
            db_path=tmp_dir / "mixed.duckdb",
        )
        _assert(res_mixed["validation"]["total_records"] == 5, "Expected 5 input records")
        _assert(res_mixed["validation"]["valid_records"] == 3, "Expected 3 valid records")
        _assert(res_mixed["validation"]["invalid_records"] == 2, "Expected 2 invalid records")
        _assert(res_mixed["duckdb_load"]["duckdb_rows"] == 3, "Expected 3 DuckDB rows")

        q_df = pd.read_csv(res_mixed["quarantine_file"])
        _assert(len(q_df) == 2, "Expected 2 quarantined rows in quarantine CSV")
        _assert("validation_reason" in q_df.columns, "Quarantine CSV missing validation_reason")
        results.append({"test": "invalid_cost_and_date_quarantine", "status": "passed"})

    return results


def _generate_vectorized_aws_chunk(
    rng: np.random.Generator,
    start_idx: int,
    size: int,
) -> pd.DataFrame:
    """Generate `size` synthetic AWS CUR rows using vectorized NumPy arrays."""
    products = np.array(["AmazonEC2", "AmazonRDS", "AmazonS3", "AWSLambda"])
    accounts = np.array(["111122223333", "222233334444"])
    day_offsets = rng.integers(0, 60, size=size)
    base_dates = pd.to_datetime("2026-11-01", utc=True) + pd.to_timedelta(day_offsets, unit="D")
    end_dates = base_dates + pd.Timedelta(days=1)

    usage = np.round(rng.uniform(1.0, 200.0, size=size), 2)
    cost = np.round(usage * rng.uniform(5.0, 120.0, size=size), 2)

    return pd.DataFrame(
        {
            "identity/LineItemId": [f"bench-{i:08d}" for i in range(start_idx, start_idx + size)],
            "lineItem/UsageAccountId": accounts[rng.integers(0, len(accounts), size=size)],
            "lineItem/LineItemType": np.full(size, "Usage"),
            "lineItem/UsageStartDate": base_dates,
            "lineItem/UsageEndDate": end_dates,
            "ProductCode": products[rng.integers(0, len(products), size=size)],
            "lineItem/UsageType": np.full(size, "APS3-BoxUsage:t3.medium"),
            "lineItem/ResourceId": np.full(size, "i-benchmark0001"),
            "lineItem/UsageAmount": usage,
            "lineItem/UnblendedCost": cost,
            "lineItem/CurrencyCode": np.full(size, "INR"),
        }
    )


def run_pipeline_scale_benchmark(csv_rows: int = 100_000) -> dict[str, Any]:
    """Benchmark full CSV->Validation->Cleaning->Parquet->DuckDB pipeline on `csv_rows`."""
    rng = np.random.default_rng(123)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        csv_path = tmp_dir / "bench_aws.csv"
        df = _generate_vectorized_aws_chunk(rng, 0, csv_rows)
        df["lineItem/UsageStartDate"] = df["lineItem/UsageStartDate"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        df["lineItem/UsageEndDate"] = df["lineItem/UsageEndDate"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        df.to_csv(csv_path, index=False)
        del df

        tracemalloc.start()
        t0 = time.perf_counter()
        res = run_file_pipeline(
            source_file=csv_path,
            output_dir=tmp_dir / "processed",
            db_path=tmp_dir / "bench.duckdb",
        )
        total_ms = round((time.perf_counter() - t0) * 1000, 2)
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        csv_bytes = csv_path.stat().st_size
        pq_bytes = res["processing"]["parquet_size_bytes"]
        return {
            "csv_rows": csv_rows,
            "csv_size_mb": round(csv_bytes / (1024 * 1024), 2),
            "parquet_size_mb": round(pq_bytes / (1024 * 1024), 2),
            "compression_ratio": round(csv_bytes / pq_bytes, 2),
            "end_to_end_pipeline_ms": total_ms,
            "peak_python_memory_mb": round(peak_bytes / (1024 * 1024), 2),
            "duckdb_query_time_ms": res["provider_analytics"]["query_time_ms"],
        }


def run_olap_10m_benchmark(total_rows: int = 10_000_000, batch_rows: int = 1_000_000) -> dict[str, Any]:
    """
    Generate `total_rows` synthetic billing records in streamed Arrow batches into Parquet
    and benchmark DuckDB monthly SUM(UnblendedCost) aggregation latency (< 1s target).
    """
    rng = np.random.default_rng(999)
    products = np.array(["AmazonEC2", "AmazonRDS", "AmazonS3", "AWSLambda"])
    epoch_days = np.array(
        ["2026-10-01", "2026-11-01", "2026-12-01"],
        dtype="datetime64[s]",
    )

    with tempfile.TemporaryDirectory() as tmp:
        pq_path = Path(tmp) / "scale_10m.parquet"
        t_gen = time.perf_counter()
        writer: pq.ParquetWriter | None = None

        written = 0
        while written < total_rows:
            cur = min(batch_rows, total_rows - written)
            dates = epoch_days[rng.integers(0, len(epoch_days), size=cur)]
            table = pa.table(
                {
                    "UsageStartDate": pa.array(dates, type=pa.timestamp("s", tz="UTC")),
                    "ProductCode": pa.array(products[rng.integers(0, len(products), size=cur)]),
                    "UnblendedCost": pa.array(np.round(rng.uniform(10.0, 500.0, size=cur), 2)),
                }
            )
            if writer is None:
                writer = pq.ParquetWriter(pq_path, table.schema, compression="snappy")
            writer.write_table(table)
            written += cur

        if writer is not None:
            writer.close()

        gen_s = round(time.perf_counter() - t_gen, 2)
        pq_mb = round(pq_path.stat().st_size / (1024 * 1024), 2)

        conn = duckdb.connect(":memory:")
        t_q = time.perf_counter()
        monthly_df = conn.execute(
            """
            SELECT
                STRFTIME(DATE_TRUNC('month', UsageStartDate AT TIME ZONE 'UTC'), '%Y-%m') AS billing_month,
                COUNT(*) AS row_count,
                ROUND(SUM(UnblendedCost), 2) AS total_cost
            FROM read_parquet(?)
            GROUP BY billing_month
            ORDER BY billing_month
            """,
            [str(pq_path)],
        ).fetchdf()
        agg_ms = round((time.perf_counter() - t_q) * 1000, 2)
        conn.close()

        return {
            "total_rows": total_rows,
            "parquet_size_mb": pq_mb,
            "generation_time_s": gen_s,
            "duckdb_monthly_agg_ms": agg_ms,
            "under_one_second": agg_ms < 1000.0,
            "monthly_rows": monthly_df.to_dict(orient="records"),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="FinOpsFlow Day 7 Tests & Benchmarks")
    parser.add_argument("--pipeline-rows", type=int, default=100_000)
    parser.add_argument("--olap-rows", type=int, default=10_000_000)
    args = parser.parse_args()

    error_tests = run_error_handling_tests()
    pipeline_bench = run_pipeline_scale_benchmark(csv_rows=args.pipeline_rows)
    olap_bench = run_olap_10m_benchmark(total_rows=args.olap_rows)

    report = {
        "error_handling_tests": error_tests,
        "pipeline_scale_benchmark": pipeline_bench,
        "olap_10m_benchmark": olap_bench,
    }
    print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    main()
