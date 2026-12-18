"""
FinOpsFlow — Day 9 (Task 2): Reusable FOCUS 1.0 Schema Configuration.

Builds a structured, JSON-exportable configuration for every column in
`FOCUS_COLUMNS` (reusing `focus_schema.py` without duplicating column metadata)
and attaches explicit validation rules (null severity, allowed enums, patterns,
period ordering, and FOCUS 1.0 conditional notes).
"""

from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
import math
import re
from typing import Any

import pandas as pd
import pyarrow as pa

from standardization.schema.focus_schema import (
    FOCUS_CHARGE_CATEGORIES,
    FOCUS_COLUMNS,
    FOCUS_SERVICE_CATEGORIES,
    FocusColumnSpec,
    get_pyarrow_schema,
)


ISO_CURRENCY_PATTERN = r"^[A-Z]{3}$"
_ISO_CURRENCY_RE = re.compile(ISO_CURRENCY_PATTERN)
DECIMAL_PRECISION = 18
DECIMAL_SCALE = 6
DECIMAL_QUANTIZER = Decimal("0.000001")

COST_DECIMAL_FIELDS: tuple[str, ...] = (
    "BilledCost",
    "EffectiveCost",
    "ListCost",
    "ContractedCost",
)
QUANTITY_DECIMAL_FIELDS: tuple[str, ...] = ("PricingQuantity", "ConsumedQuantity")
STRING_FIELDS: tuple[str, ...] = tuple(
    col.name for col in FOCUS_COLUMNS if col.logical_type == "string"
)
CURRENCY_FIELDS: tuple[str, ...] = tuple(
    col.name for col in FOCUS_COLUMNS if col.logical_type == "currency"
)
DATETIME_UTC_FIELDS: tuple[str, ...] = tuple(
    col.name for col in FOCUS_COLUMNS if col.logical_type == "datetime_utc"
)

DATA_TYPE_RULES: dict[str, dict[str, Any]] = {
    "string_fields": {
        "columns": STRING_FIELDS,
        "arrow_type": "string",
        "normalization": "Trim leading/trailing whitespace; blank strings become null.",
    },
    "currency_fields": {
        "columns": CURRENCY_FIELDS,
        "arrow_type": "string",
        "format": "Uppercase 3-letter ISO 4217 code (^[A-Z]{3}$), e.g., INR, USD.",
    },
    "decimal_cost_fields": {
        "columns": COST_DECIMAL_FIELDS,
        "arrow_type": f"decimal128({DECIMAL_PRECISION}, {DECIMAL_SCALE})",
        "precision_policy": "Convert via str() -> Decimal -> ROUND_HALF_UP(1e-6) to prevent float64 drift.",
    },
    "numeric_usage_fields": {
        "columns": QUANTITY_DECIMAL_FIELDS,
        "arrow_type": f"decimal128({DECIMAL_PRECISION}, {DECIMAL_SCALE})",
        "precision_policy": "Fixed-point Decimal preserves sub-unit usage (e.g., 0.000125 GB-sec).",
    },
    "datetime_utc_fields": {
        "columns": DATETIME_UTC_FIELDS,
        "arrow_type": "timestamp[us, tz=UTC]",
        "normalization": "Parse as timezone-aware UTC; never strip timezone or shift to local time.",
    },
}


@dataclass(frozen=True)
class ColumnValidationRule:
    """Declarative validation constraints for a single FOCUS column."""

    allow_null: bool
    null_severity: str                   # 'error' | 'warning' | 'none'
    allowed_values: tuple[str, ...] | None = None
    regex_pattern: str | None = None
    allow_negative: bool = True
    must_be_after_column: str | None = None
    conditional_note: str | None = None


@dataclass(frozen=True)
class FocusColumnConfig:
    """Complete reusable configuration entry for one FOCUS 1.0 column."""

    column_name: str
    data_type: str
    arrow_type: str
    requirement_status: str              # 'Required' | 'Optional'
    feature_level: str                   # 'Mandatory' | 'Conditional' | 'Recommended'
    description: str
    validation_rules: ColumnValidationRule

    def to_dict(self) -> dict[str, Any]:
        """Serialize column config to a JSON-friendly dictionary."""
        return asdict(self)


