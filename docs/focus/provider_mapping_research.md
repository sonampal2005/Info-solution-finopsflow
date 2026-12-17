# AWS & Azure to FOCUS 1.0 Mapping Research

This document maps our actual Week 1 processed datasets—`data/processed/aws_billing.parquet` (11 columns) and `data/processed/azure_billing.parquet` (11 columns)—against the FOCUS 1.0 specification before implementing the Day 9 standardization engine.

---

## 1. Mapping Categories Summary

1. **Direct Mapping:** Source field maps 1-to-1 into FOCUS 1.0 with at most type casting or cleanup (`BillingAccountId`, `BillingCurrency`, `ChargePeriodStart`, `ServiceName`, `BilledCost`).
2. **Requires Transformation / Derivation:** Value must be derived from provider rules, lookups, or timestamp math (`ProviderName`, `PublisherName`, `ServiceCategory`, `ChargeCategory`, `ChargePeriodEnd` for Azure, `BillingPeriodStart`/`BillingPeriodEnd`, `EffectiveCost` approximation when amortization data is absent, `PricingQuantity`, `ConsumedQuantity`, `PricingCurrency`, `ChargeDescription`, and restoring `null` on `ResourceId` where Week 1 cleaning filled `"Unallocated"`).
3. **Unavailable in Current Synthetic Sample Dataset:** Required FOCUS 1.0 columns whose underlying pricing tables are **not present** in our minimal 11-column Week 1 samples (`BillingAccountName`, `ListCost`, `ContractedCost`). These are **missing source data in our sample**, NOT optional/nullable FOCUS fields—and must be explicitly tracked as synthetic-sample gaps/fallbacks during Day 9 implementation.

> **Important Distinction (`ResourceId` vs. Missing Sample Fields):**  
> - `ResourceId` being empty on `AWSSupport` (`Tax`) or shared Azure `Bandwidth` is **valid FOCUS 1.0 nullability** (`Allows Nulls: Yes`). (Note: Day 5 cleaning filled empty `ResourceId`s with `"Unallocated"`—in Day 9 FOCUS standardization we should convert `"Unallocated"` back to `null` or keep raw ID null semantics aligned with FOCUS.)  
> - By contrast, `ListCost` and `ContractedCost` are **Mandatory, Non-Null** in FOCUS 1.0; they are absent solely because our Day 2 synthetic sample only generated net/unblended cost (`lineItem/UnblendedCost` / `CostInBillingCurrency`).

---

## 2. Structured Provider Mapping Table

### AWS (`data/processed/aws_billing.parquet`)

| Provider | Source Field | FOCUS 1.0 Field | Transformation Rule | Target Data Type | Nullability | Mapping Status |
|---|---|---|---|---|---|---|
| AWS | *(constant)* | `ProviderName` | Constant `"AWS"` | String | Non-Null | Derived |
| AWS | *(constant)* | `PublisherName` | Constant `"Amazon Web Services"` (all sample rows are native AWS services) | String | Non-Null | Derived |
| AWS | `lineItem/UsageAccountId` | `BillingAccountId` | Direct copy (already `string`) | String | Non-Null | Direct |
| AWS | *(unavailable)* | `BillingAccountName` | Unavailable in 11-col sample; set `null` (or lookup map) | String | Nullable | Unavailable in Sample |
| AWS | `lineItem/UsageStartDate` | `BillingPeriodStart` | Derive month start: `DATE_TRUNC('month', min(UsageStartDate))` UTC | Date/Time (UTC) | Non-Null | Derived |
| AWS | `lineItem/UsageStartDate` | `BillingPeriodEnd` | Derive exclusive next-month start UTC | Date/Time (UTC) | Non-Null | Derived |
| AWS | `lineItem/CurrencyCode` | `BillingCurrency` | Direct copy (`INR`) | String | Non-Null | Direct |
| AWS | `lineItem/CurrencyCode` | `PricingCurrency` | Derive same as `BillingCurrency` (`INR`) in single-currency sample | String | Non-Null | Derived |
| AWS | `lineItem/UsageStartDate` | `ChargePeriodStart` | Direct copy (`timestamp[us, tz=UTC]`) | Date/Time (UTC) | Non-Null | Direct |
| AWS | `lineItem/UsageEndDate` | `ChargePeriodEnd` | Direct copy (`timestamp[us, tz=UTC]`) | Date/Time (UTC) | Non-Null | Direct |
| AWS | `lineItem/LineItemType` | `ChargeCategory` | Map `"Usage"` → `"Usage"`, `"Tax"` → `"Tax"` (`Credit`/`Fee` handled via lookup) | String | Non-Null | Derived |
| AWS | `ProductCode`, `lineItem/UsageType` | `ChargeDescription` | Derive summary e.g. `f"{ProductCode}: {UsageType}"` | String | Nullable (should populate) | Derived |
| AWS | `ProductCode` | `ServiceName` | Direct copy (`AmazonEC2`, `AmazonRDS`, `AmazonS3`, `AWSLambda`, `AWSSupport`) | String | Non-Null | Direct |
| AWS | `ProductCode` | `ServiceCategory` | Map `AmazonEC2`/`AWSLambda` → `Compute`, `AmazonRDS` → `Databases`, `AmazonS3` → `Storage`, `AWSSupport` → `Other` | String | Non-Null | Derived |
| AWS | `lineItem/ResourceId` | `ResourceId` | Direct copy; convert Day 5 `"Unallocated"` back to `null` for FOCUS compliance | String | Nullable (`Conditional`) | Direct (with null restore) |
| AWS | `lineItem/UnblendedCost` | `BilledCost` | Direct copy (`Decimal` / `double`) | Decimal | Non-Null | Direct |
| AWS | `lineItem/UnblendedCost` | `EffectiveCost` | Without Savings Plan/RI amortization cols in sample, equals `BilledCost` (documented assumption) | Decimal | Non-Null | Derived (sample assumption) |
| AWS | *(unavailable)* | `ListCost` | Not in sample (real CUR uses `pricing/publicOnDemandCost`) | Decimal | Non-Null (spec) | Unavailable in Sample |
| AWS | *(unavailable)* | `ContractedCost` | Not in sample (requires negotiated rate sheet) | Decimal | Non-Null (spec) | Unavailable in Sample |
| AWS | `lineItem/UsageAmount` | `PricingQuantity` | Copy for `Usage`; set `null` when `ChargeCategory == "Tax"` per FOCUS 1.0 | Decimal | Conditional Null | Derived |
| AWS | `lineItem/UsageAmount` | `ConsumedQuantity` | Copy for `Usage`; set `null` when `ChargeCategory != "Usage"` per FOCUS 1.0 | Decimal | Conditional Null | Derived |

