"""
FinOpsFlow — Day 5 (Task 2): Provider-Aware Duplicate Detection & Reporting.

Distinguishes true duplicate billing rows from legitimate repeated usage:
  - AWS: Uses `identity/LineItemId` as the primary unique key. Two rows with
    identical date/service/cost but DIFFERENT `identity/LineItemId` values are
    legitimate repeated usage and are NEVER treated as duplicates.
  - Azure: Uses all billing columns as an exact-row composite signature when no
    LineItemId exists; records sharing (Date, MeterCategory, CostInBillingCurrency)
    on different resources are tracked as legitimate repeated usage.

By default (`drop_exact_duplicates=False`), all rows are preserved and reported.
Only exact duplicate copies are removed when `drop_exact_duplicates=True`.
"""

from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd

from validation.schema_validator import UnsupportedProviderError


PROVIDER_DEDUP_CONFIG: dict[str, dict[str, Any]] = {
    "AWS": {
        "unique_id_column": "identity/LineItemId",
        "usage_pattern_columns": [
            "lineItem/UsageStartDate",
            "ProductCode",
            "lineItem/UnblendedCost",
        ],
        "cost_column": "lineItem/UnblendedCost",
    },
    "Azure": {
        "unique_id_column": None,
        "usage_pattern_columns": ["Date", "MeterCategory", "CostInBillingCurrency"],
        "cost_column": "CostInBillingCurrency",
    },
}


@dataclass(frozen=True)
class DuplicateReport:
    """Audit summary of duplicate detection and legitimate repeated usage."""

    provider_name: str
    strategy: str
    total_records_in: int
    total_records_out: int
    exact_duplicate_count: int
    exact_duplicate_cost: float
    conflicting_id_count: int
    legitimate_repeated_usage_count: int
    duplicates_removed: bool
    exact_duplicates_df: pd.DataFrame
    conflicting_id_df: pd.DataFrame
    output_df: pd.DataFrame

    def to_dict(self) -> dict[str, Any]:
        """Serialize report metrics (excluding DataFrames) to a plain dictionary."""
        data = asdict(self)
        data.pop("exact_duplicates_df", None)
        data.pop("conflicting_id_df", None)
        data.pop("output_df", None)
        return data


def detect_duplicates(
    df: pd.DataFrame,
    provider_name: str,
    drop_exact_duplicates: bool = False,
) -> DuplicateReport:
    """
    Detect true duplicate billing records while preserving legitimate repeated usage.

    Args:
        df: Cleaned billing DataFrame.
        provider_name: Cloud provider name ('AWS' or 'Azure').
        drop_exact_duplicates: If True, drop redundant exact duplicate rows (keep='first').
            Legitimate repeated usage and conflicting-ID rows are never dropped.

    Returns:
        DuplicateReport with counts, separated duplicate DataFrames, and output_df.
    """
    if provider_name not in PROVIDER_DEDUP_CONFIG:
        supported = ", ".join(sorted(PROVIDER_DEDUP_CONFIG))
        raise UnsupportedProviderError(
            f"Unsupported provider '{provider_name}'. Supported providers: {supported}"
        )

    cfg = PROVIDER_DEDUP_CONFIG[provider_name]
    uid_col: str | None = cfg["unique_id_column"]
    pattern_cols: list[str] = [c for c in cfg["usage_pattern_columns"] if c in df.columns]
    cost_col: str = cfg["cost_column"]

    working_df = df.copy()
    exact_dup_mask = working_df.duplicated(keep="first")

    conflicting_mask = pd.Series(False, index=working_df.index)
    if uid_col and uid_col in working_df.columns:
        strategy = f"unique_id ({uid_col}) + full-row comparison"
        same_id_mask = working_df.duplicated(subset=[uid_col], keep=False)
        # Rows that share an ID but are NOT exact full-row duplicates have conflicting values.
        all_exact_mask = working_df.duplicated(keep=False)
        conflicting_mask = same_id_mask & (~all_exact_mask)
    else:
        strategy = "exact_full_row_signature"

    # Legitimate repeated usage: identical (date, service, cost) on non-duplicate rows
    non_dup_df = working_df.loc[~exact_dup_mask]
    if pattern_cols:
        repeated_pattern_mask = non_dup_df.duplicated(subset=pattern_cols, keep=False)
        repeated_usage_count = int(repeated_pattern_mask.sum())
    else:
        repeated_usage_count = 0

    exact_duplicates_df = working_df.loc[exact_dup_mask].copy()
    conflicting_id_df = working_df.loc[conflicting_mask].copy()

    if drop_exact_duplicates and not exact_duplicates_df.empty:
        output_df = working_df.loc[~exact_dup_mask].copy()
        removed = True
    else:
        output_df = working_df
        removed = False

    dup_cost = (
        float(pd.to_numeric(exact_duplicates_df[cost_col], errors="coerce").sum())
        if not exact_duplicates_df.empty
        else 0.0
    )

    return DuplicateReport(
        provider_name=provider_name,
        strategy=strategy,
        total_records_in=len(df),
        total_records_out=len(output_df),
        exact_duplicate_count=len(exact_duplicates_df),
        exact_duplicate_cost=round(dup_cost, 2),
        conflicting_id_count=len(conflicting_id_df),
        legitimate_repeated_usage_count=repeated_usage_count,
        duplicates_removed=removed,
        exact_duplicates_df=exact_duplicates_df,
        conflicting_id_df=conflicting_id_df,
        output_df=output_df,
    )
