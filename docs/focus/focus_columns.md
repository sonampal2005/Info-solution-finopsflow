# Core FOCUS 1.0 Column Reference

This reference documents the **21 core FOCUS 1.0 columns** studied on Day 8 using the official FinOps Foundation FOCUS 1.0 specification.

> **Important Note on `UsageQuantity`:** **`UsageQuantity` is NOT a FOCUS 1.0 column.** FOCUS 1.0 splits quantity into **`PricingQuantity`** (quantity used to calculate cost based on `PricingUnit`) and **`ConsumedQuantity`** (physical resource consumption based on `ConsumedUnit`).

---

## 1. Core Column Specification Table

| FOCUS 1.0 Column | Column Type | Data Type | Feature Level | Allows Nulls | Official Definition & Nullability Notes |
|---|---|---|---|---|---|
| `BillingAccountId` | Dimension | String | **Mandatory** | **No** | Provider-assigned unique ID for the billing account charged on the invoice. |
| `BillingAccountName` | Dimension | String | **Mandatory** *(conditional presence)* | **Yes** | Display name of the billing account; must not be null when the provider supports account display names. |
| `BillingPeriodStart` | Dimension | Date/Time (UTC) | **Mandatory** | **No** | Inclusive start timestamp of the billing period covered by the invoice. |
| `BillingPeriodEnd` | Dimension | Date/Time (UTC) | **Mandatory** | **No** | Exclusive end timestamp of the billing period covered by the invoice. |
| `BillingCurrency` | Dimension | String (ISO 4217) | **Mandatory** | **No** | Currency in which the billing account is invoiced (e.g., `INR`, `USD`). |
| `ChargeCategory` | Dimension | String | **Mandatory** | **No** | Highest-level nature of the charge (`Usage`, `Purchase`, `Tax`, `Credit`, `Adjustment`). |
| `ChargeDescription` | Dimension | String | **Mandatory** | **Yes** *(should not be null)* | Self-contained human-readable summary of the charge's purpose and context. |
| `ChargePeriodStart` | Dimension | Date/Time (UTC) | **Mandatory** | **No** | Inclusive start timestamp of the usage or charge event. |
| `ChargePeriodEnd` | Dimension | Date/Time (UTC) | **Mandatory** | **No** | Exclusive end timestamp of the usage or charge event. |
| `EffectiveCost` | Metric | Decimal | **Mandatory** | **No** | Amortized net cost reflecting negotiated discounts and distributed commitment purchases. |
| `BilledCost` | Metric | Decimal | **Mandatory** | **No** | Actual invoiced cost for the charge before commitment amortization. |
| `ListCost` | Metric | Decimal | **Mandatory** | **No** | Pre-discount cost calculated using public on-demand list prices. |
| `ContractedCost` | Metric | Decimal | **Mandatory** | **No** | Cost calculated using negotiated contract rates before commitment discounts. |
| `ProviderName` | Dimension | String | **Mandatory** | **No** | Cloud/technology provider making the service available for purchase (e.g., `AWS`, `Azure`). |
| `PublisherName` | Dimension | String | **Mandatory** | **No** | Entity that produced/created the resource or service (cloud vendor or Marketplace ISV). |
| `ServiceName` | Dimension | String | **Mandatory** | **No** | Display name of the cloud service associated with the charge (e.g., `AmazonEC2`, `Virtual Machines`). |
| `ServiceCategory` | Dimension | String | **Mandatory** | **No** | Standardized functional category from the official FOCUS 1.0 allowed-values list. |
| `ResourceId` | Dimension | String | **Conditional** | **Yes** | Provider-assigned unique resource ID; present when provider supports resource-level billing, and nullable for account/support/shared fees. |
| `PricingQuantity` | Metric | Decimal | **Mandatory** | **Yes** *(conditional)* | Volume used for pricing (`PricingUnit`). Must be non-null for non-correction `Usage`/`Purchase`; must be `null` for `Tax` or when `SkuPriceId` is `null`. |
| `ConsumedQuantity` | Metric | Decimal | **Mandatory** *(when usage supported)* | **Yes** *(conditional)* | Physical consumption volume (`ConsumedUnit`). Non-null for active `Usage` rows; must be `null` when `ChargeCategory` is not `Usage` or `SkuPriceId` is `null`. |
| `PricingCurrency` | Dimension | String (ISO 4217) | **Mandatory** | **No** | Currency in which the SKU unit price was denominated before any invoice currency conversion. |

---

## 2. Official Allowed Values

### `ChargeCategory` (FOCUS 1.0)
- `Usage`
- `Purchase`
- `Tax`
- `Credit`
- `Adjustment`

### `ServiceCategory` (FOCUS 1.0)
`AI and Machine Learning`, `Analytics`, `Business Applications`, `Compute`, `Databases`, `Developer Tools`, `Identity`, `Integration`, `Internet of Things`, `Management and Governance`, `Media`, `Migration`, `Mobile`, `Multicloud`, `Networking`, `Security`, `Storage`, `Web`, `Other`.
