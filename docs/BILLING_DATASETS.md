# FinOpsFlow — Billing Datasets Documentation

## 1. Dataset Origin & Synthetic vs. Real Exports

The sample files in `data/raw/`:
- `data/raw/aws_billing.csv`
- `data/raw/azure_billing.csv`

are **100% synthetic datasets** generated deterministically (`seed=42`) by [data-engine/generate_sample_billing.py](../data-engine/generate_sample_billing.py) for Day 2 development and pipeline testing.

### How They Differ from Real Provider Exports (Limitations)

| Aspect | Real AWS CUR / Azure Export | FinOpsFlow Day 2 Synthetic Samples |
|---|---|---|
| **Source** | Exported directly from AWS S3 CUR or Azure Cost Management Blob Storage | Generated locally via Python (`numpy` + `pandas`) |
| **Column Count** | Real AWS CUR often has 100+ columns; Azure EA/MCA exports have 40+ columns | Focused subset of 11 core columns per provider |
| **Volume** | Thousands to millions of hourly/daily rows per month | 14 days (84 AWS rows, 70 Azure rows) for fast local inspection |
| **Pricing Complexity** | Includes Savings Plans, Reserved Instance amortization, tiered discounts, and FX conversion | Simplified linear unit rates in `INR` |
| **Missing Values** | Various metadata tags, resource IDs, and regions can be empty | Intentionally leaves `lineItem/ResourceId` / `ResourceId` empty on support/tax and shared network rows |

---

## 2. AWS Billing Columns (`data/raw/aws_billing.csv`)

Follows **AWS Cost and Usage Report (CUR)** naming conventions:

| Column | Type | Example | Meaning |
|---|---|---|---|
| `identity/LineItemId` | String | `aws-li-00001` | Unique identifier for each AWS billing line item |
| `lineItem/UsageAccountId` | String | `111122223333` | 12-digit AWS account ID that incurred the usage |
| `lineItem/LineItemType` | String | `Usage`, `Tax` | Charge category (`Usage` for metered resources, `Tax` for account-level fees) |
| `lineItem/UsageStartDate` | Timestamp (ISO-8601) | `2026-12-01T00:00:00Z` | UTC start timestamp of the billing interval |
| `lineItem/UsageEndDate` | Timestamp (ISO-8601) | `2026-12-02T00:00:00Z` | UTC end timestamp of the billing interval |
| `ProductCode` | String | `AmazonEC2`, `AmazonRDS` | AWS service identifier |
| `lineItem/UsageType` | String | `APS3-BoxUsage:t3.medium` | Region + specific resource usage SKU/meter |
| `lineItem/ResourceId` | String (nullable) | `i-0a1b2c3d4e5f67890` | Instance ID or ARN; empty on account-wide fees/taxes |
| `lineItem/UsageAmount` | Float | `24.0` | Quantity of units consumed (hours, GB, requests) |
| `lineItem/UnblendedCost` | Float | `5040.0` | Direct actual cost charged for that line item |
| `lineItem/CurrencyCode` | String | `INR` | Billing currency code |

---

## 3. Azure Billing Columns (`data/raw/azure_billing.csv`)

Follows **Azure Cost Management Export** naming conventions:

| Column | Type | Example | Meaning |
|---|---|---|---|
| `Date` | Date (`YYYY-MM-DD`) | `2026-12-01` | Usage date (daily granularity) |
| `SubscriptionId` | String | `sub-prod-001` | Azure billing subscription ID |
| `ResourceGroup` | String | `rg-core-compute` | Logical container grouping related Azure resources |
| `ConsumedService` | String | `Microsoft.Compute` | Azure resource provider namespace |
| `MeterCategory` | String | `Virtual Machines` | High-level Azure service category |
| `MeterName` | String | `D2s v3` | Specific SKU / billing meter |
| `ResourceId` | String (nullable) | `/subscriptions/.../vm-api-01` | Full Azure ARM resource URI; may be empty on shared egress fees |
| `Quantity` | Float | `24.0` | Consumed meter quantity |
| `UnitOfMeasure` | String | `1 Hour`, `1 GB` | Unit corresponding to `Quantity` |
| `CostInBillingCurrency` | Float | `3600.0` | Pre-tax charge in the billing currency |
| `BillingCurrency` | String | `INR` | Currency of the invoice |
