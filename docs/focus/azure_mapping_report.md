# Azure to FOCUS 1.0 Mapping Report

Generated from running [azure_focus_mapper.py](../../data-engine/standardization/providers/azure_focus_mapper.py) against `data/processed/azure_billing.parquet`.

---

## 1. Execution, Schema Parity & Reconciliation Summary

| Metric | Value |
|---|---|
| **FOCUS Version** | `1.0` |
| **Provider** | `Azure` |
| **Source File** | `data/processed/azure_billing.parquet` (`70` rows) |
| **Output File** | `data/standardized/azure/azure_focus.parquet` (`70` rows, `26` columns, `12,727` bytes Snappy) |
| **Record Counts Match** | `True` (`70 == 70`) |
| **Source `CostInBillingCurrency` Total** | `143,358.66 INR` |
| **FOCUS `BilledCost` Total** | `143,358.66 INR` |
| **FOCUS `EffectiveCost` Total** | `143,358.66 INR` (`equals_billed_cost_no_amortization_cols_in_source`) |
| **Financial Totals Match** | `True` |
| **Schema Parity with AWS (`aws_focus.parquet`)** | `True` (`26 == 26` columns, exact Arrow type match) |
| **Validation Status** | `passed_with_warnings` (`0` errors, `3` synthetic-sample warnings) |

---

## 2. Field Transformation Summary

| FOCUS Column | Azure Source Field | Transformation / Rule | Status |
|---|---|---|---|
| `ProviderName` | *(constant)* | Constant `'Azure'` | Derived |
| `PublisherName` | `PublisherName` / `ConsumedService` | `'Microsoft'` for native `Microsoft.*` providers | Derived |
| `BillingAccountId` | `SubscriptionId` | Direct subscription ID copy | Direct |
| `BillingAccountName` | `SubscriptionName` *(absent)* | Left `null` (never fabricated) | Unavailable (`null`) |
| `BillingPeriodStart` | `Date` | Inclusive UTC month start (`2026-12-01T00:00:00Z`) | Derived |
| `BillingPeriodEnd` | `Date` | Exclusive UTC next-month start (`2027-01-01T00:00:00Z`) | Derived |
| `BillingCurrency` | `BillingCurrency` | Direct ISO 4217 uppercase (`INR`) | Direct |
| `PricingCurrency` | `PricingCurrency` / `BillingCurrency` | Uses `PricingCurrency` if present, else `BillingCurrency` | Derived |
| `ChargePeriodStart` | `Date` | Direct UTC midnight timestamp (`timestamp[us, tz=UTC]`) | Direct |
| `ChargePeriodEnd` | `Date` | Exclusive UTC day end (`Date + 1 day`) | Derived |
| `ChargeCategory` | `ChargeType` / Usage rule | Mapped via `AZURE_CHARGE_CATEGORY_MAP`; defaults to `'Usage'` | Derived |
| `ChargeDescription` | `MeterCategory`, `MeterName`, `ResourceGroup` | `f"{MeterCategory}: {MeterName} ({ResourceGroup})"` | Derived |
| `ServiceName` | `MeterCategory` | Direct Azure service category name | Direct |
| `ServiceCategory` | `MeterCategory` | Official FOCUS 1.0 taxonomy (`Compute`, `Web`, `Databases`, `Storage`, `Networking`) | Derived |
| `ResourceId` | `ResourceId` | Preserved ARM URI; Day 5 `'Unallocated'` restored to `null` | Direct (null restored) |
| `ResourceType` | `MeterCategory` | Mapped via `AZURE_RESOURCE_TYPE_MAP` (`null` when `ResourceId` is `null`) | Derived |
| `BilledCost` | `CostInBillingCurrency` | Fixed-point `Decimal(18, 6)` invoice charge | Direct |
| `EffectiveCost` | `AmortizedCost` / `EffectivePrice*Quantity` / `CostInBillingCurrency` | Uses amortized cost if present; equals `BilledCost` when no amortization cols exist | Derived |
| `ListCost` | `PayGPrice * Quantity` *(absent)* | Left `null` (never fabricated) | Unavailable (`null`) |
| `ContractedCost` | `UnitPrice * Quantity` *(absent)* | Left `null` (never fabricated) | Unavailable (`null`) |
| `PricingQuantity` | `Quantity` | `Decimal(18, 6)` for `Usage`/`Purchase`; `null` for `Tax` | Derived |
| `PricingUnit` | `UnitOfMeasure` | `'1 Hour'`→`'Hours'`, `'1 GB/Month'`→`'GB-Month'`, `'1 GB'`→`'GB'` | Derived |
| `ConsumedQuantity` | `Quantity` | `Decimal(18, 6)` for `Usage`; `null` when `ChargeCategory != 'Usage'` | Derived |
| `ConsumedUnit` | `UnitOfMeasure` | `'1 Hour'`→`'Hours'`, `'1 GB/Month'`→`'GB'`, `'1 GB'`→`'GB'` | Derived |
| `x_SourceRecordId` | `Date`, `SubscriptionId`, `MeterCategory`, `MeterName`, row | Deterministic SHA-1 key matching AWS's `x_SourceRecordId` | Traceability |
| `x_SourceFile` | `<source_path>` | FOCUS `x_` extension preserving source file name | Traceability |
