"""
FinOpsFlow — Day 4 (Task 2): Provider-Aware Missing Value Detector.

Detects null and blank-string values across columns, computes missing percentages,
and classifies columns by handling policy:
  - 'reject': Critical cost, date, account, or service identifiers (quarantine row)
  - 'review': Important operational metrics such as usage quantity (flag for review)
  - 'handle': Optional/nullable resource metadata such as ResourceId (safe default later)
"""

from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd

from validation.schema_validator import UnsupportedProviderError


PROVIDER_NULL_POLICIES: dict[str, dict[str, set[str]]] = {
    "AWS": {
        "reject": {
            "identity/LineItemId",
            "lineItem/UsageAccountId",
            "lineItem/UsageStartDate",
            "lineItem/UsageEndDate",
            "ProductCode",
            "lineItem/UnblendedCost",
            "lineItem/CurrencyCode",
        },
        "review": {"lineItem/UsageAmount"},
        "handle": {"lineItem/ResourceId", "lineItem/UsageType", "lineItem/LineItemType"},
    },
    "Azure": {
        "reject": {
            "Date",
            "SubscriptionId",
            "ConsumedService",
            "MeterCategory",
            "CostInBillingCurrency",
            "BillingCurrency",
        },
        "review": {"Quantity"},
        "handle": {"ResourceId", "ResourceGroup", "MeterName", "UnitOfMeasure"},
    },
}


@dataclass(frozen=True)
class ColumnNullSummary:
    """Missing-value metrics and policy action for a single column."""

    column_name: str
    missing_count: int
    missing_percentage: float
    handling_action: str


@dataclass(frozen=True)
class NullValidationResult:
    """Structured missing-value report preserving problematic row indices."""

    provider_name: str
    total_records: int
    total_missing_cells: int
    columns_with_missing: dict[str, ColumnNullSummary]
    rejected_row_indices: list[int]
    review_row_indices: list[int]
    handled_row_indices: list[int]
    has_blocking_nulls: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize validation summary to a plain dictionary."""
        return asdict(self)


def _classify_column(column_name: str, provider_name: str) -> str:
    """Determine handling policy ('reject', 'review', or 'handle') for a column."""
    policies = PROVIDER_NULL_POLICIES[provider_name]
    for action in ("reject", "review", "handle"):
        if column_name in policies[action]:
            return action
    return "handle"


def _missing_mask(series: pd.Series) -> pd.Series:
    """Return a boolean Series marking NaN/None and empty/whitespace-only strings."""
    is_null = series.isna()
    if pd.api.types.is_string_dtype(series) or series.dtype == object:
        is_blank = series.astype("string").str.strip().eq("").fillna(False)
        return is_null | is_blank
    return is_null


def validate_nulls(df: pd.DataFrame, provider_name: str) -> NullValidationResult:
    """
    Inspect a billing DataFrame for missing/blank values using provider-specific rules.

    Args:
        df: Ingested billing DataFrame.
        provider_name: Cloud provider name ('AWS' or 'Azure').

    Returns:
        NullValidationResult with per-column percentages and separated row indices.

    Raises:
        UnsupportedProviderError: If provider_name is not configured.
    """
    if provider_name not in PROVIDER_NULL_POLICIES:
        supported = ", ".join(sorted(PROVIDER_NULL_POLICIES))
        raise UnsupportedProviderError(
            f"Unsupported provider '{provider_name}'. Supported providers: {supported}"
        )

    total_records = len(df)
    columns_with_missing: dict[str, ColumnNullSummary] = {}
    action_indices: dict[str, set[int]] = {"reject": set(), "review": set(), "handle": set()}
    total_missing_cells = 0

    for col in df.columns:
        mask = _missing_mask(df[col])
        missing_count = int(mask.sum())
        if missing_count == 0:
            continue

        total_missing_cells += missing_count
        pct = round((missing_count / total_records) * 100, 2) if total_records > 0 else 0.0
        action = _classify_column(col, provider_name)

        columns_with_missing[col] = ColumnNullSummary(
            column_name=col,
            missing_count=missing_count,
            missing_percentage=pct,
            handling_action=action,
        )
        action_indices[action].update(df.index[mask].tolist())

    rejected = sorted(action_indices["reject"])
    # Exclude already-rejected rows from review/handled sets so each row has one primary bucket.
    review = sorted(action_indices["review"] - action_indices["reject"])
    handled = sorted(action_indices["handle"] - action_indices["reject"] - action_indices["review"])

    return NullValidationResult(
        provider_name=provider_name,
        total_records=total_records,
        total_missing_cells=total_missing_cells,
        columns_with_missing=columns_with_missing,
        rejected_row_indices=rejected,
        review_row_indices=review,
        handled_row_indices=handled,
        has_blocking_nulls=(len(rejected) > 0),
    )