# Domain-specific validation rules layered onto the canonical FOCUS_COLUMNS specs.
_RULE_OVERRIDES: dict[str, ColumnValidationRule] = {
    "BillingAccountName": ColumnValidationRule(
        allow_null=True,
        null_severity="warning",
        conditional_note="Must not be null when provider supports billing account display names.",
    ),
    "BillingPeriodEnd": ColumnValidationRule(
        allow_null=False,
        null_severity="error",
        must_be_after_column="BillingPeriodStart",
        conditional_note="Must be strictly greater than BillingPeriodStart.",
    ),
    "BillingCurrency": ColumnValidationRule(
        allow_null=False,
        null_severity="error",
        regex_pattern=ISO_CURRENCY_PATTERN,
    ),
    "PricingCurrency": ColumnValidationRule(
        allow_null=False,
        null_severity="error",
        regex_pattern=ISO_CURRENCY_PATTERN,
    ),
    "ChargePeriodEnd": ColumnValidationRule(
        allow_null=False,
        null_severity="error",
        must_be_after_column="ChargePeriodStart",
        conditional_note="Must be strictly greater than ChargePeriodStart.",
    ),
    "ChargeCategory": ColumnValidationRule(
        allow_null=False,
        null_severity="error",
        allowed_values=tuple(sorted(FOCUS_CHARGE_CATEGORIES)),
    ),
    "ChargeDescription": ColumnValidationRule(
        allow_null=True,
        null_severity="warning",
        conditional_note="FOCUS allows null but recommends populating a clear charge summary.",
    ),
    "ServiceCategory": ColumnValidationRule(
        allow_null=False,
        null_severity="error",
        allowed_values=tuple(sorted(FOCUS_SERVICE_CATEGORIES)),
    ),
    "ResourceId": ColumnValidationRule(
        allow_null=True,
        null_severity="none",
        conditional_note="Conditionally nullable when charge is not tied to a provisioned resource.",
    ),
    "BilledCost": ColumnValidationRule(
        allow_null=False,
        null_severity="error",
        allow_negative=True,
        conditional_note="Negative values are valid for Credit/Adjustment rows.",
    ),
    "EffectiveCost": ColumnValidationRule(
        allow_null=False,
        null_severity="error",
        allow_negative=True,
        conditional_note="Negative values are valid for Credit/Adjustment rows.",
    ),
    "ListCost": ColumnValidationRule(
        allow_null=True,
        null_severity="warning",
        allow_negative=True,
        conditional_note="Mandatory non-null in FOCUS 1.0; emits warning if absent in synthetic sample.",
    ),
    "ContractedCost": ColumnValidationRule(
        allow_null=True,
        null_severity="warning",
        allow_negative=True,
        conditional_note="Mandatory non-null in FOCUS 1.0; emits warning if absent in synthetic sample.",
    ),
    "PricingQuantity": ColumnValidationRule(
        allow_null=True,
        null_severity="none",
        allow_negative=False,
        conditional_note="Must be non-null for non-correction Usage/Purchase; must be null for Tax.",
    ),
    "ConsumedQuantity": ColumnValidationRule(
        allow_null=True,
        null_severity="none",
        allow_negative=False,
        conditional_note="Must be non-null for active Usage; must be null when ChargeCategory != Usage.",
    ),
}


def _default_rule(spec: FocusColumnSpec) -> ColumnValidationRule:
    """Build default validation rule derived directly from FocusColumnSpec."""
    return ColumnValidationRule(
        allow_null=spec.nullable,
        null_severity="none" if spec.nullable else "error",
    )


def _build_schema_config() -> dict[str, FocusColumnConfig]:
    """Assemble the complete 24-column configuration dictionary."""
    config: dict[str, FocusColumnConfig] = {}
    for spec in FOCUS_COLUMNS:
        rule = _RULE_OVERRIDES.get(spec.name, _default_rule(spec))
        config[spec.name] = FocusColumnConfig(
            column_name=spec.name,
            data_type=spec.logical_type,
            arrow_type=str(spec.arrow_type),
            requirement_status="Required" if spec.required else "Optional",
            feature_level=spec.feature_level,
            description=spec.description,
            validation_rules=rule,
        )
    return config


