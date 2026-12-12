"""
FinOpsFlow — Day 3 (Task 5): Unified Billing Ingestion Service & Summary.

Coordinates format detection, CSV/Parquet reading, provider identification,
and returns both the ingested records (StructuredDataset) and a structured
IngestionSummary.
"""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Callable

from ingestion.csv_reader import InvalidCSVError, StructuredDataset, read_csv_file
from ingestion.file_detector import UnsupportedFileFormatError, detect_file_format
from ingestion.parquet_reader import InvalidParquetError, read_parquet_file


# Preserve identifier columns as strings instead of numeric types in CSV reads.
DEFAULT_CSV_DTYPE_OVERRIDES: dict[str, str] = {
    "lineItem/UsageAccountId": "str",
    "SubscriptionId": "str",
}

PROVIDER_SIGNATURES: dict[str, set[str]] = {
    "AWS": {"lineItem/UnblendedCost", "ProductCode", "lineItem/UsageStartDate"},
    "Azure": {"CostInBillingCurrency", "MeterCategory", "SubscriptionId"},
}


@dataclass(frozen=True)
class IngestionSummary:
    """Processing summary produced for each ingested billing file."""

    file_name: str
    provider_name: str
    file_format: str
    total_records: int
    total_columns: int
    column_names: list[str]
    dtypes: dict[str, str]
    status: str
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize summary to a plain dictionary."""
        return asdict(self)


@dataclass(frozen=True)
class IngestionResult:
    """Combined output containing ingestion summary metadata and loaded dataset."""

    summary: IngestionSummary
    dataset: StructuredDataset | None = None


def detect_provider(column_names: list[str]) -> str:
    """
    Identify the cloud billing provider from signature column names.

    Returns 'AWS', 'Azure', or 'Unknown' if no signature matches.
    """
    col_set = set(column_names)
    for provider, required_cols in PROVIDER_SIGNATURES.items():
        if required_cols.issubset(col_set):
            return provider
    return "Unknown"


def _read_csv_with_defaults(file_path: str | Path) -> StructuredDataset:
    """Invoke read_csv_file with standard ID string dtype overrides."""
    return read_csv_file(file_path, dtype_overrides=DEFAULT_CSV_DTYPE_OVERRIDES)


FORMAT_READERS: dict[str, Callable[[str | Path], StructuredDataset]] = {
    "csv": _read_csv_with_defaults,
    "parquet": read_parquet_file,
}


def ingest_billing_file(
    file_path: str | Path,
    provider_name: str | None = None,
    raise_on_error: bool = True,
) -> IngestionResult:
    """
    Detect format, ingest a billing file, identify its provider, and build a summary.

    Args:
        file_path: Path to a CSV or Parquet billing file.
        provider_name: Optional explicit provider override ('AWS', 'Azure', etc.).
        raise_on_error: If False, return a failed IngestionResult instead of raising.

    Returns:
        IngestionResult containing IngestionSummary and StructuredDataset (on success).
    """
    path = Path(file_path)
    detected_format = "unknown"

    try:
        detected_format = detect_file_format(path, check_exists=True)
        reader = FORMAT_READERS[detected_format]
        dataset = reader(path)
        resolved_provider = provider_name or detect_provider(dataset.column_names)

        summary = IngestionSummary(
            file_name=dataset.file_name,
            provider_name=resolved_provider,
            file_format=dataset.file_format,
            total_records=dataset.total_records,
            total_columns=dataset.total_columns,
            column_names=dataset.column_names,
            dtypes=dataset.dtypes,
            status="success",
        )
        return IngestionResult(summary=summary, dataset=dataset)

    except (
        FileNotFoundError,
        UnsupportedFileFormatError,
        InvalidCSVError,
        InvalidParquetError,
    ) as exc:
        if raise_on_error:
            raise
        failed_summary = IngestionSummary(
            file_name=path.name,
            provider_name=provider_name or "Unknown",
            file_format=detected_format,
            total_records=0,
            total_columns=0,
            column_names=[],
            dtypes={},
            status="failed",
            error_message=str(exc),
        )
        return IngestionResult(summary=failed_summary, dataset=None)


def main() -> None:
    sample_files = [
        Path("data/raw/aws_billing.csv"),
        Path("data/raw/azure_billing.csv"),
    ]
    for sample_path in sample_files:
        result = ingest_billing_file(sample_path)
        print("=" * 80)
        print(json.dumps(result.summary.to_dict(), indent=2))
        print("\nSample Records (first 2 rows):")
        print(result.dataset.dataframe.head(2).to_string(index=False))


if __name__ == "__main__":
    main()
