"""
FinOpsFlow — Day 9 (Task 1): Centralized FOCUS 1.0 Schema Definition.

Defines the canonical FOCUS 1.0 schema for FinOpsFlow based on the official
FinOps Foundation specification and Day 8 mapping research (`docs/focus/`).
Serves as the single source of truth for column names, Arrow data types,
feature levels (Mandatory / Conditional / Recommended), and nullability.
"""

from dataclasses import dataclass
import pyarrow as pa


FOCUS_VERSION = "1.0"

# Fixed-point decimal (18 total digits, 6 fractional digits) prevents binary float rounding errors.
FOCUS_DECIMAL_TYPE = pa.decimal128(18, 6)
FOCUS_TIMESTAMP_TYPE = pa.timestamp("us", tz="UTC")

FOCUS_CHARGE_CATEGORIES: frozenset[str] = frozenset(
    {"Usage", "Purchase", "Tax", "Credit", "Adjustment"}
)

FOCUS_SERVICE_CATEGORIES: frozenset[str] = frozenset(
    {
        "AI and Machine Learning",
        "Analytics",
        "Business Applications",
        "Compute",
        "Databases",
        "Developer Tools",
        "Identity",
        "Integration",
        "Internet of Things",
        "Management and Governance",
        "Media",
        "Migration",
        "Mobile",
        "Multicloud",
        "Networking",
        "Security",
        "Storage",
        "Web",
        "Other",
    }
)


@dataclass(frozen=True)
class FocusColumnSpec:
    """Formal specification for a single column in FinOpsFlow's FOCUS 1.0 schema."""

    name: str
    column_type: str       # 'Dimension' | 'Metric'
    logical_type: str      # 'string' | 'currency' | 'decimal' | 'datetime_utc'
    arrow_type: pa.DataType
    feature_level: str     # 'Mandatory' | 'Conditional' | 'Recommended'
    required: bool         # Must exist as a column in standardized tables
    nullable: bool         # Whether null values are permitted
    description: str


