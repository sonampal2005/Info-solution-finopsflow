"""
FinOpsFlow — Day 12 (Tasks 3 & 5): Mapping Coverage Audit & Standardization Report.

Task 3: Tracks successfully mapped fields, unavailable/unmapped source fields,
legitimate FOCUS nullable fields, and generates transparent warnings without
ever fabricating missing financial values.
"""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sys
from typing import Any

import pyarrow as pa

DATA_ENGINE_DIR = Path(__file__).resolve().parents[1]
_data_engine_str = str(DATA_ENGINE_DIR)
if not sys.path or sys.path[0] != _data_engine_str:
    if _data_engine_str in sys.path:
        sys.path.remove(_data_engine_str)
    sys.path.insert(0, _data_engine_str)

from standardization.schema.focus_schema import get_focus_column_names
from standardization.schema.schema_config import get_schema_config


@dataclass(frozen=True)
class FieldCoverageAudit:
    """Audit of mapped, unmapped, and nullable fields for a standardized dataset."""

    provider_name: str
    total_records: int
    successfully_mapped_fields: list[str]
    unmapped_fields: list[str]
    nullable_fields_observed: dict[str, int]
    mapping_status_by_field: dict[str, str]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        """Serialize audit to a plain dictionary."""
        return asdict(self)


def audit_field_mapping_coverage(
    provider_name: str,
    arrow_table: pa.Table,
    field_mappings: list[dict[str, str]],
) -> FieldCoverageAudit:
    """
    Task 3: Inspect standardized Arrow data + field mapping metadata to separate:
      - Successfully mapped fields (direct / derived / traceability)
      - Unavailable / unmapped fields (100% null because source lacked rate/account metadata)
      - Legitimately nullable conditional fields (e.g. ResourceId on Tax/Bandwidth)

    Generates explicit warnings for unsupported mappings without fabricating values.
    """
    schema_cfg = get_schema_config()
    mapping_lookup = {item["focus_column"]: item for item in field_mappings}
    total_rows = arrow_table.num_rows

    successfully_mapped: list[str] = []
    unmapped_fields: list[str] = []
    nullable_observed: dict[str, int] = {}
    status_by_field: dict[str, str] = {}
    warnings: list[str] = []

    for col_name in arrow_table.column_names:
        col_arr = arrow_table[col_name]
        null_count = col_arr.null_count
        meta = mapping_lookup.get(col_name, {})
        raw_status = meta.get("status", "unknown")

        if null_count > 0:
            nullable_observed[col_name] = null_count

        if raw_status == "unavailable_null" or (total_rows > 0 and null_count == total_rows):
            unmapped_fields.append(col_name)
            status_by_field[col_name] = "unmapped_unavailable"
            source_hint = meta.get("source", "source export")
            cfg = schema_cfg.get(col_name)
            level = cfg.feature_level if cfg else "FOCUS"
            warnings.append(
                f"[{provider_name}] Unmapped {level} field '{col_name}' "
                f"({source_hint}) left as null — not fabricated."
            )
            continue

        successfully_mapped.append(col_name)
        if null_count > 0:
            status_by_field[col_name] = f"{raw_status}_with_conditional_nulls"
        else:
            status_by_field[col_name] = raw_status

    # Check if any canonical FOCUS 1.0 schema column is completely missing from the table
    for canonical_col in get_focus_column_names():
        if canonical_col not in arrow_table.column_names:
            unmapped_fields.append(canonical_col)
            status_by_field[canonical_col] = "missing_column"
            warnings.append(
                f"[{provider_name}] Canonical FOCUS column '{canonical_col}' is missing from output."
            )

    return FieldCoverageAudit(
        provider_name=provider_name,
        total_records=total_rows,
        successfully_mapped_fields=successfully_mapped,
        unmapped_fields=unmapped_fields,
        nullable_fields_observed=nullable_observed,
        mapping_status_by_field=status_by_field,
        warnings=warnings,
    )


