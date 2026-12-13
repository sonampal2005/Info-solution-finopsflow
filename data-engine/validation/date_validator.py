"""
FinOpsFlow — Day 4 (Task 4): Provider-Aware Billing Date Validator.

Validates billing date columns for missing values, invalid formats, and
start/end range consistency, converts valid dates into standardized UTC
internal datetime types, and isolates invalid records for investigation.
"""

from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd

from validation.cost_validator import _extract_flagged_df
from validation.schema_validator import UnsupportedProviderError


PROVIDER_DATE_CONFIG: dict[str, dict[str, str | None]] = {
    "AWS": {
        "start_column": "lineItem/UsageStartDate",
        "end_column": "lineItem/UsageEndDate",
    },
    "Azure": {
        "start_column": "Date",
        "end_column": None,
    },
}


@dataclass(frozen=True)
class DateValidationResult:
    """Structured outcome of billing date validation and standardization."""

    provider_name: str
    start_column: str
    end_column: str | None
    total_records: int
    valid_count: int
    invalid_count: int
    missing_date_indices: list[int]
    invalid_format_indices: list[int]
    inconsistent_range_indices: list[int]
    invalid_row_indices: list[int]
    standardized_dtype: str
    standardized_df: pd.DataFrame
    invalid_records: pd.DataFrame

    def to_dict(self) -> dict[str, Any]:
        """Serialize summary metrics (excluding DataFrames) to a plain dictionary."""
        data = asdict(self)
        data.pop("standardized_df", None)
        data.pop("invalid_records", None)
        return data


def _null_or_blank_mask(series: pd.Series) -> pd.Series:
    """Return boolean mask marking NaN/None or blank strings."""
    is_null = series.isna()
    if pd.api.types.is_string_dtype(series) or series.dtype == object:
        is_blank = series.astype("string").str.strip().eq("").fillna(False)
        return is_null | is_blank
    return is_null


def validate_dates(df: pd.DataFrame, provider_name: str) -> DateValidationResult:
    """
    Validate billing date fields and convert valid dates to UTC datetime64.

    Checks:
      1. Missing/blank date values.
      2. Unparseable date strings.
      3. Range consistency when both start and end columns exist (end >= start).

    Returns a DateValidationResult containing a standardized copy of valid rows
    alongside separated invalid_records annotated with validation_reason.
    """
    if provider_name not in PROVIDER_DATE_CONFIG:
        supported = ", ".join(sorted(PROVIDER_DATE_CONFIG))
        raise UnsupportedProviderError(
            f"Unsupported provider '{provider_name}'. Supported providers: {supported}"
        )

    cfg = PROVIDER_DATE_CONFIG[provider_name]
    start_col = cfg["start_column"]
    end_col = cfg["end_column"]

    if start_col not in df.columns:
        raise KeyError(f"Required date column '{start_col}' not found in DataFrame")
    if end_col and end_col not in df.columns:
        raise KeyError(f"Required end date column '{end_col}' not found in DataFrame")

    start_missing = _null_or_blank_mask(df[start_col])
    parsed_start = pd.to_datetime(df[start_col], utc=True, errors="coerce")
    start_bad_fmt = (~start_missing) & parsed_start.isna()

    end_missing = pd.Series(False, index=df.index)
    end_bad_fmt = pd.Series(False, index=df.index)
    inconsistent_mask = pd.Series(False, index=df.index)
    parsed_end: pd.Series | None = None

    if end_col:
        end_missing = _null_or_blank_mask(df[end_col])
        parsed_end = pd.to_datetime(df[end_col], utc=True, errors="coerce")
        end_bad_fmt = (~end_missing) & parsed_end.isna()

        both_valid = (~start_missing) & (~start_bad_fmt) & (~end_missing) & (~end_bad_fmt)
        inconsistent_mask = both_valid & (parsed_end < parsed_start)

    missing_indices = df.index[start_missing | end_missing].tolist()
    bad_fmt_indices = df.index[(start_bad_fmt | end_bad_fmt) & ~(start_missing | end_missing)].tolist()
    inconsistent_indices = df.index[inconsistent_mask].tolist()

    reasons: dict[int, str] = {}
    for idx in missing_indices:
        reasons[idx] = "missing_billing_date"
    for idx in bad_fmt_indices:
        reasons[idx] = "invalid_date_format"
    for idx in inconsistent_indices:
        reasons[idx] = "inconsistent_date_range (end_date < start_date)"

    invalid_indices = sorted(reasons)
    valid_mask = ~df.index.isin(invalid_indices)

    standardized_df = df.loc[valid_mask].copy()
    standardized_df[start_col] = parsed_start.loc[valid_mask]
    if end_col and parsed_end is not None:
        standardized_df[end_col] = parsed_end.loc[valid_mask]

    return DateValidationResult(
        provider_name=provider_name,
        start_column=start_col,
        end_column=end_col,
        total_records=len(df),
        valid_count=int(valid_mask.sum()),
        invalid_count=len(invalid_indices),
        missing_date_indices=missing_indices,
        invalid_format_indices=bad_fmt_indices,
        inconsistent_range_indices=inconsistent_indices,
        invalid_row_indices=invalid_indices,
        standardized_dtype=str(standardized_df[start_col].dtype),
        standardized_df=standardized_df,
        invalid_records=_extract_flagged_df(df, invalid_indices, reasons),
    )
