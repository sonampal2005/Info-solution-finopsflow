"""
FinOpsFlow — Day 4 (Task 5): Unified Validation Service & Report Generator.

Orchestrates schema, null, cost, and date validators on ingested billing
datasets, separates invalid/review records without silently deleting data,
and returns a structured ValidationReport.
"""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any

import pandas as pd

from ingestion.ingestion_service import IngestionResult, ingest_billing_file
from validation.cost_validator import CostValidationResult, validate_costs
from validation.date_validator import DateValidationResult, validate_dates
from validation.null_validator import NullValidationResult, validate_nulls
from validation.schema_validator import SchemaValidationResult, validate_schema


@dataclass(frozen=True)
class ValidationReport:
    """Structured quality report summarizing all Day 4 validation checks."""

    file_name: str
    provider_name: str
    total_records: int
    valid_records: int
    invalid_records: int
    review_records: int
    missing_values: dict[str, Any]
    invalid_cost_records: int
    invalid_dates: int
    missing_required_columns: list[str]
    validation_status: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize report to a JSON-friendly dictionary."""
        return asdict(self)


@dataclass(frozen=True)
class ValidationOutcome:
    """Complete validation output separating valid, invalid, and review datasets."""

    report: ValidationReport
    valid_df: pd.DataFrame
    invalid_df: pd.DataFrame
    review_df: pd.DataFrame
    schema_result: SchemaValidationResult
    null_result: NullValidationResult | None = None
    cost_result: CostValidationResult | None = None
    date_result: DateValidationResult | None = None


def _build_reason_map(
    null_res: NullValidationResult,
    cost_res: CostValidationResult,
    date_res: DateValidationResult,
) -> dict[int, str]:
    """Collect and combine per-row rejection reasons across all validators."""
    reasons_by_idx: dict[int, list[str]] = {}

    for idx in null_res.rejected_row_indices:
        reasons_by_idx.setdefault(idx, []).append("missing_required_field")

    if not cost_res.invalid_records.empty:
        for idx, reason in zip(
            cost_res.invalid_records.index,
            cost_res.invalid_records["validation_reason"],
        ):
            reasons_by_idx.setdefault(int(idx), []).append(str(reason))

    if not date_res.invalid_records.empty:
        for idx, reason in zip(
            date_res.invalid_records.index,
            date_res.invalid_records["validation_reason"],
        ):
            reasons_by_idx.setdefault(int(idx), []).append(str(reason))

    return {idx: "; ".join(parts) for idx, parts in sorted(reasons_by_idx.items())}


def validate_dataframe(
    df: pd.DataFrame,
    provider_name: str,
    file_name: str = "<in-memory>",
) -> ValidationOutcome:
    """
    Run schema, null, cost, and date validation on an ingested billing DataFrame.

    Never deletes problematic rows silently; returns separated `valid_df`,
    `invalid_df` (with `validation_reason`), and `review_df`.
    """
    total_records = len(df)
    schema_res = validate_schema(df, provider_name)

    if not schema_res.is_valid:
        invalid_copy = df.copy()
        invalid_copy["validation_reason"] = (
            f"missing_required_columns: {schema_res.missing_columns}"
        )
        report = ValidationReport(
            file_name=file_name,
            provider_name=provider_name,
            total_records=total_records,
            valid_records=0,
            invalid_records=total_records,
            review_records=0,
            missing_values={},
            invalid_cost_records=0,
            invalid_dates=0,
            missing_required_columns=schema_res.missing_columns,
            validation_status="failed",
        )
        return ValidationOutcome(
            report=report,
            valid_df=df.iloc[0:0].copy(),
            invalid_df=invalid_copy,
            review_df=df.iloc[0:0].copy(),
            schema_result=schema_res,
        )

    null_res = validate_nulls(df, provider_name)
    cost_res = validate_costs(df, provider_name)
    date_res = validate_dates(df, provider_name)

    reason_map = _build_reason_map(null_res, cost_res, date_res)
    invalid_indices = sorted(reason_map)
    invalid_set = set(invalid_indices)

    review_set = (
        set(null_res.review_row_indices) | set(cost_res.unusual_negative_indices)
    ) - invalid_set
    review_indices = sorted(review_set)

    # Start from date_res.standardized_df (already excludes invalid date rows & has UTC dates)
    valid_df = date_res.standardized_df.loc[
        ~date_res.standardized_df.index.isin(invalid_set)
    ].copy()

    if invalid_indices:
        invalid_df = df.loc[invalid_indices].copy()
        invalid_df["validation_reason"] = [reason_map[idx] for idx in invalid_indices]
    else:
        invalid_df = df.iloc[0:0].copy()
        invalid_df["validation_reason"] = pd.Series(dtype="str")

    review_df = df.loc[review_indices].copy() if review_indices else df.iloc[0:0].copy()

    if invalid_indices:
        status = "failed"
    elif review_indices or null_res.handled_row_indices:
        status = "passed_with_warnings"
    else:
        status = "passed"

    report = ValidationReport(
        file_name=file_name,
        provider_name=provider_name,
        total_records=total_records,
        valid_records=len(valid_df),
        invalid_records=len(invalid_df),
        review_records=len(review_df),
        missing_values={
            col: asdict(summary) for col, summary in null_res.columns_with_missing.items()
        },
        invalid_cost_records=cost_res.invalid_count,
        invalid_dates=date_res.invalid_count,
        missing_required_columns=[],
        validation_status=status,
    )

    return ValidationOutcome(
        report=report,
        valid_df=valid_df,
        invalid_df=invalid_df,
        review_df=review_df,
        schema_result=schema_res,
        null_result=null_res,
        cost_result=cost_res,
        date_result=date_res,
    )


def validate_billing_file(
    file_path: str | Path,
    provider_name: str | None = None,
) -> ValidationOutcome:
    """Ingest a billing file using Day 3 ingestion and run full Day 4 validation."""
    ingestion_res: IngestionResult = ingest_billing_file(
        file_path, provider_name=provider_name, raise_on_error=True
    )
    assert ingestion_res.dataset is not None
    return validate_dataframe(
        df=ingestion_res.dataset.dataframe,
        provider_name=ingestion_res.summary.provider_name,
        file_name=ingestion_res.summary.file_name,
    )


def main() -> None:
    sample_files = [
        Path("data/raw/aws_billing.csv"),
        Path("data/raw/azure_billing.csv"),
    ]
    for sample_path in sample_files:
        outcome = validate_billing_file(sample_path)
        print("=" * 80)
        print(json.dumps(outcome.report.to_dict(), indent=2))


if __name__ == "__main__":
    main()
