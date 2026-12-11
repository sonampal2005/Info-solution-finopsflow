"""
FinOpsFlow — Day 2 (Task 3): Synthetic Sample Billing Dataset Generator.

Generates realistic, schema-accurate SYNTHETIC billing CSV files for:
  - data/raw/aws_billing.csv   (AWS CUR-style schema)
  - data/raw/azure_billing.csv (Azure Cost Management export-style schema)

NOTE: These datasets are 100% synthetic for local development and learning.
They are NOT real production exports from AWS or Azure.
"""

from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
import pandas as pd


RANDOM_SEED = 42
START_DATE = datetime(2026, 12, 1)
NUM_DAYS = 14

OUTPUT_DIR = Path("data/raw")


def generate_aws_cur_sample(rng: np.random.Generator) -> pd.DataFrame:
    """Generate synthetic AWS Cost and Usage Report (CUR) records."""
    services = [
        {
            "account_id": "111122223333",
            "line_type": "Usage",
            "product_code": "AmazonEC2",
            "usage_type": "APS3-BoxUsage:t3.medium",
            "resource_id": "i-0a1b2c3d4e5f67890",
            "base_usage": 24.0,
            "rate": 210.0,
        },
        {
            "account_id": "111122223333",
            "line_type": "Usage",
            "product_code": "AmazonEC2",
            "usage_type": "APS3-BoxUsage:m5.large",
            "resource_id": "i-0f9e8d7c6b5a43210",
            "base_usage": 24.0,
            "rate": 420.0,
        },
        {
            "account_id": "111122223333",
            "line_type": "Usage",
            "product_code": "AmazonRDS",
            "usage_type": "APS3-InstanceUsage:db.t3.medium",
            "resource_id": "arn:aws:rds:ap-south-1:111122223333:db:finops-prod-pg",
            "base_usage": 24.0,
            "rate": 145.0,
        },
        {
            "account_id": "111122223333",
            "line_type": "Usage",
            "product_code": "AmazonS3",
            "usage_type": "APS3-TimedStorage-ByteHrs",
            "resource_id": "arn:aws:s3:::finopsflow-app-assets",
            "base_usage": 500.0,
            "rate": 4.2,
        },
        {
            "account_id": "222233334444",
            "line_type": "Usage",
            "product_code": "AWSLambda",
            "usage_type": "APS3-Request",
            "resource_id": "arn:aws:lambda:ap-south-1:222233334444:function:api-router",
            "base_usage": 120000.0,
            "rate": 0.008,
        },
        {
            "account_id": "111122223333",
            "line_type": "Tax",
            "product_code": "AWSSupport",
            "usage_type": "SupportFee",
            "resource_id": None,  # Real CUR omits ResourceId on account-level taxes/fees
            "base_usage": 1.0,
            "rate": 650.0,
        },
    ]

    rows = []
    item_counter = 1

    for day_offset in range(NUM_DAYS):
        day_start = START_DATE + timedelta(days=day_offset)
        day_end = day_start + timedelta(days=1)

        for svc in services:
            noise = rng.uniform(0.92, 1.08)
            usage = round(svc["base_usage"] * noise, 2)
            cost = round(usage * svc["rate"], 2)

            # Inject a realistic single-day compute spike on Dec 10 for later analytics/ML
            if day_start.day == 10 and svc["resource_id"] == "i-0f9e8d7c6b5a43210":
                usage = round(usage * 2.8, 2)
                cost = round(cost * 2.8, 2)

            rows.append(
                {
                    "identity/LineItemId": f"aws-li-{item_counter:05d}",
                    "lineItem/UsageAccountId": svc["account_id"],
                    "lineItem/LineItemType": svc["line_type"],
                    "lineItem/UsageStartDate": day_start.strftime("%Y-%m-%dT00:00:00Z"),
                    "lineItem/UsageEndDate": day_end.strftime("%Y-%m-%dT00:00:00Z"),
                    "ProductCode": svc["product_code"],
                    "lineItem/UsageType": svc["usage_type"],
                    "lineItem/ResourceId": svc["resource_id"],
                    "lineItem/UsageAmount": usage,
                    "lineItem/UnblendedCost": cost,
                    "lineItem/CurrencyCode": "INR",
                }
            )
            item_counter += 1

    return pd.DataFrame(rows)


