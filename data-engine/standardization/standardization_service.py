"""
FinOpsFlow — Day 12 (Task 1): Centralized FOCUS Standardization Service.

Identifies the cloud provider using `provider_detector.py`, routes to the
existing Day 10 AWS or Day 11 Azure mapper without duplicating transformation
logic, and returns standardized FOCUS 1.0 output.
"""

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import sys
from typing import Any, Callable, Sequence

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

DATA_ENGINE_DIR = Path(__file__).resolve().parents[1]
_data_engine_str = str(DATA_ENGINE_DIR)
if not sys.path or sys.path[0] != _data_engine_str:
    if _data_engine_str in sys.path:
        sys.path.remove(_data_engine_str)
    sys.path.insert(0, _data_engine_str)

from standardization.mapping_report import (
    ProviderStandardizationReport,
    UnifiedStandardizationReport,
    build_provider_standardization_report,
    build_unified_standardization_report,
)
from standardization.provider_detector import (
    detect_provider_from_dataframe,
    detect_provider_from_file,
)
from standardization.providers.aws_focus_mapper import (
    DEFAULT_AWS_PROCESSED_PATH,
    DEFAULT_AWS_STANDARDIZED_PATH,
    standardize_aws_billing,
    transform_aws_to_focus_df,
)
from standardization.providers.azure_focus_mapper import (
    DEFAULT_AZURE_PROCESSED_PATH,
    DEFAULT_AZURE_STANDARDIZED_PATH,
    standardize_azure_billing,
    transform_azure_to_focus_df,
)
from standardization.schema.focus_schema import FOCUS_VERSION, get_pyarrow_schema
from standardization.schema.schema_config import to_focus_decimal
from standardization.validation.focus_validator import validate_focus_schema


DEFAULT_UNIFIED_FOCUS_PATH = Path("data/standardized/unified/unified_focus.parquet")


@dataclass(frozen=True)
class UnifiedExportResult:
    """Validation and export summary for the unified multi-cloud FOCUS Parquet file."""

    output_file: str
    total_records: int
    total_columns: int
    parquet_size_bytes: int
    arrow_schema: dict[str, str]
    schema_types_match: bool
    currency_totals: dict[str, dict[str, str]]
    financial_totals_match: bool
    invalid_records_count: int
    quarantine_file: str | None
    validation_report: dict[str, Any]


@dataclass(frozen=True)
class CombinedFocusDataset:
    """Unified multi-provider FOCUS Arrow Table plus per-provider reconciliation."""

    source_files: list[str]
    total_records: int
    total_columns: int
    schema_compatible: bool
    provider_breakdown: dict[str, dict[str, Any]]
    combined_table: pa.Table


@dataclass(frozen=True)
class StandardizedOutput:
    """Result returned when standardizing a provider billing dataset to FOCUS 1.0."""

    provider_name: str
    source_file: str
    output_file: str
    source_records: int
    standardized_records: int
    effective_cost_basis: str
    arrow_table: pa.Table
    mapping_report: dict[str, Any]


_FILE_MAPPER_REGISTRY: dict[str, tuple[Callable[..., Any], Path]] = {
    "AWS": (standardize_aws_billing, DEFAULT_AWS_STANDARDIZED_PATH),
    "Azure": (standardize_azure_billing, DEFAULT_AZURE_STANDARDIZED_PATH),
}

_DF_TRANSFORM_REGISTRY: dict[str, Callable[[pd.DataFrame, str], tuple[pd.DataFrame, str]]] = {
    "AWS": transform_aws_to_focus_df,
    "Azure": transform_azure_to_focus_df,
}


def standardize_dataframe(
    df: pd.DataFrame,
    provider_name: str | None = None,
    source_file_name: str = "<in-memory>",
) -> tuple[str, pd.DataFrame, str]:
    """
    Detect provider from a cleaned DataFrame and run the matching Day 10/11 transformer.

    Returns:
        Tuple of (resolved_provider, focus_dataframe, effective_cost_basis).
    """
    resolved_provider = detect_provider_from_dataframe(df, explicit_provider=provider_name)
    transformer = _DF_TRANSFORM_REGISTRY[resolved_provider]
    focus_df, basis = transformer(df, source_file_name)
    return resolved_provider, focus_df, basis


