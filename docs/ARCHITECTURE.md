# FinOpsFlow Architecture & Week 1 Pipeline Design

This document describes the implemented **Week 1 (Days 1–7)** ingestion-to-OLAP data pipeline and outlines how upcoming Week 2–4 layers plug into it.

---

## 1. Week 1 Implemented Architecture (Raw CSV → DuckDB OLAP)

```text
data/raw/{aws_billing.csv, azure_billing.csv}   (Untouched source files; SHA-256 verified)
        │
        ▼
[data-engine/ingestion/]
  ├── file_detector.py      ──► Validates .csv / .parquet; rejects unsupported formats
  ├── csv_reader.py         ──► Reads CSVs (+ chunk streaming, ID string preservation)
  ├── parquet_reader.py     ──► Reads Parquet & footer metadata (+ Arrow RecordBatch streaming)
  └── ingestion_service.py  ──► Auto-detects provider (AWS/Azure) & builds IngestionSummary
        │
        ▼
[data-engine/validation/]
  ├── schema_validator.py   ──► Verifies provider-specific mandatory columns
  ├── null_validator.py     ──► Classifies nulls into reject / review / handle policies
  ├── cost_validator.py     ──► Checks numeric costs; separates credits vs unusual negatives
  ├── date_validator.py     ──► Validates date formats & ranges; normalizes to UTC
  └── validation_service.py ──► Produces ValidationReport + valid_df + quarantined invalid_df
        │                       └─► Invalid rows saved to data/processed/quarantine_<provider>.csv
        ▼
[data-engine/processing/]
  ├── cleaner.py            ──► Trims text, uppercases currencies, fills permitted nulls, checks sums
  ├── duplicate_handler.py  ──► Detects exact duplicates while preserving legitimate repeated usage
  ├── type_normalizer.py    ──► Enforces datetime64[us, UTC], float64, and string dtypes
  ├── parquet_writer.py     ──► Writes Snappy-compressed Parquet via PyArrow + round-trip verify
  └── processing_service.py ──► Outputs data/processed/{aws_billing.parquet, azure_billing.parquet}
        │
        ▼
[data-engine/database/]
  ├── duckdb_connection.py  ──► Context-managed read-write / read-only connections (Windows lock-safe)
  ├── table_loader.py       ──► Loads Parquet into data/finops.duckdb (aws_billing, azure_billing)
  ├── analytics_queries.sql ──► Currency-aware spend, category, top driver & Dec 10 spike SQL
  └── query_executor.py     ──► Timed named/parameterized query runner & schema inspector
        │
        ▼
[data-engine/pipeline.py]   ──► Centralized CLI orchestrator returning JSON audit summary
```

---

## 2. Week 1 Module Responsibilities

| Package / File | Responsibility |
|---|---|
| `data-engine/generate_sample_billing.py` | Generates reproducible 14-day synthetic AWS CUR (`84` rows) & Azure (`70` rows) datasets with a Dec 10 compute spike |
| `data-engine/explore_billing.py` | Exploratory Pandas diagnostics (shape, columns, dtypes, summary stats, missing values) |
| `data-engine/ingestion/` | Format validation, CSV/Parquet readers, chunk/batch streaming, provider detection, ingestion summary |
| `data-engine/validation/` | Provider-aware schema, null, cost, and UTC date validation with non-destructive row quarantine |
| `data-engine/processing/` | Text/null cleaning, duplicate auditing, Arrow dtype enforcement, Snappy Parquet conversion |
| `data-engine/database/` | Persistent DuckDB connection management, Parquet loading, currency-aware analytical SQL |
| `data-engine/pipeline.py` | Single end-to-end CLI entry point connecting all Week 1 modules without duplication |
| `data-engine/benchmark_week1.py` | Automated negative tests (quarantine, bad extensions, empty files) + 100k/10M-row scale benchmarks |

---

## 3. Week 2 Implemented Architecture (FOCUS 1.0 & dbt Analytics)

1. **FOCUS 1.0 Standardization (`data-engine/standardization/` → `data/standardized/`):**
   - Canonical 24-column FOCUS 1.0 Arrow schema (`decimal128(18, 6)` costs, UTC timestamps) + lineage (`x_SourceRecordId`, `x_SourceFile`).
   - Provider mappers (`aws_focus_mapper.py`, `azure_focus_mapper.py`) and `standardization_service.py` emit `aws_focus.parquet` (`84` rows), `azure_focus.parquet` (`70` rows), and `unified_focus.parquet` (`154` rows).
2. **dbt Staging & Financial Marts (`analytics/dbt_project/` → `data/finops.duckdb` `analytics` schema):**
   - Parquet-backed sources (`sources.yml`) feed `stg_aws_billing`, `stg_azure_billing`, and `stg_focus_billing` views.
   - Star schema marts (`dim_cloud_provider`, `dim_service`, `fct_billing`, `fct_daily_cloud_cost`, `fct_monthly_cloud_cost`, `fct_provider_spend`, `fct_service_spend`, `fct_service_category_spend`, `fct_account_spend`) verified with `185` passing dbt tests.

For details, see [docs/focus/week2_integration_report.md](focus/week2_integration_report.md).

---

## 4. Planned Week 3–4 Layers (Not Yet Implemented)

1. **Unit Economics & Telemetry (`analytics/`):** Join cloud spend with DAU / API telemetry (plus ClickHouse verification).
2. **Anomaly Detection (`ml-engine/`):** Run Scikit-learn Isolation Forest over daily resource spend and dispatch webhook alerts.
3. **API & Dashboard (`backend/` → `frontend/`):** Expose metrics via FastAPI and visualize KPIs, Sankey spend flows, Waterfall variance, and anomalies in React.
