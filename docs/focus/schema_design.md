# FinOpsFlow FOCUS 1.0 Schema Design

This document explains the design of FinOpsFlow's canonical **24-column FOCUS 1.0 schema**, implemented in [focus_schema.py](../../data-engine/standardization/schema/focus_schema.py) and [schema_config.py](../../data-engine/standardization/schema/schema_config.py).

---

## 1. How This Schema Supports Multiple Cloud Providers

Without a standardized schema, every downstream query in Week 1 (`analytics_queries.sql`) required provider-specific `UNION ALL` CTEs (`lineItem/UnblendedCost` vs. `CostInBillingCurrency`, `ProductCode` vs. `MeterCategory`).

By enforcing **one canonical FOCUS 1.0 PyArrow schema (`get_pyarrow_schema()`)**:
- **AWS CUR, Azure Billing, and future GCP/SaaS exports** all normalize into identical columns, types, and taxonomies (`ServiceCategory`, `ChargeCategory`).
- **Downstream layers become provider-agnostic:** DuckDB analytics, dbt marts, Unit Economics (`Cost per DAU`), Isolation Forest anomaly detection, and React charts query one unified dataset without provider-specific `CASE` hacks.
- **Zero schema drift:** `pa.field(name, arrow_type, nullable=...)` locks types and nullability at Parquet write time.

---

## 2. Why Each Selected Column Is Included

### A. Provider, Account & Period Dimensions (12 Required Columns)

| Column | Type (`Arrow`) | Nullable | Why It Is Required |
|---|---|---|---|
| `ProviderName` | `string` | No | Identifies the cloud vendor (`AWS`, `Azure`) for multi-cloud spend comparisons. |
| `PublisherName` | `string` | No | Separates cloud-native services (`Amazon Web Services`, `Microsoft`) from Marketplace ISVs. |
| `BillingAccountId` | `string` | No | Normalizes AWS `UsageAccountId` and Azure `SubscriptionId` for account-level chargeback. |
| `BillingAccountName` | `string` | Yes | Human-readable account label for executive reporting; nullable when exports omit display names. |
| `BillingPeriodStart` | `timestamp[us, tz=UTC]` | No | Inclusive invoice period start for monthly reconciliation. |
| `BillingPeriodEnd` | `timestamp[us, tz=UTC]` | No | Exclusive invoice period end (`> BillingPeriodStart`). |
| `BillingCurrency` | `string` (`^[A-Z]{3}$`) | No | Prevents summing unlike currencies (e.g., `INR` vs `USD`). |
| `PricingCurrency` | `string` (`^[A-Z]{3}$`) | No | Tracks SKU pricing currency separately from invoice currency. |
| `ChargePeriodStart` | `timestamp[us, tz=UTC]` | No | Aligns AWS timestamps and Azure daily dates onto a single UTC timeline for daily trends & ML. |
| `ChargePeriodEnd` | `timestamp[us, tz=UTC]` | No | Defines exact charge duration (`> ChargePeriodStart`). |
| `ChargeCategory` | `string` | No | Separates `Usage`, `Purchase`, `Tax`, `Credit`, and `Adjustment` rows accurately. |
| `ChargeDescription` | `string` | Yes | Self-contained human summary of each line item (`should not be null` per FOCUS 1.0). |

### B. Service & Resource Dimensions (2 Required + 2 Optional/Conditional)

| Column | Type (`Arrow`) | Requirement / Nullable | Why Included |
|---|---|---|---|
| `ServiceName` | `string` | Required / Non-Null | Preserves vendor service names (`AmazonEC2`, `Virtual Machines`) for drill-downs. |
| `ServiceCategory` | `string` | Required / Non-Null | Maps services into FOCUS 1.0's 19 functional buckets (`Compute`, `Databases`, `Storage`, `Networking`, etc.). |
| `ResourceId` | `string` | Optional (`Conditional`) / Yes | Enables resource-level anomaly detection; legitimately `null` on account fees, taxes (`AWSSupport`), and shared network charges. |
| `ResourceType` | `string` | Optional (`Recommended`) / Yes | Groups infrastructure by resource kind (`EC2 Instance`, `Virtual Machine`, `SQL Database`). |

### C. Financial Cost & Usage Metrics (6 Required + 2 Optional Unit Columns)

| Column | Type (`Arrow`) | Requirement / Nullable | Why Included |
|---|---|---|---|
| `BilledCost` | `decimal128(18, 6)` | Required / Non-Null | Invoice/cash cost matching vendor bills. |
| `EffectiveCost` | `decimal128(18, 6)` | Required / Non-Null | Primary cost metric for **Unit Economics** and **Anomaly Detection**. |
| `ListCost` | `decimal128(18, 6)` | Required / Yes *(sample gap)* | Baseline on-demand cost for Effective Savings Rate; emits a validation warning if absent in minimal synthetic samples. |
| `ContractedCost` | `decimal128(18, 6)` | Required / Yes *(sample gap)* | Negotiated contract cost before commitment discounts; emits a validation warning if absent in minimal synthetic samples. |
| `PricingQuantity` | `decimal128(18, 6)` | Required / Yes *(conditional)* | SKU pricing volume; non-null for `Usage`/`Purchase`, strictly `null` for `Tax`. |
| `PricingUnit` | `string` | Optional (`Conditional`) / Yes | Unit corresponding to `PricingQuantity` (`Hours`, `GB-Month`). |
| `ConsumedQuantity` | `decimal128(18, 6)` | Required / Yes *(conditional)* | Physical consumption volume; populated for `Usage`, strictly `null` when `ChargeCategory != 'Usage'`. |
| `ConsumedUnit` | `string` | Optional (`Conditional`) / Yes | Unit corresponding to `ConsumedQuantity` (`Hours`, `GB`, `Requests`). |

---

## 3. Financial & Temporal Precision Decisions

1. **Fixed-Point `decimal128(18, 6)` over `float64`:** Binary floats suffer representation drift (`0.1 + 0.2 == 0.30000000000000004`). `to_focus_decimal()` converts via `str(value)` → `Decimal` quantized with `ROUND_HALF_UP` to `0.000001` (6 decimal places), guaranteeing exact multi-million-row reconciliations.
2. **UTC Timestamps (`timestamp[us, tz=UTC]`):** All period columns retain explicit UTC timezone metadata so local system timezones (e.g., IST `+05:30`) never shift daily boundaries.
3. **ISO 4217 Currency Codes:** `normalize_currency_code()` enforces trimmed, uppercase 3-letter codes (`^[A-Z]{3}$`) paired with cost aggregations.
