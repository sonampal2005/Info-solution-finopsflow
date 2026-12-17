# FOCUS 1.0 Overview & Cost Concepts

## 1. What Is FOCUS 1.0?

**FOCUS (FinOps Open Cost and Usage Specification)** is an open-source billing data specification maintained by the **FinOps Foundation** (under the Linux Foundation) in collaboration with AWS, Microsoft Azure, Google Cloud, Oracle, and FinOps practitioners. Version **1.0** establishes a single, vendor-neutral schema, taxonomy, and set of financial definitions for cloud and SaaS billing datasets.

---

## 2. Why Cloud Billing Standardization Is Required

In Week 1 (`data-engine/database/analytics_queries.sql`), every multi-cloud analytical query had to manually bridge incompatible vendor schemas using `UNION ALL` CTEs:

- **Different Column Names & Types:** `lineItem/UnblendedCost` (AWS) vs. `CostInBillingCurrency` (Azure); `lineItem/UsageStartDate` + `lineItem/UsageEndDate` (AWS) vs. single daily `Date` (Azure).
- **Different Service Taxonomies:** `AmazonEC2` (AWS) vs. `Virtual Machines` + `Microsoft.Compute` (Azure) required hardcoded SQL `CASE` blocks to roll up under `Compute`.
- **Scaling Pain:** Adding a third provider (such as GCP) without standardization forces rewrites across every SQL model, unit economics query, and ML feature pipeline.

FOCUS 1.0 eliminates this duplication by normalizing every provider export once upstream into a common schema (`data/standardized/`).

---

## 3. How FOCUS Solves Multi-Cloud Differences

1. **Schema Standardization:** Common column names, data types (`Decimal`, `Date/Time`, `String`), and nullability rules across providers.
2. **Taxonomy Standardization:** Controlled vocabularies for `ServiceCategory` (e.g., `Compute`, `Databases`, `Storage`, `Networking`) and `ChargeCategory` (`Usage`, `Purchase`, `Tax`, `Credit`, `Adjustment`).
3. **Financial Semantics:** Unambiguous separation between invoiced cash cost (`BilledCost`), amortized net cost (`EffectiveCost`), public list price (`ListCost`), and negotiated rate (`ContractedCost`).

---

## 4. Core FOCUS Terminology (With Week 1 Examples)

| Term / Column | Meaning | Week 1 Example |
|---|---|---|
| **Provider (`ProviderName`)** | Vendor making the resource/service available on your bill | `"AWS"` (`aws_billing.parquet`), `"Azure"` (`azure_billing.parquet`) |
| **Publisher (`PublisherName`)** | Entity that produced the underlying software or service | `"Amazon Web Services"` / `"Microsoft"` for native services; ISV name for Marketplace |
| **Billing Account (`BillingAccountId`)** | Top-level account billed on the invoice | AWS `111122223333` (`lineItem/UsageAccountId`), Azure `sub-prod-001` (`SubscriptionId`) |
| **Charge Period (`ChargePeriodStart`/`End`)** | Inclusive start and exclusive end UTC timestamps of the charge | AWS `2026-12-01T00:00:00Z` → `2026-12-02T00:00:00Z`; Azure `Date` `2026-12-01` → `2026-12-02` |
| **Service & Category** | Offered service (`ServiceName`) & standard functional bucket (`ServiceCategory`) | `AmazonEC2` & `Virtual Machines` → `Compute`; `AmazonRDS` & `SQL Database` → `Databases` |
| **Resource (`ResourceId`)** | Unique identifier of the underlying resource (nullable when unattached) | `i-0f9e8d7c6b5a43210` (AWS), `/subscriptions/.../vm-api-01` (Azure), `null` on `AWSSupport` |
| **ChargeCategory** | Nature of the billing line (`Usage`, `Purchase`, `Tax`, `Credit`, `Adjustment`) | AWS `lineItem/LineItemType`: `"Usage"` → `Usage`, `"Tax"` → `Tax` |

---

## 5. FOCUS 1.0 Cost Concepts & Why They Are Not Interchangeable

FOCUS 1.0 defines four distinct **Decimal (Mandatory, Non-Null)** cost columns—each answering a different financial question:

| Cost Column | Financial Definition | Primary FinOps Use Case |
|---|---|---|
| **`BilledCost`** | Actual amount invoiced by the provider for the charge row (cash/invoice basis, before amortizing upfront commitments). | **Invoice reconciliation & cash-flow budgeting** (matching monthly cloud bills). |
| **`EffectiveCost`** | True amortized, net cost after distributing prepaid/commitment purchases (Savings Plans, Reserved Instances) and applying negotiated/contracted discounts across usage periods. | **Unit economics (`Cost per DAU`), showback/chargeback, and anomaly detection**—reflects actual resource run-rate without artificial Day-1 purchase spikes. |
| **`ListCost`** | Cost calculated at public on-demand list prices (`ListUnitPrice × PricingQuantity`), before any negotiated or commitment discounts. | **Discount benchmarking** (`(ListCost - EffectiveCost) / ListCost` = Effective Savings Rate). |
| **`ContractedCost`** | Cost calculated using your organization's negotiated contract rates before applying commitment discounts (`ContractedUnitPrice × PricingQuantity`). | **Measuring enterprise agreement discount value** separately from commitment utilization. |

### Charge Categories Explained
- **`Usage`:** Ongoing metered consumption of cloud infrastructure (e.g., EC2 hours, S3 GB-months, SQL DTUs).
- **`Purchase`:** Upfront or recurring commitment/reservation fees (e.g., buying a 1-year Reserved Instance—shows up in `BilledCost` when purchased, while `EffectiveCost` amortizes it over the term).
- **`Tax`:** Government taxes or surcharges applied to the invoice (e.g., GST/VAT; in FOCUS, `PricingQuantity` must be `null` on `Tax` rows).
- **`Credit`:** Provider credits or promotional offsets reducing the invoice (typically negative amounts).
- **`Adjustment`:** Post-billing corrections, refunds, or rounding adjustments.

### Why These Columns Cannot Be Swapped
- Using `BilledCost` instead of `EffectiveCost` for **Unit Economics** makes cost-per-user jump artificially on the day a 1-year Savings Plan is purchased and look artificially low on other days.
- Using `EffectiveCost` for **invoice matching** won't match your monthly credit-card/wire invoice if upfront commitments were amortized across 12 months.
- Using `ListCost` hides real negotiated enterprise discounts.
