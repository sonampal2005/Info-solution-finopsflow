"""
FinOpsFlow — Day 5 (Task 5): Processed Data Management & Pipeline Service.

Connects Day 3 ingestion, Day 4 validation, and Day 5 cleaning, duplicate
handling, type normalization, and PyArrow Parquet output into `data/processed/`
without modifying `data/raw/`.
"""

from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
from typing import Any

import pandas as pd

from ingestion.parquet_reader import read_parquet_file
from processing.cleaner import PROVIDER_CLEANING_CONFIG, clean_billing_data
from processing.duplicate_handler import detect_duplicates
from processing.parquet_writer import write_parquet_file
from processing.type_normalizer import normalize_types
from validation.validation_service import validate_billing_file


DEFAULT_PROCESSED_DIR = Path("data/processed")

PROVIDER_OUTPUT_FILENAMES: dict[str, str] = {
    "AWS": "aws_billing.parquet",
    "Azure": "azure_billing.parquet",
}


@dataclass(frozen=True)
class ProcessingMetadata:
    """Audit summary comparing source billing inputs against processed Parquet output."""

    provider_name: str
    source_file: str
    output_file: str
    source_records: int
    valid_records: int
    invalid_records: int
    processed_records: int
    record_counts_match: bool
    source_total_cost: float
    processed_total_cost: float
    financial_totals_match: bool
    parquet_size_bytes: int
    arrow_schema: dict[str, str]
    exact_duplicates_detected: int
    duplicates_removed: bool
    validation_status: str
    processing_status: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize processing metadata to a JSON-friendly dictionary."""
        return asdict(self)


def _resolve_output_path(
    provider_name: str,
    source_path: Path,
    output_dir: Path,
) -> Path:
    """Resolve provider-specific Parquet output path and block writes into raw data."""
    filename = PROVIDER_OUTPUT_FILENAMES.get(
        provider_name, f"{provider_name.lower()}_billing.parquet"
    )
    target = (output_dir / filename).resolve()
    raw_root = Path("data/raw").resolve()

    if target == source_path.resolve() or raw_root in target.parents:
        raise ValueError(
            f"Refusing to write processed output inside raw source path: {target}"
        )
    return target


def process_billing_file(
    source_file: str | Path,
    output_dir: str | Path = DEFAULT_PROCESSED_DIR,
    provider_name: str | None = None,
    drop_exact_duplicates: bool = False,
    compression: str = "snappy",
) -> ProcessingMetadata:
    """
    Execute the full Day 3 -> Day 4 -> Day 5 pipeline for one raw billing file.

    Steps:
      1. Ingest and validate raw billing records (`validate_billing_file`).
      2. Clean strings, permitted nulls, and dates (`clean_billing_data`).
      3. Detect duplicates without dropping legitimate repeated usage (`detect_duplicates`).
      4. Enforce strict Arrow-compatible dtypes (`normalize_types`).
      5. Write compressed Parquet to `data/processed/` and verify by re-reading.
    """
    src_path = Path(source_file)
    out_dir = Path(output_dir)

    validation_out = validate_billing_file(src_path, provider_name=provider_name)
    resolved_provider = validation_out.report.provider_name
    out_path = _resolve_output_path(resolved_provider, src_path, out_dir)

    if validation_out.valid_df.empty:
        raise ValueError(
            f"No valid records available to process from '{src_path}' "
            f"(status={validation_out.report.validation_status})"
        )

    cost_col = PROVIDER_CLEANING_CONFIG[resolved_provider]["cost_column"]
    source_total_cost = float(
        pd.to_numeric(validation_out.valid_df[cost_col], errors="raise").sum()
    )

    cleaned = clean_billing_data(validation_out.valid_df, resolved_provider)
    dup_report = detect_duplicates(
        cleaned.cleaned_df,
        resolved_provider,
        drop_exact_duplicates=drop_exact_duplicates,
    )
    normalized = normalize_types(dup_report.output_df, resolved_provider, strict=True)

    write_res = write_parquet_file(
        normalized.normalized_df,
        out_path,
        compression=compression,
        verify=True,
    )

    # Read back from disk to verify processed counts and financial totals independently
    readback = read_parquet_file(out_path)
    processed_total_cost = float(
        pd.to_numeric(readback.dataframe[cost_col], errors="raise").sum()
    )

    counts_match = validation_out.report.total_records == readback.total_records
    totals_match = math.isclose(
        source_total_cost, processed_total_cost, rel_tol=1e-9, abs_tol=1e-6
    )

    return ProcessingMetadata(
        provider_name=resolved_provider,
        source_file=str(src_path),
        output_file=str(out_dir / out_path.name),
        source_records=validation_out.report.total_records,
        valid_records=validation_out.report.valid_records,
        invalid_records=validation_out.report.invalid_records,
        processed_records=readback.total_records,
        record_counts_match=counts_match,
        source_total_cost=round(source_total_cost, 2),
        processed_total_cost=round(processed_total_cost, 2),
        financial_totals_match=totals_match,
        parquet_size_bytes=write_res.file_size_bytes,
        arrow_schema=write_res.arrow_schema,
        exact_duplicates_detected=dup_report.exact_duplicate_count,
        duplicates_removed=dup_report.duplicates_removed,
        validation_status=validation_out.report.validation_status,
        processing_status="success" if totals_match else "failed_verification",
    )


def main() -> None:
    raw_files = [
        Path("data/raw/aws_billing.csv"),
        Path("data/raw/azure_billing.csv"),
    ]
    for raw_file in raw_files:
        meta = process_billing_file(raw_file)
        print("=" * 80)
        print(json.dumps(meta.to_dict(), indent=2))


if __name__ == "__main__":
    main()