FOCUS_COLUMNS: tuple[FocusColumnSpec, ...] = (
    # --- Provider & Publisher ---
    FocusColumnSpec(
        name="ProviderName",
        column_type="Dimension",
        logical_type="string",
        arrow_type=pa.string(),
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="Cloud or technology provider making the service available on the invoice.",
    ),
    FocusColumnSpec(
        name="PublisherName",
        column_type="Dimension",
        logical_type="string",
        arrow_type=pa.string(),
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="Entity that originally created or published the service or software.",
    ),
    # --- Billing Account & Billing Period ---
    FocusColumnSpec(
        name="BillingAccountId",
        column_type="Dimension",
        logical_type="string",
        arrow_type=pa.string(),
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="Unique provider-assigned identifier for the billed account or subscription.",
    ),
    FocusColumnSpec(
        name="BillingAccountName",
        column_type="Dimension",
        logical_type="string",
        arrow_type=pa.string(),
        feature_level="Mandatory",
        required=True,
        nullable=True,
        description="Display name of the billing account; nullable when absent in raw exports.",
    ),
    FocusColumnSpec(
        name="BillingPeriodStart",
        column_type="Dimension",
        logical_type="datetime_utc",
        arrow_type=FOCUS_TIMESTAMP_TYPE,
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="Inclusive UTC start timestamp of the billing period.",
    ),
    FocusColumnSpec(
        name="BillingPeriodEnd",
        column_type="Dimension",
        logical_type="datetime_utc",
        arrow_type=FOCUS_TIMESTAMP_TYPE,
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="Exclusive UTC end timestamp of the billing period.",
    ),
    # --- Currencies ---
    FocusColumnSpec(
        name="BillingCurrency",
        column_type="Dimension",
        logical_type="currency",
        arrow_type=pa.string(),
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="ISO 4217 currency code in which the billing account is invoiced.",
    ),
    FocusColumnSpec(
        name="PricingCurrency",
        column_type="Dimension",
        logical_type="currency",
        arrow_type=pa.string(),
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="ISO 4217 or provider currency code in which the SKU price is denominated.",
    ),
    # --- Charge Period & Classification ---
    FocusColumnSpec(
        name="ChargePeriodStart",
        column_type="Dimension",
        logical_type="datetime_utc",
        arrow_type=FOCUS_TIMESTAMP_TYPE,
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="Inclusive UTC start timestamp of the usage or charge interval.",
    ),
    FocusColumnSpec(
        name="ChargePeriodEnd",
        column_type="Dimension",
        logical_type="datetime_utc",
        arrow_type=FOCUS_TIMESTAMP_TYPE,
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="Exclusive UTC end timestamp of the usage or charge interval.",
    ),
    FocusColumnSpec(
        name="ChargeCategory",
        column_type="Dimension",
        logical_type="string",
        arrow_type=pa.string(),
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="Nature of the charge: Usage, Purchase, Tax, Credit, or Adjustment.",
    ),
    FocusColumnSpec(
        name="ChargeDescription",
        column_type="Dimension",
        logical_type="string",
        arrow_type=pa.string(),
        feature_level="Mandatory",
        required=True,
        nullable=True,
        description="Self-contained human-readable summary of the charge purpose.",
    ),
    # --- Service & Resource ---
    FocusColumnSpec(
        name="ServiceName",
        column_type="Dimension",
        logical_type="string",
        arrow_type=pa.string(),
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="Display name of the cloud service generating the charge.",
    ),
    FocusColumnSpec(
        name="ServiceCategory",
        column_type="Dimension",
        logical_type="string",
        arrow_type=pa.string(),
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="Standardized FOCUS 1.0 functional service category.",
    ),
    FocusColumnSpec(
        name="ResourceId",
        column_type="Dimension",
        logical_type="string",
        arrow_type=pa.string(),
        feature_level="Conditional",
        required=False,
        nullable=True,
        description="Provider resource ID/URI; null for account-level fees, taxes, or shared charges.",
    ),
    FocusColumnSpec(
        name="ResourceType",
        column_type="Dimension",
        logical_type="string",
        arrow_type=pa.string(),
        feature_level="Recommended",
        required=False,
        nullable=True,
        description="Provider resource type label (e.g., Virtual Machine, Database, Bucket).",
    ),
    # --- Financial Cost Metrics ---
    FocusColumnSpec(
        name="BilledCost",
        column_type="Metric",
        logical_type="decimal",
        arrow_type=FOCUS_DECIMAL_TYPE,
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="Actual invoiced cost for the charge on a cash/billing basis.",
    ),
    FocusColumnSpec(
        name="EffectiveCost",
        column_type="Metric",
        logical_type="decimal",
        arrow_type=FOCUS_DECIMAL_TYPE,
        feature_level="Mandatory",
        required=True,
        nullable=False,
        description="Amortized net cost reflecting discounts and distributed commitment purchases.",
    ),
    FocusColumnSpec(
        name="ListCost",
        column_type="Metric",
        logical_type="decimal",
        arrow_type=FOCUS_DECIMAL_TYPE,
        feature_level="Mandatory",
        required=True,
        nullable=True,
        description="Baseline cost at public list price; nullable only when synthetic sample lacks rate sheets.",
    ),
    FocusColumnSpec(
        name="ContractedCost",
        column_type="Metric",
        logical_type="decimal",
        arrow_type=FOCUS_DECIMAL_TYPE,
        feature_level="Mandatory",
        required=True,
        nullable=True,
        description="Cost at negotiated contract rates before commitment discounts; nullable if unavailable in sample.",
    ),
    # --- Usage & Pricing Quantities ---
    FocusColumnSpec(
        name="PricingQuantity",
        column_type="Metric",
        logical_type="decimal",
        arrow_type=FOCUS_DECIMAL_TYPE,
        feature_level="Mandatory",
        required=True,
        nullable=True,
        description="SKU quantity used for pricing; non-null for Usage/Purchase, null for Tax.",
    ),
    FocusColumnSpec(
        name="PricingUnit",
        column_type="Dimension",
        logical_type="string",
        arrow_type=pa.string(),
        feature_level="Conditional",
        required=False,
        nullable=True,
        description="Unit of measure corresponding to PricingQuantity (e.g., Hours, GB-Month).",
    ),
    FocusColumnSpec(
        name="ConsumedQuantity",
        column_type="Metric",
        logical_type="decimal",
        arrow_type=FOCUS_DECIMAL_TYPE,
        feature_level="Mandatory",
        required=True,
        nullable=True,
        description="Physical service consumption volume; non-null for active Usage, null otherwise.",
    ),
    FocusColumnSpec(
        name="ConsumedUnit",
        column_type="Dimension",
        logical_type="string",
        arrow_type=pa.string(),
        feature_level="Conditional",
        required=False,
        nullable=True,
        description="Unit of measure corresponding to ConsumedQuantity (e.g., Hours, GB, Requests).",
    ),
)


def get_focus_column_map() -> dict[str, FocusColumnSpec]:
    """Return a lookup dictionary keyed by FOCUS column name."""
    return {col.name: col for col in FOCUS_COLUMNS}


def get_focus_column_names() -> list[str]:
    """Return ordered list of all defined FOCUS column names."""
    return [col.name for col in FOCUS_COLUMNS]


def get_required_columns() -> list[str]:
    """Return column names marked required=True in the schema."""
    return [col.name for col in FOCUS_COLUMNS if col.required]


def get_optional_columns() -> list[str]:
    """Return column names marked required=False (Conditional/Recommended)."""
    return [col.name for col in FOCUS_COLUMNS if not col.required]


def get_nullable_columns() -> list[str]:
    """Return column names that permit null values."""
    return [col.name for col in FOCUS_COLUMNS if col.nullable]


def get_non_nullable_columns() -> list[str]:
    """Return column names that strictly forbid null values."""
    return [col.name for col in FOCUS_COLUMNS if not col.nullable]


def get_pyarrow_schema() -> pa.Schema:
    """Build the PyArrow Schema matching FOCUS_COLUMNS with exact types and nullability."""
    fields = [
        pa.field(col.name, col.arrow_type, nullable=col.nullable)
        for col in FOCUS_COLUMNS
    ]
    return pa.schema(fields, metadata={"focus_version": FOCUS_VERSION})


if __name__ == "__main__":
    schema = get_pyarrow_schema()
    print(f"FOCUS Version: {FOCUS_VERSION}")
    print(f"Total columns: {len(FOCUS_COLUMNS)}")
    print(f"Required columns ({len(get_required_columns())}): {get_required_columns()}")
    print(f"Optional columns ({len(get_optional_columns())}): {get_optional_columns()}")
    print(f"Non-nullable columns ({len(get_non_nullable_columns())}): {get_non_nullable_columns()}")
    print("\nPyArrow Schema:")
    print(schema)
