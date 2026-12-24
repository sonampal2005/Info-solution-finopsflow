"""
FinOpsFlow — Day 15: Common Business Activity Schema Definition.

Defines the canonical, vendor-neutral telemetry schema used to unify
heterogeneous business activity datasets (`users.csv`, `api_requests.csv`,
`transactions.csv`) so they join cleanly with standardized FOCUS 1.0 billing
records (`billing_date`, `billing_month`, optional `provider_name`/`service_name`).
"""

from dataclasses import dataclass
import pyarrow as pa


ACTIVITY_SCHEMA_VERSION = "1.0"

ACTIVITY_DOMAINS: frozenset[str] = frozenset({"users", "api_requests", "transactions"})

ACTIVITY_METRICS: frozenset[str] = frozenset(
    {
        "active_users",
        "premium_users",
        "new_signups",
        "api_requests",
        "api_errors",
        "successful_transactions",
        "failed_transactions",
        "gross_transaction_value",
    }
)

ACTIVITY_UNITS: frozenset[str] = frozenset({"users", "requests", "transactions", "INR"})


@dataclass(frozen=True)
class ActivityColumnSpec:
    """Metadata specification for one column in the Common Business Activity Schema."""

    name: str
    arrow_type: pa.DataType
    logical_type: str
    nullable: bool
    required: bool
    description: str


ACTIVITY_COLUMN_SPECS: tuple[ActivityColumnSpec, ...] = (
    ActivityColumnSpec(
        name="activity_date",
        arrow_type=pa.date32(),
        logical_type="date",
        nullable=False,
        required=True,
        description="UTC calendar date (YYYY-MM-DD); primary join key to fct_daily_cloud_cost.billing_date.",
    ),
    ActivityColumnSpec(
        name="activity_month",
        arrow_type=pa.string(),
        logical_type="string",
        nullable=False,
        required=True,
        description="Calendar month (YYYY-MM); join key to fct_monthly_cloud_cost.billing_month.",
    ),
    ActivityColumnSpec(
        name="activity_domain",
        arrow_type=pa.string(),
        logical_type="string",
        nullable=False,
        required=True,
        description="Telemetry source domain ('users', 'api_requests', or 'transactions').",
    ),
    ActivityColumnSpec(
        name="activity_metric",
        arrow_type=pa.string(),
        logical_type="string",
        nullable=False,
        required=True,
        description="Standardized business driver name (e.g., 'active_users', 'premium_users', 'api_requests', 'successful_transactions').",
    ),
    ActivityColumnSpec(
        name="metric_value",
        arrow_type=pa.decimal128(18, 4),
        logical_type="decimal",
        nullable=False,
        required=True,
        description="Non-negative numeric activity volume or monetary value.",
    ),
    ActivityColumnSpec(
        name="metric_unit",
        arrow_type=pa.string(),
        logical_type="string",
        nullable=False,
        required=True,
        description="Unit of measure for metric_value ('users', 'requests', 'transactions', 'INR').",
    ),
    ActivityColumnSpec(
        name="provider_name",
        arrow_type=pa.string(),
        logical_type="string",
        nullable=True,
        required=False,
        description="Optional cloud provider attribution ('AWS' or 'Azure'); NULL for shared platform metrics.",
    ),
    ActivityColumnSpec(
        name="service_name",
        arrow_type=pa.string(),
        logical_type="string",
        nullable=True,
        required=False,
        description="Optional cloud service attribution (e.g., 'AWSLambda', 'AmazonEC2'); NULL when shared.",
    ),
    ActivityColumnSpec(
        name="segment",
        arrow_type=pa.string(),
        logical_type="string",
        nullable=True,
        required=False,
        description="Business breakdown dimension (user_tier, endpoint, or transaction_type).",
    ),
    ActivityColumnSpec(
        name="environment",
        arrow_type=pa.string(),
        logical_type="string",
        nullable=False,
        required=True,
        description="Workload environment ('production', 'analytics', or 'shared').",
    ),
    ActivityColumnSpec(
        name="source_file",
        arrow_type=pa.string(),
        logical_type="string",
        nullable=False,
        required=True,
        description="Origin CSV filename for audit traceability.",
    ),
)


def build_activity_arrow_schema() -> pa.Schema:
    """Return the canonical PyArrow Schema for unified business activity records."""
    fields = [
        pa.field(spec.name, spec.arrow_type, nullable=spec.nullable)
        for spec in ACTIVITY_COLUMN_SPECS
    ]
    return pa.schema(fields, metadata={"activity_schema_version": ACTIVITY_SCHEMA_VERSION})


ACTIVITY_ARROW_SCHEMA: pa.Schema = build_activity_arrow_schema()


if __name__ == "__main__":
    print(f"Common Business Activity Schema v{ACTIVITY_SCHEMA_VERSION} ({len(ACTIVITY_COLUMN_SPECS)} columns)")
    print(ACTIVITY_ARROW_SCHEMA)