def standardize_provider_file(
    input_path: str | Path,
    output_path: str | Path | None = None,
    provider_name: str | None = None,
) -> StandardizedOutput:
    """
    Detect provider for a processed billing file, execute its FOCUS 1.0 mapper,
    and return the standardized Arrow Table alongside its audit report.
    """
    resolved_provider = detect_provider_from_file(input_path, explicit_provider=provider_name)
    mapper_fn, default_out = _FILE_MAPPER_REGISTRY[resolved_provider]
    target_out = Path(output_path) if output_path is not None else default_out

    report = mapper_fn(input_path=input_path, output_path=target_out)
    arrow_table = pq.read_table(report.output_file)

    return StandardizedOutput(
        provider_name=resolved_provider,
        source_file=report.source_file,
        output_file=report.output_file,
        source_records=report.source_records,
        standardized_records=report.standardized_records,
        effective_cost_basis=report.effective_cost_basis,
        arrow_table=arrow_table,
        mapping_report=report.to_dict(),
    )


def _verify_schema_compatibility(tables: list[tuple[Path, pa.Table]]) -> bool:
    """Verify every Arrow Table matches the reference FOCUS column order and types."""
    ref_path, ref_table = tables[0]
    ref_schema = ref_table.schema

    for path, tbl in tables[1:]:
        if not tbl.schema.equals(ref_schema, check_metadata=False):
            ref_fields = {f.name: str(f.type) for f in ref_schema}
            cur_fields = {f.name: str(f.type) for f in tbl.schema}
            raise ValueError(
                f"Incompatible FOCUS schema between '{ref_path}' and '{path}': "
                f"{ref_fields} vs {cur_fields}"
            )
    return True


def combine_standardized_datasets(
    parquet_paths: Sequence[str | Path] | None = None,
) -> CombinedFocusDataset:
    """
    Task 2: Load standardized AWS and Azure FOCUS Parquet datasets, verify exact
    Arrow schema compatibility, and combine them while preserving provider identity.
    """
    paths = [
        Path(p)
        for p in (
            parquet_paths
            if parquet_paths is not None
            else (DEFAULT_AWS_STANDARDIZED_PATH, DEFAULT_AZURE_STANDARDIZED_PATH)
        )
    ]
    if not paths:
        raise ValueError("At least one standardized Parquet path must be provided.")

    loaded: list[tuple[Path, pa.Table]] = []
    for path in paths:
        if not path.exists() or not path.is_file():
            raise FileNotFoundError(f"Standardized FOCUS Parquet file not found: {path}")
        loaded.append((path, pq.read_table(path)))

    schema_ok = _verify_schema_compatibility(loaded)
    combined_table = pa.concat_tables([tbl for _, tbl in loaded])

    # Summarize per-provider counts and exact Decimal totals
    providers_col = combined_table["ProviderName"].to_pylist()
    billed_col = combined_table["BilledCost"].to_pylist()
    effective_col = combined_table["EffectiveCost"].to_pylist()
    currency_col = combined_table["BillingCurrency"].to_pylist()

    breakdown: dict[str, dict[str, Any]] = {}
    for prov, billed, eff, curr in zip(providers_col, billed_col, effective_col, currency_col):
        entry = breakdown.setdefault(
            str(prov),
            {
                "records": 0,
                "currency": str(curr),
                "billed_total": Decimal("0"),
                "effective_total": Decimal("0"),
            },
        )
        entry["records"] += 1
        entry["billed_total"] += to_focus_decimal(billed) or Decimal("0")
        entry["effective_total"] += to_focus_decimal(eff) or Decimal("0")

    formatted_breakdown = {
        prov: {
            "records": info["records"],
            "currency": info["currency"],
            "billed_total": f"{info['billed_total']:.2f}",
            "effective_total": f"{info['effective_total']:.2f}",
        }
        for prov, info in breakdown.items()
    }

    return CombinedFocusDataset(
        source_files=[str(p) for p in paths],
        total_records=combined_table.num_rows,
        total_columns=combined_table.num_columns,
        schema_compatible=schema_ok,
        provider_breakdown=formatted_breakdown,
        combined_table=combined_table,
    )


def _compute_currency_totals(table: pa.Table) -> dict[str, dict[str, Decimal]]:
    """Aggregate exact Decimal BilledCost and EffectiveCost grouped by BillingCurrency."""
    totals: dict[str, dict[str, Decimal]] = {}
    for curr, billed, eff in zip(
        table["BillingCurrency"].to_pylist(),
        table["BilledCost"].to_pylist(),
        table["EffectiveCost"].to_pylist(),
    ):
        bucket = totals.setdefault(
            str(curr),
            {"billed_total": Decimal("0"), "effective_total": Decimal("0")},
        )
        bucket["billed_total"] += to_focus_decimal(billed) or Decimal("0")
        bucket["effective_total"] += to_focus_decimal(eff) or Decimal("0")
    return totals


