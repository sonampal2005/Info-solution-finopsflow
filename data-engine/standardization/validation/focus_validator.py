"""
FinOpsFlow — Day 9 (Task 4): FOCUS 1.0 Schema & Compliance Validator.

Validates standardized DataFrames or PyArrow Tables against the centralized
FOCUS 1.0 schema and configuration (`focus_schema.py`, `schema_config.py`),
explicitly separating blocking `error` issues from non-blocking `warning` issues.
"""

from dataclasses import asdict, dataclass
import json
from typing import Any

import pandas as pd
import pyarrow as pa

from standardization.schema.focus_schema import (
    FOCUS_VERSION,
    get_optional_columns,
    get_required_columns,
)
from standardization.schema.schema_config import (
    FocusColumnConfig,
    get_schema_config,
    normalize_currency_code,
    to_focus_decimal,
)


@dataclass(frozen=True)
class ValidationIssue:
    """Single schema or compliance finding classified as 'error' or 'warning'."""

    severity: str       # 'error' | 'warning'
    column: str
    rule: str
    affected_count: int
    message: str
    sample_indices: list[int]


@dataclass(frozen=True)
class FocusValidationReport:
    """Structured report summarizing FOCUS 1.0 schema validation outcomes."""

    focus_version: str
    total_records: int
    is_valid: bool
    validation_status: str     # 'passed' | 'passed_with_warnings' | 'failed'
    missing_required_columns: list[str]
    missing_optional_columns: list[str]
    error_count: int
    warning_count: int
    errors: list[ValidationIssue]
    warnings: list[ValidationIssue]

    def to_dict(self) -> dict[str, Any]:
        """Serialize validation report to a JSON-friendly dictionary."""
        return asdict(self)


def _is_null_series(series: pd.Series) -> pd.Series:
    """Identify None/NaN and blank strings without mutating the source series."""
    null_mask = series.isna()
    if pd.api.types.is_string_dtype(series) or series.dtype == object:
        blank_mask = series.astype("string").str.strip().eq("").fillna(False)
        return null_mask | blank_mask
    return null_mask


def _validate_column_values(
    df: pd.DataFrame,
    col: str,
    cfg: FocusColumnConfig,
    issues: list[ValidationIssue],
) -> None:
    """Validate nullability, data type, enums, patterns, and sign for one column."""
    series = df[col]
    null_mask = _is_null_series(series)
    null_count = int(null_mask.sum())
    rules = cfg.validation_rules

    # 1. Nullability check (errors vs warnings)
    if null_count > 0 and rules.null_severity in ("error", "warning"):
        issues.append(
            ValidationIssue(
                severity=rules.null_severity,
                column=col,
                rule="nullability",
                affected_count=null_count,
                message=(
                    f"Column '{col}' has {null_count} null value(s) "
                    f"({rules.conditional_note or 'non-null expected'})."
                ),
                sample_indices=df.index[null_mask].tolist()[:10],
            )
        )

    non_null_idx = df.index[~null_mask].tolist()
    if not non_null_idx:
        return

    # 2. Data-type & format checks reusing schema_config helpers
    if cfg.data_type == "decimal":
        bad_dec_idx: list[int] = []
        neg_idx: list[int] = []
        for idx in non_null_idx:
            try:
                dec = to_focus_decimal(df.at[idx, col])
            except ValueError:
                bad_dec_idx.append(int(idx))
                continue
            if dec is not None and dec < 0 and not rules.allow_negative:
                neg_idx.append(int(idx))

        if bad_dec_idx:
            issues.append(
                ValidationIssue(
                    severity="error",
                    column=col,
                    rule="decimal_type",
                    affected_count=len(bad_dec_idx),
                    message=f"Column '{col}' contains {len(bad_dec_idx)} invalid decimal value(s).",
                    sample_indices=bad_dec_idx[:10],
                )
            )
        if neg_idx:
            issues.append(
                ValidationIssue(
                    severity="error",
                    column=col,
                    rule="non_negative_quantity",
                    affected_count=len(neg_idx),
                    message=f"Column '{col}' contains {len(neg_idx)} negative quantity value(s).",
                    sample_indices=neg_idx[:10],
                )
            )

    elif cfg.data_type == "currency":
        bad_curr_idx: list[int] = []
        for idx in non_null_idx:
            try:
                normalize_currency_code(df.at[idx, col])
            except ValueError:
                bad_curr_idx.append(int(idx))
        if bad_curr_idx:
            issues.append(
                ValidationIssue(
                    severity="error",
                    column=col,
                    rule="currency_format",
                    affected_count=len(bad_curr_idx),
                    message=f"Column '{col}' has {len(bad_curr_idx)} invalid ISO 4217 currency code(s).",
                    sample_indices=bad_curr_idx[:10],
                )
            )

    elif cfg.data_type == "datetime_utc":
        parsed = pd.to_datetime(series.loc[non_null_idx], utc=True, errors="coerce")
        bad_ts = parsed.isna()
        if bad_ts.any():
            bad_idx = [int(i) for i in parsed.index[bad_ts].tolist()]
            issues.append(
                ValidationIssue(
                    severity="error",
                    column=col,
                    rule="datetime_utc_type",
                    affected_count=len(bad_idx),
                    message=f"Column '{col}' has {len(bad_idx)} unparseable UTC timestamp(s).",
                    sample_indices=bad_idx[:10],
                )
            )

    # 3. Allowed enum values (ChargeCategory, ServiceCategory)
    if rules.allowed_values is not None:
        allowed_set = set(rules.allowed_values)
        cleaned_vals = series.loc[non_null_idx].astype("string").str.strip()
        bad_enum_mask = ~cleaned_vals.isin(allowed_set)
        if bad_enum_mask.any():
            bad_idx = [int(i) for i in cleaned_vals.index[bad_enum_mask].tolist()]
            bad_samples = sorted(set(cleaned_vals[bad_enum_mask].tolist()))[:5]
            issues.append(
                ValidationIssue(
                    severity="error",
                    column=col,
                    rule="allowed_values",
                    affected_count=len(bad_idx),
                    message=(
                        f"Column '{col}' contains {len(bad_idx)} value(s) outside FOCUS {FOCUS_VERSION} "
                        f"taxonomy: {bad_samples}"
                    ),
                    sample_indices=bad_idx[:10],
                )
            )

    # 4. Period ordering (e.g., ChargePeriodEnd > ChargePeriodStart)
    if rules.must_be_after_column and rules.must_be_after_column in df.columns:
        start_col = rules.must_be_after_column
        start_ts = pd.to_datetime(df[start_col], utc=True, errors="coerce")
        end_ts = pd.to_datetime(series, utc=True, errors="coerce")
        both_ok = start_ts.notna() & end_ts.notna()
        bad_order = both_ok & (end_ts <= start_ts)
        if bad_order.any():
            bad_idx = [int(i) for i in df.index[bad_order].tolist()]
            issues.append(
                ValidationIssue(
                    severity="error",
                    column=col,
                    rule="period_ordering",
                    affected_count=len(bad_idx),
                    message=f"Column '{col}' must be strictly after '{start_col}'.",
                    sample_indices=bad_idx[:10],
                )
            )