FOCUS_SCHEMA_CONFIG: dict[str, FocusColumnConfig] = _build_schema_config()


def get_schema_config() -> dict[str, FocusColumnConfig]:
    """Return the full FOCUS 1.0 column configuration mapping."""
    return dict(FOCUS_SCHEMA_CONFIG)


def get_column_config(column_name: str) -> FocusColumnConfig:
    """Return configuration for a single FOCUS column or raise KeyError."""
    if column_name not in FOCUS_SCHEMA_CONFIG:
        raise KeyError(f"Unknown FOCUS 1.0 column: '{column_name}'")
    return FOCUS_SCHEMA_CONFIG[column_name]


def export_schema_config() -> list[dict[str, Any]]:
    """Export all column configurations as JSON-serializable dictionaries."""
    return [cfg.to_dict() for cfg in FOCUS_SCHEMA_CONFIG.values()]


def to_focus_decimal(value: Any) -> Decimal | None:
    """
    Convert a scalar value to fixed-point Decimal(18, 6) without float drift.

    Converts floats via `str(value)` first rather than `Decimal(float)` so
    values like `0.1` become `Decimal('0.100000')` instead of binary artifacts.
    """
    if value is None or pd.isna(value):
        return None
    if isinstance(value, bool):
        raise ValueError(f"Boolean value '{value}' is invalid for a FOCUS decimal field.")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"Non-finite float '{value}' cannot be converted to FOCUS Decimal.")

    text = str(value).strip()
    if text == "":
        return None

    try:
        dec = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal value '{value}': {exc}") from exc

    if not dec.is_finite():
        raise ValueError(f"Non-finite decimal value '{value}' is not permitted.")

    return dec.quantize(DECIMAL_QUANTIZER, rounding=ROUND_HALF_UP)


def normalize_currency_code(value: Any) -> str | None:
    """Normalize and validate an ISO 4217 currency string (e.g., ' inr ' -> 'INR')."""
    if value is None or pd.isna(value):
        return None
    code = str(value).strip().upper()
    if code == "":
        return None
    if not _ISO_CURRENCY_RE.match(code):
        raise ValueError(
            f"Invalid currency code '{value}'; expected 3-letter uppercase ISO code (e.g., INR, USD)."
        )
    return code


def dataframe_to_focus_arrow_table(df: pd.DataFrame) -> pa.Table:
    """
    Cast a standardized DataFrame into an Arrow Table matching `get_pyarrow_schema()`.

    Applies precision-safe Decimal casting, UTC timestamp normalization, currency
    validation, and string trimming across all present FOCUS columns.
    """
    target_schema = get_pyarrow_schema()
    arrays: list[pa.Array] = []
    fields: list[pa.Field] = []

    for field in target_schema:
        col = field.name
        if col not in df.columns:
            continue

        cfg = FOCUS_SCHEMA_CONFIG[col]
        series = df[col]

        if cfg.data_type == "decimal":
            converted = [to_focus_decimal(v) for v in series.tolist()]
            arr = pa.array(converted, type=field.type)
        elif cfg.data_type == "datetime_utc":
            ts = pd.to_datetime(series, utc=True, errors="raise")
            arr = pa.Array.from_pandas(ts, type=field.type)
        elif cfg.data_type == "currency":
            converted = [normalize_currency_code(v) for v in series.tolist()]
            arr = pa.array(converted, type=field.type)
        else:
            converted = [
                None if (v is None or pd.isna(v) or str(v).strip() == "") else str(v).strip()
                for v in series.tolist()
            ]
            arr = pa.array(converted, type=field.type)

        fields.append(field)
        arrays.append(arr)

    return pa.Table.from_arrays(arrays, schema=pa.schema(fields, metadata=target_schema.metadata))


if __name__ == "__main__":
    exported = export_schema_config()
    print(f"Configured FOCUS columns: {len(exported)}")
    print("Data Type Rules:", json.dumps(DATA_TYPE_RULES, indent=2))
    for sample_col in ("ProviderName", "BillingCurrency", "ServiceCategory", "EffectiveCost", "ListCost", "ResourceId"):
        print(json.dumps(get_column_config(sample_col).to_dict(), indent=2))