def validate_and_export_unified_focus(
    combined: CombinedFocusDataset,
    output_path: str | Path = DEFAULT_UNIFIED_FOCUS_PATH,
    compression: str = "snappy",
) -> UnifiedExportResult:
    """
    Task 4: Validate the unified multi-cloud FOCUS table (columns, Arrow types,
    specification rules, and financial values) and export to `data/standardized/unified/`.
    """
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # 1. Verify Arrow types for all canonical FOCUS 1.0 columns
    canonical_schema = get_pyarrow_schema()
    actual_types = {field.name: field.type for field in combined.combined_table.schema}
    schema_types_match = all(
        actual_types.get(field.name) == field.type for field in canonical_schema
    )

    # 2. Validate FOCUS 1.0 requirements via Day 9 validator
    val_report = validate_focus_schema(combined.combined_table)
    if not val_report.is_valid:
        bad_indices = sorted(
            {idx for err in val_report.errors for idx in err.sample_indices}
        )
        q_path = out_path.parent / "quarantine_unified.csv"
        if bad_indices:
            combined.combined_table.to_pandas().iloc[bad_indices].to_csv(q_path, index=False)
        else:
            combined.combined_table.to_pandas().to_csv(q_path, index=False)
        raise ValueError(
            f"Unified FOCUS validation failed (quarantined to {q_path}): "
            f"{[e.message for e in val_report.errors]}"
        )

    # 3. Export Snappy Parquet and reconcile financial values on read-back
    expected_totals = _compute_currency_totals(combined.combined_table)
    pq.write_table(combined.combined_table, out_path, compression=compression)

    readback = pq.read_table(out_path)
    actual_totals = _compute_currency_totals(readback)
    totals_match = (readback.num_rows == combined.total_records) and (
        actual_totals == expected_totals
    )
    if not totals_match:
        raise ValueError(
            f"Unified financial reconciliation failed: expected {expected_totals}, got {actual_totals}"
        )

    formatted_totals = {
        curr: {
            "billed_total": f"{vals['billed_total']:.2f}",
            "effective_total": f"{vals['effective_total']:.2f}",
        }
        for curr, vals in actual_totals.items()
    }

    return UnifiedExportResult(
        output_file=str(out_path),
        total_records=readback.num_rows,
        total_columns=readback.num_columns,
        parquet_size_bytes=out_path.stat().st_size,
        arrow_schema={f.name: str(f.type) for f in readback.schema},
        schema_types_match=schema_types_match,
        currency_totals=formatted_totals,
        financial_totals_match=totals_match,
        invalid_records_count=0,
        quarantine_file=None,
        validation_report=val_report.to_dict(),
    )


def run_unified_standardization_pipeline(
    input_paths: Sequence[str | Path] | None = None,
    unified_output_path: str | Path = DEFAULT_UNIFIED_FOCUS_PATH,
) -> UnifiedStandardizationReport:
    """
    Execute the full Day 12 pipeline end-to-end:
      1. Detect provider and standardize each processed file (AWS, Azure).
      2. Audit mapped, unmapped, and nullable fields per provider.
      3. Combine provider outputs into one FOCUS 1.0 table.
      4. Validate and export `data/standardized/unified/unified_focus.parquet`.
      5. Return the complete UnifiedStandardizationReport.
    """
    sources = (
        list(input_paths)
        if input_paths is not None
        else [DEFAULT_AWS_PROCESSED_PATH, DEFAULT_AZURE_PROCESSED_PATH]
    )

    provider_outputs: list[StandardizedOutput] = []
    provider_reports: list[ProviderStandardizationReport] = []

    for src in sources:
        std_out = standardize_provider_file(src)
        provider_outputs.append(std_out)
        provider_reports.append(
            build_provider_standardization_report(
                provider_name=std_out.provider_name,
                source_file=std_out.source_file,
                output_file=std_out.output_file,
                source_records=std_out.source_records,
                standardized_records=std_out.standardized_records,
                arrow_table=std_out.arrow_table,
                mapping_report=std_out.mapping_report,
            )
        )

    combined = combine_standardized_datasets([out.output_file for out in provider_outputs])
    unified_export = validate_and_export_unified_focus(
        combined=combined,
        output_path=unified_output_path,
    )
    return build_unified_standardization_report(
        focus_version=FOCUS_VERSION,
        provider_reports=provider_reports,
        unified_export=unified_export,
    )


if __name__ == "__main__":
    final_report = run_unified_standardization_pipeline()
    print(final_report.to_json(indent=2))
