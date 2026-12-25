"""
FinOpsFlow — Day 16 (Tasks 3 & 4): Cost Allocation Strategies & Shared Infrastructure Rules.

Defines declarative FinOps allocation rules separating:
  1. Direct Resource Attribution: dedicated services/resources billed 100% to their owning Business Unit.
  2. Proportional Activity-Based Allocation: shared cloud infrastructure (support, egress networking,
     shared S3 storage) split dynamically per day according to observed business activity drivers.
  3. Unallocated Fallback: when telemetry for a billing date is missing or zero, spend is never
     discarded or fabricated—it is explicitly routed to 'Unallocated'.
"""

from dataclasses import dataclass
from enum import Enum
import pandas as pd


class AllocationStrategy(str, Enum):
    """Supported FinOps cost allocation strategies."""

    DIRECT = "direct_attribution"
    PROPORTIONAL_ACTIVITY = "proportional_activity"
    EVEN_SPLIT = "even_split"
    UNALLOCATED = "unallocated"


@dataclass(frozen=True)
class AllocationRule:
    """Declarative rule mapping a cloud service/resource to a Business Unit or shared activity driver."""

    rule_id: str
    strategy: AllocationStrategy
    target_business_unit: str | None
    driver_key: str | None
    provider_name: str | None = None
    service_name: str | None = None
    resource_id_contains: str | None = None
    service_category: str | None = None
    description: str = ""


# Ordered from most specific (resource-level override) to service-level and category-level rules.
DEFAULT_ALLOCATION_RULES: tuple[AllocationRule, ...] = (
    # --- Resource-level direct attribution (distinguishes two EC2 instances by workload) ---
    AllocationRule(
        rule_id="aws_ec2_analytics_spike",
        strategy=AllocationStrategy.DIRECT,
        target_business_unit="Data & Analytics",
        driver_key="direct_resource_tag",
        provider_name="AWS",
        service_name="AmazonEC2",
        resource_id_contains="i-0f9e8d7c6b5a43210",
        description="Dedicated analytics compute instance serving /v1/compute/analytics.",
    ),
    AllocationRule(
        rule_id="aws_ec2_core_compute",
        strategy=AllocationStrategy.DIRECT,
        target_business_unit="Core Platform & API",
        driver_key="direct_resource_tag",
        provider_name="AWS",
        service_name="AmazonEC2",
        resource_id_contains="i-0a1b2c3d4e5f67890",
        description="Core application compute instance for API & platform services.",
    ),
    # --- Service-level direct attribution ---
    AllocationRule(
        rule_id="aws_lambda_api",
        strategy=AllocationStrategy.DIRECT,
        target_business_unit="Core Platform & API",
        driver_key="direct_service_mapping",
        provider_name="AWS",
        service_name="AWSLambda",
        description="Serverless API router (/v1/orders).",
    ),
    AllocationRule(
        rule_id="azure_vm_api",
        strategy=AllocationStrategy.DIRECT,
        target_business_unit="Core Platform & API",
        driver_key="direct_service_mapping",
        provider_name="Azure",
        service_name="Virtual Machines",
        description="Authentication API VM (/v1/auth).",
    ),
    AllocationRule(
        rule_id="azure_app_service_portal",
        strategy=AllocationStrategy.DIRECT,
        target_business_unit="Core Platform & API",
        driver_key="direct_service_mapping",
        provider_name="Azure",
        service_name="Azure App Service",
        description="Customer web portal (/v1/portal).",
    ),
    AllocationRule(
        rule_id="aws_rds_commerce",
        strategy=AllocationStrategy.DIRECT,
        target_business_unit="Commerce & Checkout",
        driver_key="direct_service_mapping",
        provider_name="AWS",
        service_name="AmazonRDS",
        description="Primary production relational database for checkout & subscriptions.",
    ),
    AllocationRule(
        rule_id="azure_sql_analytics",
        strategy=AllocationStrategy.DIRECT,
        target_business_unit="Data & Analytics",
        driver_key="direct_service_mapping",
        provider_name="Azure",
        service_name="SQL Database",
        description="Reporting & analytical SQL database.",
    ),
    AllocationRule(
        rule_id="azure_storage_analytics",
        strategy=AllocationStrategy.DIRECT,
        target_business_unit="Data & Analytics",
        driver_key="direct_service_mapping",
        provider_name="Azure",
        service_name="Storage",
        description="Analytics data lake storage account (sub-analytics-002).",
    ),
    # --- Shared cloud infrastructure rules (activity-proportional split) ---
    AllocationRule(
        rule_id="shared_aws_s3_assets",
        strategy=AllocationStrategy.PROPORTIONAL_ACTIVITY,
        target_business_unit=None,
        driver_key="transactions_by_bu",
        provider_name="AWS",
        service_name="AmazonS3",
        description="Shared S3 app assets split proportionally by daily successful transactions.",
    ),
    AllocationRule(
        rule_id="shared_aws_support",
        strategy=AllocationStrategy.PROPORTIONAL_ACTIVITY,
        target_business_unit=None,
        driver_key="api_requests_by_bu",
        provider_name="AWS",
        service_name="AWSSupport",
        description="Unallocated AWS Support fee split proportionally by daily API requests.",
    ),
    AllocationRule(
        rule_id="shared_azure_bandwidth",
        strategy=AllocationStrategy.PROPORTIONAL_ACTIVITY,
        target_business_unit=None,
        driver_key="api_requests_by_bu",
        provider_name="Azure",
        service_name="Bandwidth",
        description="Unallocated Azure egress networking split proportionally by daily API requests.",
    ),
)


def _rule_matches(rule: AllocationRule, provider: str, service: str, resource_id: str, category: str) -> bool:
    if rule.provider_name and rule.provider_name != provider:
        return False
    if rule.service_name and rule.service_name != service:
        return False
    if rule.resource_id_contains and rule.resource_id_contains not in resource_id:
        return False
    if rule.service_category and rule.service_category != category:
        return False
    return True


def resolve_allocation_rule(
    row: pd.Series,
    rules: tuple[AllocationRule, ...] = DEFAULT_ALLOCATION_RULES,
) -> AllocationRule:
    """Return the first matching AllocationRule for a standardized FOCUS record, or an Unallocated rule."""
    provider = str(row.get("ProviderName") or "").strip()
    service = str(row.get("ServiceName") or "").strip()
    resource_id = "" if pd.isna(row.get("ResourceId")) else str(row.get("ResourceId")).strip()
    category = str(row.get("ServiceCategory") or "").strip()

    for rule in rules:
        if _rule_matches(rule, provider, service, resource_id, category):
            return rule

    return AllocationRule(
        rule_id="fallback_unmapped_service",
        strategy=AllocationStrategy.UNALLOCATED,
        target_business_unit="Unallocated",
        driver_key="no_matching_rule",
        description="No direct or shared allocation rule matched; preserved as Unallocated.",
    )
