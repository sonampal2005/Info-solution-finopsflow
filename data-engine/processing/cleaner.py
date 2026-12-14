"""
FinOpsFlow — Day 5 (Task 1): Provider-Aware Billing Data Cleaner.

Cleans validated billing records without modifying raw source files or altering
financial amounts:
  - Fills permitted missing metadata fields (e.g. ResourceId -> 'Unallocated')
  - Trims and normalizes inconsistent string values (whitespace, currency case)
  - Standardizes billing date representations to UTC
  - Verifies that financial totals remain unchanged before and after cleaning
"""

from dataclasses import asdict, dataclass
import math
from typing import Any

import pandas as pd

from validation.schema_validator import UnsupportedProviderError


PROVIDER_CLEANING_CONFIG: dict[str, dict[str, Any]] = {
    "AWS": {
        "cost_column": "lineItem/UnblendedCost",
        "date_columns": ["lineItem/UsageStartDate", "lineItem/UsageEndDate"],
        "uppercase_columns": ["lineItem/CurrencyCode"],
        "default_fills": {
            "lineItem/ResourceId": "Unallocated",
            "lineItem/UsageType": "Unspecified",
            "lineItem/LineItemType": "Usage",
        },
    },
    "Azure": {
        "cost_column": "CostInBillingCurrency",
        "date_columns": ["Date"],
        "uppercase_columns": ["BillingCurrency"],
        "default_fills": {
            "ResourceId": "Unallocated",
            "ResourceGroup": "Unassigned",
            "MeterName": "Unspecified",
            "UnitOfMeasure": "Unspecified",
        },
    },
}


@dataclass(frozen=True)
class CleaningResult:
    """Summary and output DataFrame produced by cleaning a billing dataset."""

    provider_name: str
    records_in: int
    records_out: int
    filled_null_counts: dict[str, int]
    cleaned_string_columns: list[str]
    standardized_date_columns: list[str]
    cost_total_before: float
    cost_total_after: float
    financial_totals_preserved: bool
    cleaned_df: pd.DataFrame

    def to_dict(self) -> dict[str, Any]:
        """Serialize cleaning metadata (excluding DataFrame) to a dictionary."""
        data = asdict(self)
        data.pop("cleaned_df", None)
        return data


def _clean_text_series(series: pd.Series, uppercase: bool = False) -> pd.Series:
    """Trim whitespace, collapse internal runs of spaces, and optionally uppercase."""
    # Convert empty/whitespace-only strings to <NA> so permitted default fills catch them.
    cleaned = (
        series.astype("string")
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
    )
    cleaned = cleaned.mask(cleaned == "", pd.NA)
    if uppercase:
        cleaned = cleaned.str.upper()
    return cleaned


def clean_billing_data(df: pd.DataFrame, provider_name: str) -> CleaningResult:
    """
    Clean a validated billing DataFrame while preserving financial accuracy.

    Args:
        df: Validated billing DataFrame (e.g., `ValidationOutcome.valid_df`).
        provider_name: Cloud provider name ('AWS' or 'Azure').

    Returns:
        CleaningResult with cleaned_df and audit metadata.

    Raises:
        UnsupportedProviderError: If provider_name is not configured.
        ValueError: If financial totals change unexpectedly during cleaning.
    """
    if provider_name not in PROVIDER_CLEANING_CONFIG:
        supported = ", ".join(sorted(PROVIDER_CLEANING_CONFIG))
        raise UnsupportedProviderError(
            f"Unsupported provider '{provider_name}'. Supported providers: {supported}"
        )

    cfg = PROVIDER_CLEANING_CONFIG[provider_name]
    cost_col: str = cfg["cost_column"]
    date_cols: list[str] = cfg["date_columns"]
    uppercase_cols: set[str] = set(cfg["uppercase_columns"])
    default_fills: dict[str, str] = cfg["default_fills"]

    cleaned_df = df.copy()
    cost_before = float(pd.to_numeric(cleaned_df[cost_col], errors="raise").sum())

    # 1. Clean inconsistent strings on text columns (skip datetime columns)
    cleaned_string_cols: list[str] = []
    for col in cleaned_df.columns:
        if col in date_cols:
            continue
        series = cleaned_df[col]
        if pd.api.types.is_string_dtype(series) or series.dtype == object:
            cleaned_df[col] = _clean_text_series(series, uppercase=(col in uppercase_cols))
            cleaned_string_cols.append(col)

    # 2. Fill permitted missing values according to provider rules
    filled_counts: dict[str, int] = {}
    for col, fill_val in default_fills.items():
        if col not in cleaned_df.columns:
            continue
        null_count = int(cleaned_df[col].isna().sum())
        if null_count > 0:
            cleaned_df[col] = cleaned_df[col].fillna(fill_val)
            filled_counts[col] = null_count

    # 3. Standardize date representations to UTC datetime64
    standardized_dates: list[str] = []
    for col in date_cols:
        if col in cleaned_df.columns:
            cleaned_df[col] = pd.to_datetime(cleaned_df[col], utc=True, errors="raise")
            standardized_dates.append(col)

    # 4. Verify financial totals remain exact
    cost_after = float(pd.to_numeric(cleaned_df[cost_col], errors="raise").sum())
    totals_preserved = math.isclose(cost_before, cost_after, rel_tol=1e-9, abs_tol=1e-6)
    if not totals_preserved:
        raise ValueError(
            f"Financial total mismatch after cleaning ({cost_before} vs {cost_after})"
        )

    return CleaningResult(
        provider_name=provider_name,
        records_in=len(df),
        records_out=len(cleaned_df),
        filled_null_counts=filled_counts,
        cleaned_string_columns=cleaned_string_cols,
        standardized_date_columns=standardized_dates,
        cost_total_before=round(cost_before, 2),
        cost_total_after=round(cost_after, 2),
        financial_totals_preserved=totals_preserved,
        cleaned_df=cleaned_df,
    )
