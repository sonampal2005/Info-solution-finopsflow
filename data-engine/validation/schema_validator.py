"""
FinOpsFlow — Day 4 (Task 1): Provider-Aware Required Column (Schema) Validator.

Defines required columns for each supported cloud billing provider and verifies
that ingested datasets contain all mandatory columns before value-level checks run.
"""

from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd


class UnsupportedProviderError(ValueError):
    """Raised when schema validation is requested for an unconfigured provider."""


# Provider-specific mandatory columns needed for downstream FOCUS mapping and analytics.
# Optional/nullable columns (such as ResourceId or MeterName) are intentionally excluded
# here and evaluated in downstream null/quality checks.
PROVIDER_REQUIRED_COLUMNS: dict[str, list[str]] = {
    "AWS": [
        "identity/LineItemId",
        "lineItem/UsageAccountId",
        "lineItem/UsageStartDate",
        "lineItem/UsageEndDate",
        "ProductCode",
        "lineItem/UsageAmount",
        "lineItem/UnblendedCost",
        "lineItem/CurrencyCode",
    ],
    "Azure": [
        "Date",
        "SubscriptionId",
        "ConsumedService",
        "MeterCategory",
        "Quantity",
        "CostInBillingCurrency",
        "BillingCurrency",
    ],
}


@dataclass(frozen=True)
class SchemaValidationResult:
    """Structured outcome of required-column validation for a billing dataset."""

    provider_name: str
    is_valid: bool
    required_columns: list[str]
    present_columns: list[str]
    missing_columns: list[str]
    extra_columns: list[str]

    def to_dict(self) -> dict[str, Any]:
        """Serialize result to a plain dictionary for validation reporting."""
        return asdict(self)


def get_required_columns(provider_name: str) -> list[str]:
    """
    Return the required column list for a configured billing provider.

    Raises:
        UnsupportedProviderError: If provider_name is not in PROVIDER_REQUIRED_COLUMNS.
    """
    if provider_name not in PROVIDER_REQUIRED_COLUMNS:
        supported = ", ".join(sorted(PROVIDER_REQUIRED_COLUMNS))
        raise UnsupportedProviderError(
            f"Unsupported provider '{provider_name}'. Supported providers: {supported}"
        )
    return list(PROVIDER_REQUIRED_COLUMNS[provider_name])


def validate_schema(df: pd.DataFrame, provider_name: str) -> SchemaValidationResult:
    """
    Validate that a billing DataFrame contains all required columns for its provider.

    Args:
        df: Ingested billing DataFrame.
        provider_name: Cloud provider name ('AWS' or 'Azure').

    Returns:
        SchemaValidationResult detailing missing, present, and extra columns.
    """
    required = get_required_columns(provider_name)
    actual_cols = df.columns.tolist()
    actual_set = set(actual_cols)
    required_set = set(required)

    missing = [col for col in required if col not in actual_set]
    present = [col for col in required if col in actual_set]
    extra = [col for col in actual_cols if col not in required_set]

    return SchemaValidationResult(
        provider_name=provider_name,
        is_valid=(len(missing) == 0),
        required_columns=required,
        present_columns=present,
        missing_columns=missing,
        extra_columns=extra,
    )