def generate_azure_billing_sample(rng: np.random.Generator) -> pd.DataFrame:
    """Generate synthetic Azure Cost Management Export records."""
    services = [
        {
            "subscription_id": "sub-prod-001",
            "resource_group": "rg-core-compute",
            "consumed_service": "Microsoft.Compute",
            "meter_category": "Virtual Machines",
            "meter_name": "D2s v3",
            "resource_id": "/subscriptions/sub-prod-001/resourceGroups/rg-core-compute/providers/Microsoft.Compute/virtualMachines/vm-api-01",
            "base_qty": 24.0,
            "unit": "1 Hour",
            "rate": 150.0,
        },
        {
            "subscription_id": "sub-prod-001",
            "resource_group": "rg-data-platform",
            "consumed_service": "Microsoft.Sql",
            "meter_category": "SQL Database",
            "meter_name": "S2 Standard DTU",
            "resource_id": "/subscriptions/sub-prod-001/resourceGroups/rg-data-platform/providers/Microsoft.Sql/servers/sql-prod/databases/finopsdb",
            "base_qty": 24.0,
            "unit": "1 Hour",
            "rate": 110.0,
        },
        {
            "subscription_id": "sub-analytics-002",
            "resource_group": "rg-data-platform",
            "consumed_service": "Microsoft.Storage",
            "meter_category": "Storage",
            "meter_name": "Hot LRS Data Stored",
            "resource_id": "/subscriptions/sub-analytics-002/resourceGroups/rg-data-platform/providers/Microsoft.Storage/storageAccounts/stfinopsraw",
            "base_qty": 450.0,
            "unit": "1 GB/Month",
            "rate": 2.8,
        },
        {
            "subscription_id": "sub-prod-001",
            "resource_group": "rg-core-compute",
            "consumed_service": "Microsoft.Web",
            "meter_category": "Azure App Service",
            "meter_name": "P1v2 Plan",
            "resource_id": "/subscriptions/sub-prod-001/resourceGroups/rg-core-compute/providers/Microsoft.Web/serverfarms/asp-web-prod",
            "base_qty": 24.0,
            "unit": "1 Hour",
            "rate": 95.0,
        },
        {
            "subscription_id": "sub-prod-001",
            "resource_group": "rg-networking",
            "consumed_service": "Microsoft.Network",
            "meter_category": "Bandwidth",
            "meter_name": "Data Transfer Out",
            "resource_id": None,  # Shared egress charges sometimes lack a resource URI
            "base_qty": 85.0,
            "unit": "1 GB",
            "rate": 6.5,
        },
    ]

    rows = []
    for day_offset in range(NUM_DAYS):
        day = START_DATE + timedelta(days=day_offset)

        for svc in services:
            noise = rng.uniform(0.90, 1.10)
            qty = round(svc["base_qty"] * noise, 2)
            cost = round(qty * svc["rate"], 2)

            rows.append(
                {
                    "Date": day.strftime("%Y-%m-%d"),
                    "SubscriptionId": svc["subscription_id"],
                    "ResourceGroup": svc["resource_group"],
                    "ConsumedService": svc["consumed_service"],
                    "MeterCategory": svc["meter_category"],
                    "MeterName": svc["meter_name"],
                    "ResourceId": svc["resource_id"],
                    "Quantity": qty,
                    "UnitOfMeasure": svc["unit"],
                    "CostInBillingCurrency": cost,
                    "BillingCurrency": "INR",
                }
            )

    return pd.DataFrame(rows)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(RANDOM_SEED)

    aws_df = generate_aws_cur_sample(rng)
    azure_df = generate_azure_billing_sample(rng)

    aws_path = OUTPUT_DIR / "aws_billing.csv"
    azure_path = OUTPUT_DIR / "azure_billing.csv"

    aws_df.to_csv(aws_path, index=False)
    azure_df.to_csv(azure_path, index=False)

    print(f"Generated SYNTHETIC AWS dataset:   {aws_path} ({len(aws_df)} rows, {len(aws_df.columns)} columns)")
    print(f"Generated SYNTHETIC Azure dataset: {azure_path} ({len(azure_df)} rows, {len(azure_df.columns)} columns)")


if __name__ == "__main__":
    main()