def _validate_focus_cross_column_rules(
    df: pd.DataFrame,
    issues: list[ValidationIssue],
) -> None:
    """Validate FOCUS 1.0 conditional relationships across ChargeCategory and quantities."""
    if "ChargeCategory" not in df.columns:
        return

    charge_cat = df["ChargeCategory"].astype("string").str.strip()

    if "PricingQuantity" in df.columns:
        pq_null = _is_null_series(df["PricingQuantity"])
        tax_with_pq = (charge_cat == "Tax") & (~pq_null)
        if tax_with_pq.any():
            bad_idx = [int(i) for i in df.index[tax_with_pq].tolist()]
            issues.append(
                ValidationIssue(
                    severity="error",
                    column="PricingQuantity",
                    rule="focus_tax_pricing_quantity",
                    affected_count=len(bad_idx),
                    message="FOCUS 1.0 requires PricingQuantity to be null when ChargeCategory == 'Tax'.",
                    sample_indices=bad_idx[:10],
                )
            )

        usage_missing_pq = charge_cat.isin({"Usage", "Purchase"}) & pq_null
        if usage_missing_pq.any():
            bad_idx = [int(i) for i in df.index[usage_missing_pq].tolist()]
            issues.append(
                ValidationIssue(
                    severity="error",
                    column="PricingQuantity",
                    rule="focus_usage_pricing_quantity",
                    affected_count=len(bad_idx),
                    message="FOCUS 1.0 requires PricingQuantity for Usage and Purchase charges.",
                    sample_indices=bad_idx[:10],
                )
            )

    if "ConsumedQuantity" in df.columns:
        cq_null = _is_null_series(df["ConsumedQuantity"])
        non_usage_with_cq = (charge_cat != "Usage") & (~cq_null)
        if non_usage_with_cq.any():
            bad_idx = [int(i) for i in df.index[non_usage_with_cq].tolist()]
            issues.append(
                ValidationIssue(
                    severity="error",
                    column="ConsumedQuantity",
                    rule="focus_non_usage_consumed_quantity",
                    affected_count=len(bad_idx),
                    message="FOCUS 1.0 requires ConsumedQuantity to be null when ChargeCategory != 'Usage'.",
                    sample_indices=bad_idx[:10],
                )
            )

        usage_missing_cq = (charge_cat == "Usage") & cq_null
        if usage_missing_cq.any():
            bad_idx = [int(i) for i in df.index[usage_missing_cq].tolist()]
            issues.append(
                ValidationIssue(
                    severity="warning",
                    column="ConsumedQuantity",
                    rule="focus_usage_consumed_quantity",
                    affected_count=len(bad_idx),
                    message="Usage rows should normally populate ConsumedQuantity when measurement is supported.",
                    sample_indices=bad_idx[:10],
                )
            )