### Azure (`data/processed/azure_billing.parquet`)

| Provider | Source Field | FOCUS 1.0 Field | Transformation Rule | Target Data Type | Nullability | Mapping Status |
|---|---|---|---|---|---|---|
| Azure | *(constant)* | `ProviderName` | Constant `"Azure"` | String | Non-Null | Derived |
| Azure | *(constant)* | `PublisherName` | Constant `"Microsoft"` (all sample rows are native Azure services) | String | Non-Null | Derived |
| Azure | `SubscriptionId` | `BillingAccountId` | Direct copy (`sub-prod-001`, `sub-analytics-002`) | String | Non-Null | Direct |
| Azure | *(unavailable)* | `BillingAccountName` | Unavailable in 11-col sample; set `null` (or lookup map) | String | Nullable | Unavailable in Sample |
| Azure | `Date` | `BillingPeriodStart` | Derive month start: `DATE_TRUNC('month', min(Date))` UTC | Date/Time (UTC) | Non-Null | Derived |
| Azure | `Date` | `BillingPeriodEnd` | Derive exclusive next-month start UTC | Date/Time (UTC) | Non-Null | Derived |
| Azure | `BillingCurrency` | `BillingCurrency` | Direct copy (`INR`) | String | Non-Null | Direct |
| Azure | `BillingCurrency` | `PricingCurrency` | Derive same as `BillingCurrency` (`INR`) in single-currency sample | String | Non-Null | Derived |
| Azure | `Date` | `ChargePeriodStart` | Direct copy (`timestamp[us, tz=UTC]`) | Date/Time (UTC) | Non-Null | Direct |
| Azure | `Date` | `ChargePeriodEnd` | Derive exclusive day end: `Date + 1 day` UTC | Date/Time (UTC) | Non-Null | Derived |
| Azure | *(constant / rule)* | `ChargeCategory` | Default `"Usage"` (all sample rows represent metered usage; future `ChargeType` column maps credits/taxes) | String | Non-Null | Derived |
| Azure | `MeterCategory`, `MeterName` | `ChargeDescription` | Derive summary e.g. `f"{MeterCategory} - {MeterName}"` | String | Nullable (should populate) | Derived |
| Azure | `MeterCategory` | `ServiceName` | Direct copy (`Virtual Machines`, `SQL Database`, `Storage`, `Azure App Service`, `Bandwidth`) | String | Non-Null | Direct |
| Azure | `MeterCategory` | `ServiceCategory` | Map `Virtual Machines` → `Compute`, `Azure App Service` → `Web` (or `Compute`), `SQL Database` → `Databases`, `Storage` → `Storage`, `Bandwidth` → `Networking` | String | Non-Null | Derived |
| Azure | `ResourceId` | `ResourceId` | Direct copy; convert Day 5 `"Unallocated"` back to `null` on shared `Bandwidth` rows | String | Nullable (`Conditional`) | Direct (with null restore) |
| Azure | `CostInBillingCurrency` | `BilledCost` | Direct copy (`Decimal` / `double`) | Decimal | Non-Null | Direct |
| Azure | `CostInBillingCurrency` | `EffectiveCost` | Without amortized Azure export cols in sample, equals `BilledCost` (documented assumption) | Decimal | Non-Null | Derived (sample assumption) |
| Azure | *(unavailable)* | `ListCost` | Not in sample (real Azure export uses `PayGPrice * Quantity`) | Decimal | Non-Null (spec) | Unavailable in Sample |
| Azure | *(unavailable)* | `ContractedCost` | Not in sample (real Azure export uses `UnitPrice * Quantity`) | Decimal | Non-Null (spec) | Unavailable in Sample |
| Azure | `Quantity` | `PricingQuantity` | Direct copy for `Usage` rows | Decimal | Conditional Null | Direct / Derived |
| Azure | `Quantity` | `ConsumedQuantity` | Direct copy for `Usage` rows | Decimal | Conditional Null | Direct / Derived |

---

## 3. Additional Source Columns Preserved Outside Core 21

Week 1 datasets also include useful provider columns (`identity/LineItemId`, `lineItem/UsageType`, `ResourceGroup`, `ConsumedService`, `MeterName`, `UnitOfMeasure`) that can map to extended FOCUS 1.0 columns (`ResourceType` / `PricingUnit` / `ConsumedUnit` / `SkuMeterId` / `x_` provider-extension columns) when building the Day 9 standardization engine.
