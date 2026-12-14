"""
FinOpsFlow — Day 5 (Task 3): Provider-Aware Data Type Normalizer.

Enforces explicit, Parquet-ready Pandas/Arrow-compatible column types:
  - Date columns  -> datetime64[us, UTC]
  - Cost & usage  -> float64
  - Text & IDs    -> string (trimmed, consistent)

Handles conversion errors cleanly via strict failure or error reporting.
"""

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd

from processing.cleaner import _clean_text_series
from validation.schema_validator import UnsupportedProviderError


class TypeNormalizationError(ValueError):
    """Raised when a column contains values that cannot be cast to the target type."""


PROVIDER_TYPE_SCHEMAS: dict[str, dict[str, list[str]]] = {
    "AWS": {
        "datetime": ["lineItem/UsageStartDate", "lineItem/UsageEndDate"],
        "float64": ["lineItem/UsageAmount", "lineItem/UnblendedCost"],
        "string": [
            "identity/LineItemId",
            "lineItem/UsageAccountId",
            "lineItem/LineItemType",
            "ProductCode",
            "lineItem/UsageType",
            "lineItem/ResourceId",
            "lineItem/CurrencyCode",
        ],
    },
    "Azure": {
        "datetime": ["Date"],
        "float64": ["Quantity", "CostInBillingCurrency"],
        "string": [
            "SubscriptionId",
            "ResourceGroup",
            "ConsumedService",
            "MeterCategory",
            "MeterName",
            "ResourceId",
            "UnitOfMeasure",
            "BillingCurrency",
        ],
    },
}


@dataclass(frozen=True)
class TypeNormalizationResult:
    """Summary and normalized DataFrame produced by type normalization."""

    provider_name: str
    records_count: int
    column_dtypes: dict[str, str]
    converted_columns: dict[str, list[str]]
    conversion_errors: list[dict[str, Any]]
    normalized_df: pd.DataFrame

    def to_dict(self) -> dict[str, Any]:
        """Serialize type normalization metadata (excluding DataFrame)."""
        data = asdict(self)
        data.pop("normalized_df", None)
        return data


def normalize_types(
    df: pd.DataFrame,
    provider_name: str,
    strict: bool = True,
) -> TypeNormalizationResult:
    """
    Cast date, numeric, and text columns to strict, Parquet-ready dtypes.

    Args:
        df: Cleaned billing DataFrame.
        provider_name: Cloud provider name ('AWS' or 'Azure').
        strict: If True, raise TypeNormalizationError on any failed conversion.
            If False, record failed columns in `conversion_errors`.

    Returns:
        TypeNormalizationResult with normalized_df and dtype metadata.
    """
    if provider_name not in PROVIDER_TYPE_SCHEMAS:
        supported = ", ".join(sorted(PROVIDER_TYPE_SCHEMAS))
        raise UnsupportedProviderError(
            f"Unsupported provider '{provider_name}'. Supported providers: {supported}"
        )

    schema = PROVIDER_TYPE_SCHEMAS[provider_name]
    out_df = df.copy()
    errors: list[dict[str, Any]] = []
    converted: dict[str, list[str]] = {"datetime": [], "float64": [], "string": []}

    # 1. Convert date columns to UTC datetime64
    for col in schema["datetime"]:
        if col not in out_df.columns:
            continue
        non_null_before = out_df[col].notna()
        parsed = pd.to_datetime(out_df[col], utc=True, errors="coerce")
        failed_mask = non_null_before & parsed.isna()
        if failed_mask.any():
            err = {
                "column": col,
                "target_type": "datetime64[UTC]",
                "failed_count": int(failed_mask.sum()),
                "failed_indices": out_df.index[failed_mask].tolist(),
            }
            if strict:
                raise TypeNormalizationError(
                    f"Failed parsing datetime values in '{col}' at indices {err['failed_indices']}"
                )
            errors.append(err)
        out_df[col] = parsed
        converted["datetime"].append(col)

    # 2. Convert cost and usage fields to float64
    for col in schema["float64"]:
        if col not in out_df.columns:
            continue
        non_null_before = out_df[col].notna()
        parsed_num = pd.to_numeric(out_df[col], errors="coerce").astype("float64")
        non_finite = (~parsed_num.isna()) & (~np.isfinite(parsed_num.fillna(0.0)))
        failed_mask = (non_null_before & parsed_num.isna()) | non_finite
        if failed_mask.any():
            err = {
                "column": col,
                "target_type": "float64",
                "failed_count": int(failed_mask.sum()),
                "failed_indices": out_df.index[failed_mask].tolist(),
            }
            if strict:
                raise TypeNormalizationError(
                    f"Failed converting numeric values in '{col}' at indices {err['failed_indices']}"
                )
            errors.append(err)
        out_df[col] = parsed_num
        converted["float64"].append(col)

    # 3. Normalize text fields to clean string dtype
    typed_cols = set(schema["datetime"]) | set(schema["float64"])
    string_cols = [c for c in schema["string"] if c in out_df.columns]
    extra_text_cols = [
        c
        for c in out_df.columns
        if c not in typed_cols and c not in string_cols and (
            pd.api.types.is_string_dtype(out_df[c]) or out_df[c].dtype == object
        )
    ]
    for col in string_cols + extra_text_cols:
        out_df[col] = _clean_text_series(out_df[col])
        converted["string"].append(col)

    return TypeNormalizationResult(
        provider_name=provider_name,
        records_count=len(out_df),
        column_dtypes={col: str(dtype) for col, dtype in out_df.dtypes.items()},
        converted_columns=converted,
        conversion_errors=errors,
        normalized_df=out_df,
    )
