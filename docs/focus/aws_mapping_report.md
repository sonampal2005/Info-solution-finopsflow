# AWS to FOCUS 1.0 Mapping Report

Generated from running [aws_focus_mapper.py](../../data-engine/standardization/providers/aws_focus_mapper.py) against `data/processed/aws_billing.parquet`.

---

## 1. Execution & Financial Reconciliation Summary

| Metric | Value |
|---|---|
| **FOCUS Version** | `1.0` |
| **Provider** | `AWS` |
| **Source File** | `data/processed/aws_billing.parquet` (`84` rows) |
| **Output File** | `data/standardized/aws/aws_focus.parquet` (`84` rows, `26` columns, `11,812` bytes Snappy) |
| **Record Counts Match** | `True` (`84 == 84`) |
| **Source `lineItem/UnblendedCost` Total** | `332,891.73 INR` |
| **FOCUS `BilledCost` Total** | `332,891.73 INR` |
| **FOCUS `EffectiveCost` Total** | `332,891.73 INR` (`equals_billed_cost_no_commitments_in_source`) |
| **Financial Totals Match** | `True` |
| **Validation Status** | `passed_with_warnings` (`0` errors, `3` synthetic-sample warnings) |

---

## 2. Field Transformation Summary

| FOCUS Column | AWS Source Field | Transformation / Rule | Status |
|---|---|---|---|
| `ProviderName` | *(constant)* | Constant `'AWS'` | Derived |
| `PublisherName` | `bill/BillingEntity` / `ProductCode` | `'Amazon Web Services'` for native AWS services | Derived |
| `BillingAccountId` | `lineItem/UsageAccountId` | Direct string copy | Direct |
| `BillingAccountName` | `bill/PayerAccountName` *(absent)* | Left `null` (never fabricated) | Unavailable (`null`) |
| `BillingPeriodStart` | `lineItem/UsageStartDate` | Inclusive UTC month start (`2026-12-01T00:00:00Z`) | Derived |
| `BillingPeriodEnd` | `lineItem/UsageStartDate` | Exclusive UTC next-month start (`2027-01-01T00:00:00Z`) | Derived |
| `BillingCurrency` | `lineItem/CurrencyCode` | Direct ISO 4217 uppercase (`INR`) | Direct |
| `PricingCurrency` | `pricing/currency` / `CurrencyCode` | Uses `pricing/currency` if present, else `BillingCurrency` | Derived |
| `ChargePeriodStart` | `lineItem/UsageStartDate` | Direct UTC timestamp (`timestamp[us, tz=UTC]`) | Direct |
| `ChargePeriodEnd` | `lineItem/UsageEndDate` | Direct UTC timestamp (`timestamp[us, tz=UTC]`) | Direct |
| `ChargeCategory` | `lineItem/LineItemType` | `'Usage'` → `'Usage'`, `'Tax'` → `'Tax'` | Derived |
| `ChargeDescription` | `ProductCode`, `UsageType`, `LineItemType` | `f"{ProductCode}: {UsageType} ({LineItemType})"` | Derived |
| `ServiceName` | `ProductCode` | Direct AWS service code (`AmazonEC2`, `AmazonRDS`, etc.) | Direct |
| `ServiceCategory` | `ProductCode` | Official FOCUS 1.0 taxonomy (`Compute`, `Databases`, `Storage`, `Other`) | Derived |
| `ResourceId` | `lineItem/ResourceId` | Preserved ID/ARN; Day 5 `'Unallocated'` restored to `null` | Direct (null restored) |
| `ResourceType` | `ProductCode` | `EC2 Instance`, `RDS Database`, `S3 Bucket`, `Lambda Function`, or `null` | Derived |
| `BilledCost` | `lineItem/UnblendedCost` | Fixed-point `Decimal(18, 6)` invoice charge | Direct |
| `EffectiveCost` | Amortized CUR col / `UnblendedCost` | Uses CUR amortized cost if present; equals `BilledCost` when no commitments exist | Derived |
| `ListCost` | `pricing/publicOnDemandCost` *(absent)* | Left `null` (never fabricated) | Unavailable (`null`) |
| `ContractedCost` | `lineItem/NetUnblendedCost` *(absent)* | Left `null` (never fabricated) | Unavailable (`null`) |
| `PricingQuantity` | `lineItem/UsageAmount` | `Decimal(18, 6)` for `Usage`/`Purchase`; `null` for `Tax` | Derived |
| `PricingUnit` | `lineItem/UsageType` | `Hours` / `GB-Month` / `Requests`; `null` for `Tax` | Derived |
| `ConsumedQuantity` | `lineItem/UsageAmount` | `Decimal(18, 6)` for `Usage`; `null` when `ChargeCategory != 'Usage'` | Derived |
| `ConsumedUnit` | `lineItem/UsageType` | `Hours` / `GB` / `Requests`; `null` when `ChargeCategory != 'Usage'` | Derived |
| `x_SourceRecordId` | `identity/LineItemId` | FOCUS `x_` extension preserving CUR line-item traceability | Traceability |
| `x_SourceFile` | `<source_path>` | FOCUS `x_` extension preserving source file name | Traceability |

---

## 3. Validation Warnings Summary

- **`BillingAccountName` (`84` nulls):** Non-blocking warning (`bill/PayerAccountName` absent in 11-column sample).
- **`ListCost` (`84` nulls):** Non-blocking warning (`pricing/publicOnDemandCost` absent in synthetic sample).
- **`ContractedCost` (`84` nulls):** Non-blocking warning (`lineItem/NetUnblendedCost` absent in synthetic sample).
- **Blocking Errors:** `0` (`is_valid = True`).
