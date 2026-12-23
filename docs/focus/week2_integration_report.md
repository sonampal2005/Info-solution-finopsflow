# Week 2 Completion & Integration Report (Days 8–14)

This document summarizes the **Week 2 FOCUS 1.0 Standardization & dbt Financial Analytics** layer integrated into FinOpsFlow.

---

## 1. End-to-End Week 2 Architecture

```text
Raw Cloud Billing CSVs (data/raw/aws_billing.csv, data/raw/azure_billing.csv)
        │
        ▼  [Week 1: data-engine/pipeline.py]
Cleaned Snappy Parquet (data/processed/*.parquet) + DuckDB Raw Tables (main.aws_billing, main.azure_billing)
        │
        ▼  [Days 9–12: data-engine/standardization/standardization_service.py]
Provider FOCUS Mappers (aws_focus_mapper.py, azure_focus_mapper.py) + Schema Validator (focus_validator.py)
        │
        ▼
Standardized FOCUS 1.0 Parquet:
  ├── data/standardized/aws/aws_focus.parquet         (84 rows, 26 cols)
  ├── data/standardized/azure/azure_focus.parquet     (70 rows, 26 cols)
  └── data/standardized/unified/unified_focus.parquet (154 rows, 26 cols)
        │
        ▼  [Days 13–14: analytics/dbt_project/ via dbt-duckdb]
dbt Staging Views (analytics.stg_aws_billing, stg_azure_billing, stg_focus_billing)
        │
        ▼
dbt Mart Star Schema & Financial Aggregations (DuckDB tables in analytics schema):
  ├── dim_cloud_provider         (2 rows)
  ├── dim_service                (10 rows)
  ├── fct_billing                (154 rows)
  ├── fct_daily_cloud_cost       (28 rows; captures Dec 10 AWS compute spike)
  ├── fct_monthly_cloud_cost     (2 rows; AWS 69.9% vs Azure 30.1% in 2026-12)
  ├── fct_provider_spend         (2 rows)
  ├── fct_service_spend          (10 rows)
  ├── fct_service_category_spend (9 rows)
  └── fct_account_spend          (4 rows)
```

---

## 2. Week 2 Day-by-Day Summary

| Day | Deliverable | Key Artifacts |
|---|---|---|
| **Day 8** | FOCUS 1.0 specification research & provider field mapping | [focus_overview.md](focus_overview.md), [focus_columns.md](focus_columns.md), [provider_mapping_research.md](provider_mapping_research.md) |
| **Day 9** | Canonical 24-column FOCUS 1.0 Arrow schema (`decimal128(18, 6)`), config, and validator | `data-engine/standardization/schema/`, `data-engine/standardization/validation/`, [schema_design.md](schema_design.md), [schema_validation.md](schema_validation.md) |
| **Day 10** | AWS CUR → FOCUS 1.0 transformation engine & reconciliation | `data-engine/standardization/providers/aws_focus_mapper.py`, [aws_mapping_report.md](aws_mapping_report.md) |
| **Day 11** | Azure Billing → FOCUS 1.0 transformation engine with exact Arrow schema parity | `data-engine/standardization/providers/azure_focus_mapper.py`, [azure_mapping_report.md](azure_mapping_report.md) |
| **Day 12** | Unified standardization orchestrator, provider detector & unmapped-field audit | `data-engine/standardization/{standardization_service,provider_detector,mapping_report}.py` |
| **Day 13** | `dbt-core` (`1.12.8`) + `dbt-duckdb` (`1.12.0`) setup, Parquet sources, staging views, `78` staging tests | `analytics/dbt_project/{dbt_project.yml,profiles.yml,macros/,models/sources.yml,models/staging/}` |
| **Day 14** | Daily/monthly/provider/service/category/account dbt marts, `107` mart + reconciliation tests, Week 2 integration | `analytics/dbt_project/{models/marts/,tests/}` |

---

## 3. Financial Reconciliation & Investigated Differences

1. **Raw → Processed → FOCUS Unified → dbt Marts:**
   - **AWS (`INR`):** `84` records, `332,891.73` (`BilledCost = EffectiveCost`, zero commitment/amortization rows in source).
   - **Azure (`INR`):** `70` records, `143,358.66` (`BilledCost = EffectiveCost`, zero amortization rows in source).
   - **Unified (`INR`):** `154` records, `476,250.39` across all 7 mart fact tables (`0` row or cost deltas).
   - **Dec 10 Spike:** `52,144.53 INR` total (`41,795.55` AWS + `10,348.98` Azure).
2. **ServiceCategory Taxonomy Difference (Week 1 SQL vs. FOCUS 1.0):**
   - Week 1's ad-hoc `CASE` SQL (`data-engine/database/analytics_queries.sql`) used `'Support'` for `AWSSupport`, `'Compute'` for `Azure App Service`, and `'Database'` (singular).
   - FOCUS 1.0 standardizes these to `'Other'`, `'Web'`, and `'Databases'`, respectively. Underlying service and total costs are **100% identical**.

---

## 4. Known Data Limitations & Unresolved Items (Intentionally Preserved)

- **Unavailable Mandatory FOCUS Fields in Synthetic Sample:** `BillingAccountName`, `ListCost`, and `ContractedCost` are absent from the synthetic Week 1 CSV exports and remain `NULL` (emitting validation warnings, never fabricated).
- **Source Freshness Check Warning:** `dbt source freshness` (`warn_after: 7 days`, `error_after: 30 days`) emits `WARN` when run more than 7 days after the Dec 14, 2026 synthetic export cutoff; it passes below the 30-day error threshold.
- **Amortization & Commitment Rows:** Neither sample CSV includes Reservations/Savings Plans; `aws_focus_mapper.py` and `azure_focus_mapper.py` already support `AmortizedCost` / `EffectiveCost` enrichment columns when production exports supply them.
