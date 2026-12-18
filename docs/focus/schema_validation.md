# FinOpsFlow FOCUS 1.0 Schema Validation Guide

This document describes the validation rules implemented in [focus_validator.py](../../data-engine/standardization/validation/focus_validator.py) using the declarative configuration in [schema_config.py](../../data-engine/standardization/schema/schema_config.py).

---

## 1. Validation Workflow

`validate_focus_schema(data)` accepts either a **Pandas DataFrame** or a **PyArrow Table** and outputs a structured `FocusValidationReport` containing:
- `focus_version` (`"1.0"`)
- `total_records`
- `is_valid` (`True` when `error_count == 0`)
- `validation_status` (`"passed"`, `"passed_with_warnings"`, or `"failed"`)
- `missing_required_columns` and `missing_optional_columns`
- `errors` and `warnings` (`ValidationIssue` items with `severity`, `column`, `rule`, `affected_count`, `message`, and `sample_indices`)

---

## 2. Errors vs. Warnings (Why Both Exist)

Separating blocking **errors** from non-blocking **warnings** prevents real-world conditional fields or synthetic-sample gaps from falsely crashing the pipeline while still blocking corrupt financial data.

### Blocking Errors (`severity = "error"`, `is_valid = False`)
- **Missing required columns:** Any of the 20 required FOCUS columns is absent.
- **Empty dataset:** 0 records in the standardized output.
- **Strict null violations:** Null or blank values in the 14 non-nullable columns (`ProviderName`, `BillingAccountId`, `BillingPeriodStart/End`, `BillingCurrency`, `PricingCurrency`, `ChargePeriodStart/End`, `ChargeCategory`, `ServiceName`, `ServiceCategory`, `BilledCost`, `EffectiveCost`).
- **Invalid data types:** Unparseable decimals, booleans/NaN/Inf in `decimal` columns, invalid ISO 4217 currency codes (`^[A-Z]{3}$`), or unparseable UTC timestamps.
- **Invalid taxonomy values:** `ChargeCategory` outside `{Usage, Purchase, Tax, Credit, Adjustment}` or `ServiceCategory` outside the 19 official FOCUS 1.0 categories.
- **Invalid period ordering:** `BillingPeriodEnd <= BillingPeriodStart` or `ChargePeriodEnd <= ChargePeriodStart`.
- **Negative quantities:** Negative `PricingQuantity` or `ConsumedQuantity`.
- **FOCUS conditional violations:**
  - `PricingQuantity` is non-null when `ChargeCategory == 'Tax'`.
  - `PricingQuantity` is null when `ChargeCategory` is `'Usage'` or `'Purchase'`.
  - `ConsumedQuantity` is non-null when `ChargeCategory != 'Usage'`.

### Non-Blocking Warnings (`severity = "warning"`, `validation_status = "passed_with_warnings"`)
- **Omitted optional columns:** `ResourceId`, `ResourceType`, `PricingUnit`, or `ConsumedUnit` not included in a dataset.
- **Synthetic-sample / recommended nulls:** Null values in `ListCost`, `ContractedCost`, `BillingAccountName`, or `ChargeDescription` (explicitly surfaced so analysts know list/contracted rate sheets are missing without breaking Week 1 sample pipelines).
- **`Usage` missing `ConsumedQuantity`:** Flagged as a warning when usage consumption volume is unavailable.

---

## 3. Running Schema & Validator Checks (PowerShell)

```powershell
$env:PYTHONPATH="data-engine"

# Inspect canonical 24-column FOCUS 1.0 PyArrow schema
python data-engine\standardization\schema\focus_schema.py

# Inspect declarative schema config & validation rules
python data-engine\standardization\schema\schema_config.py

# Validate a strict FOCUS 1.0 Arrow Table
python data-engine\standardization\validation\focus_validator.py
```