def validate_focus_schema(data: pd.DataFrame | pa.Table) -> FocusValidationReport:
    """
    Validate a standardized DataFrame or PyArrow Table against FOCUS 1.0 rules.

    Distinguishes blocking `errors` (missing required columns, non-null violations,
    invalid types/currencies/enums, invalid period ranges) from `warnings`
    (missing optional columns or unavailable synthetic-sample columns like ListCost).
    """
    df = data.to_pandas() if isinstance(data, pa.Table) else data
    config_map = get_schema_config()
    present_cols = set(df.columns.tolist())

    missing_required = [c for c in get_required_columns() if c not in present_cols]
    missing_optional = [c for c in get_optional_columns() if c not in present_cols]

    issues: list[ValidationIssue] = []

    if missing_required:
        issues.append(
            ValidationIssue(
                severity="error",
                column=",".join(missing_required),
                rule="missing_required_columns",
                affected_count=len(missing_required),
                message=f"Missing {len(missing_required)} required FOCUS 1.0 column(s): {missing_required}",
                sample_indices=[],
            )
        )

    if missing_optional:
        issues.append(
            ValidationIssue(
                severity="warning",
                column=",".join(missing_optional),
                rule="missing_optional_columns",
                affected_count=len(missing_optional),
                message=f"Optional/conditional FOCUS column(s) omitted: {missing_optional}",
                sample_indices=[],
            )
        )

    if df.empty:
        issues.append(
            ValidationIssue(
                severity="error",
                column="*",
                rule="non_empty_dataset",
                affected_count=0,
                message="Standardized FOCUS dataset contains 0 records.",
                sample_indices=[],
            )
        )
    else:
        for col, cfg in config_map.items():
            if col in present_cols:
                _validate_column_values(df, col, cfg, issues)
        _validate_focus_cross_column_rules(df, issues)

    errors = [item for item in issues if item.severity == "error"]
    warnings = [item for item in issues if item.severity == "warning"]

    if errors:
        status = "failed"
    elif warnings:
        status = "passed_with_warnings"
    else:
        status = "passed"

    return FocusValidationReport(
        focus_version=FOCUS_VERSION,
        total_records=len(df),
        is_valid=(len(errors) == 0),
        validation_status=status,
        missing_required_columns=missing_required,
        missing_optional_columns=missing_optional,
        error_count=len(errors),
        warning_count=len(warnings),
        errors=errors,
        warnings=warnings,
    )


if __name__ == "__main__":
    from standardization.schema.schema_config import dataframe_to_focus_arrow_table

    strict_df = pd.DataFrame(
        [
            {
                "ProviderName": "AWS",
                "PublisherName": "Amazon Web Services",
                "BillingAccountId": "111122223333",
                "BillingAccountName": "Production-Main",
                "BillingPeriodStart": "2026-12-01T00:00:00Z",
                "BillingPeriodEnd": "2027-01-01T00:00:00Z",
                "BillingCurrency": "INR",
                "PricingCurrency": "INR",
                "ChargePeriodStart": "2026-12-01T00:00:00Z",
                "ChargePeriodEnd": "2026-12-02T00:00:00Z",
                "ChargeCategory": "Usage",
                "ChargeDescription": "AmazonEC2 m5.large instance hours",
                "ServiceName": "AmazonEC2",
                "ServiceCategory": "Compute",
                "ResourceId": "i-0f9e8d7c6b5a43210",
                "ResourceType": "EC2 Instance",
                "BilledCost": "29494.080000",
                "EffectiveCost": "29494.080000",
                "ListCost": "32000.000000",
                "ContractedCost": "29494.080000",
                "PricingQuantity": "66.500000",
                "PricingUnit": "Hours",
                "ConsumedQuantity": "66.500000",
                "ConsumedUnit": "Hours",
            }
        ]
    )
    arrow_tbl = dataframe_to_focus_arrow_table(strict_df)
    print("=== 1. Strict Valid FOCUS Arrow Table ===")
    print(json.dumps(validate_focus_schema(arrow_tbl).to_dict(), indent=2))
