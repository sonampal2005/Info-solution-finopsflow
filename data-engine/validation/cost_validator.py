"""
FinOpsFlow — Day 4 (Task 3): Provider-Aware Cost Validator.

Validates numeric cost fields, detects non-numeric strings and unexpected nulls,
distinguishes legitimate billing credits from unusual negative charges, and keeps
invalid/flagged records separate for investigation without dropping source rows.
"""

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd

from validation.schema_validator import UnsupportedProviderError


PROVIDER_COST_CONFIG: dict[str, dict[str, Any]] = {
    "AWS": {
        "cost_column": "lineItem/UnblendedCost",
        "line_type_column": "lineItem/LineItemType",
        "credit_types": {"Credit", "Refund", "EdpDiscount", "BundledDiscount", "SavingsPlanNegation"},
    },
    "Azure": {
        "cost_column": "CostInBillingCurrency",
        "line_type_column": "ChargeType",
        "credit_types": {"Credit", "Refund"},
    },
}


@dataclass(frozen=True)
class CostValidationResult:
    """Structured outcome of cost validation without mutating the input dataset."""

    provider_name: str
    cost_column: str
    total_records: int
    valid_count: int
    invalid_count: int
    null_cost_indices: list[int]
    invalid_string_indices: list[int]
    legitimate_credit_indices: list[int]
    unusual_negative_indices: list[int]
    invalid_row_indices: list[int]
    invalid_records: pd.DataFrame
    unusual_negative_records: pd.DataFrame

    def to_dict(self) -> dict[str, Any]:
        """Serialize summary metrics (excluding DataFrames) to a plain dictionary."""
        data = asdict(self)
        data.pop("invalid_records", None)
        data.pop("unusual_negative_records", None)
        return data


def _extract_flagged_df(
    df: pd.DataFrame,
    indices: list[int],
    reasons: dict[int, str],
) -> pd.DataFrame:
    """Build a copy of flagged rows annotated with their validation reason."""
    if not indices:
        empty = df.iloc[0:0].copy()
        empty["validation_reason"] = pd.Series(dtype="str")
        return empty

    flagged = df.loc[indices].copy()
    flagged["validation_reason"] = [reasons[idx] for idx in indices]
    return flagged


def validate_costs(df: pd.DataFrame, provider_name: str) -> CostValidationResult:
    """
    Validate the provider's cost column for nulls, invalid strings, and negative values.

    - Nulls, non-numeric strings, and +/-inf are classified as invalid (quarantined).
    - Negative costs on explicit Credit/Refund line types are recognized as valid credits.
    - Negative costs without a credit indicator are flagged in `unusual_negative_records`
      for FinOps review instead of being automatically rejected.
    """
    if provider_name not in PROVIDER_COST_CONFIG:
        supported = ", ".join(sorted(PROVIDER_COST_CONFIG))
        raise UnsupportedProviderError(
            f"Unsupported provider '{provider_name}'. Supported providers: {supported}"
        )

    cfg = PROVIDER_COST_CONFIG[provider_name]
    cost_col = cfg["cost_column"]
    if cost_col not in df.columns:
        raise KeyError(f"Required cost column '{cost_col}' not found in DataFrame")

    raw_series = df[cost_col]
    is_null = raw_series.isna()
    if pd.api.types.is_string_dtype(raw_series) or raw_series.dtype == object:
        is_null = is_null | raw_series.astype("string").str.strip().eq("").fillna(False)

    numeric_vals = pd.to_numeric(raw_series, errors="coerce")
    is_non_numeric = (~is_null) & numeric_vals.isna()
    is_infinite = (~is_null) & (~numeric_vals.isna()) & (~np.isfinite(numeric_vals.fillna(0.0)))

    null_indices = df.index[is_null].tolist()
    invalid_str_indices = df.index[is_non_numeric | is_infinite].tolist()
    invalid_indices = sorted(set(null_indices) | set(invalid_str_indices))

    reasons: dict[int, str] = {}
    for idx in null_indices:
        reasons[idx] = "unexpected_null_cost"
    for idx in invalid_str_indices:
        reasons[idx] = "invalid_numeric_cost"

    # Evaluate negative numbers on otherwise valid numeric rows
    is_negative = (~is_null) & (~is_non_numeric) & (~is_infinite) & (numeric_vals < 0)
    line_type_col = cfg["line_type_column"]
    credit_types = cfg["credit_types"]

    legit_credits: list[int] = []
    unusual_negatives: list[int] = []
    review_reasons: dict[int, str] = {}

    for idx in df.index[is_negative].tolist():
        line_type = str(df.at[idx, line_type_col]).strip() if line_type_col in df.columns else ""
        if line_type in credit_types:
            legit_credits.append(idx)
        else:
            unusual_negatives.append(idx)
            review_reasons[idx] = f"unusual_negative_cost (line_type='{line_type or 'N/A'}')"

    return CostValidationResult(
        provider_name=provider_name,
        cost_column=cost_col,
        total_records=len(df),
        valid_count=len(df) - len(invalid_indices),
        invalid_count=len(invalid_indices),
        null_cost_indices=null_indices,
        invalid_string_indices=invalid_str_indices,
        legitimate_credit_indices=legit_credits,
        unusual_negative_indices=unusual_negatives,
        invalid_row_indices=invalid_indices,
        invalid_records=_extract_flagged_df(df, invalid_indices, reasons),
        unusual_negative_records=_extract_flagged_df(df, unusual_negatives, review_reasons),
    )