@dataclass(frozen=True)
class ProviderStandardizationReport:
    """Task 5 report summarizing a single provider's FOCUS 1.0 standardization."""

    provider_name: str
    source_file: str
    output_file: str
    source_record_count: int
    standardized_record_count: int
    successfully_mapped_fields: list[str]
    unmapped_fields: list[str]
    nullable_fields_observed: dict[str, int]
    invalid_records: int
    warnings: list[str]
    standardization_status: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize provider standardization report to a dictionary."""
        return asdict(self)


@dataclass(frozen=True)
class UnifiedStandardizationReport:
    """End-to-end Day 12 report covering all providers and unified FOCUS output."""

    focus_version: str
    unified_output_file: str
    total_source_records: int
    total_standardized_records: int
    total_invalid_records: int
    schema_types_match: bool
    financial_totals_match: bool
    currency_totals: dict[str, dict[str, str]]
    standardization_status: str
    providers: list[ProviderStandardizationReport]

    def to_dict(self) -> dict[str, Any]:
        """Serialize unified report to a JSON-friendly dictionary."""
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        """Render unified report as formatted JSON."""
        return json.dumps(self.to_dict(), indent=indent)


def build_provider_standardization_report(
    provider_name: str,
    source_file: str,
    output_file: str,
    source_records: int,
    standardized_records: int,
    arrow_table: pa.Table,
    mapping_report: dict[str, Any],
) -> ProviderStandardizationReport:
    """Build a Task 5 ProviderStandardizationReport from a StandardizedOutput."""
    audit = audit_field_mapping_coverage(
        provider_name=provider_name,
        arrow_table=arrow_table,
        field_mappings=mapping_report.get("field_mappings", []),
    )
    val_report = mapping_report.get("validation_report", {})
    invalid_records = int(val_report.get("error_count", 0))
    is_valid = bool(val_report.get("is_valid", False))

    if not is_valid or invalid_records > 0:
        status = "failed"
    elif audit.warnings or val_report.get("warning_count", 0) > 0:
        status = "success_with_warnings"
    else:
        status = "success"

    return ProviderStandardizationReport(
        provider_name=provider_name,
        source_file=source_file,
        output_file=output_file,
        source_record_count=source_records,
        standardized_record_count=standardized_records,
        successfully_mapped_fields=audit.successfully_mapped_fields,
        unmapped_fields=audit.unmapped_fields,
        nullable_fields_observed=audit.nullable_fields_observed,
        invalid_records=invalid_records,
        warnings=audit.warnings,
        standardization_status=status,
    )


def build_unified_standardization_report(
    focus_version: str,
    provider_reports: list[ProviderStandardizationReport],
    unified_export: Any,
) -> UnifiedStandardizationReport:
    """Combine per-provider reports and unified Parquet export into one final report."""
    total_source = sum(p.source_record_count for p in provider_reports)
    total_invalid = sum(p.invalid_records for p in provider_reports) + int(
        unified_export.invalid_records_count
    )

    val_status = unified_export.validation_report.get("validation_status", "failed")
    if (
        total_invalid > 0
        or not unified_export.financial_totals_match
        or not unified_export.schema_types_match
        or val_status == "failed"
    ):
        overall_status = "failed"
    elif any(p.standardization_status == "success_with_warnings" for p in provider_reports):
        overall_status = "success_with_warnings"
    else:
        overall_status = "success"

    return UnifiedStandardizationReport(
        focus_version=focus_version,
        unified_output_file=unified_export.output_file,
        total_source_records=total_source,
        total_standardized_records=unified_export.total_records,
        total_invalid_records=total_invalid,
        schema_types_match=unified_export.schema_types_match,
        financial_totals_match=unified_export.financial_totals_match,
        currency_totals=unified_export.currency_totals,
        standardization_status=overall_status,
        providers=provider_reports,
    )
