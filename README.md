# FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine

FinOpsFlow is a cloud financial intelligence platform that ingests multi-cloud billing exports (AWS CUR, Azure Billing), validates and cleans financial records into compressed Parquet storage, analyzes spend in **DuckDB** (and **ClickHouse** at scale), standardizes schemas with **FOCUS 1.0**, models **Unit Economics** with **dbt**, detects anomalies with **Isolation Forest**, and presents insights in a **React** dashboard.

---

## Week 1 & Week 2 Status (Completed)

### Week 1 — Ingestion, Validation, Processing & DuckDB OLAP (Days 1–7)

- **Days 1–2:** Virtual environment, core dependencies, clean 28-day structure, synthetic AWS (`84` rows) & Azure (`70` rows) datasets, Pandas EDA, and schema documentation ([docs/BILLING_DATASETS.md](docs/BILLING_DATASETS.md)).
- **Day 3 (`data-engine/ingestion/`):** CSV & PyArrow Parquet readers, format detection, chunked CSV / Arrow `RecordBatch` streaming, and 8-field `IngestionSummary`.
- **Day 4 (`data-engine/validation/`):** Provider-aware schema, null (`reject`/`review`/`handle`), cost (distinguishing credits from unusual negatives), and UTC date validation with row quarantine.
- **Day 5 (`data-engine/processing/`):** String/null cleaning, duplicate auditing (preserving legitimate repeated usage), strict Arrow dtype normalization, and Snappy Parquet output in `data/processed/`.
- **Day 6 (`data-engine/database/`):** Context-managed DuckDB (`data/finops.duckdb`), Parquet table loader, currency-aware analytical SQL, `EXPLAIN ANALYZE` profiling, and timed query executor.
- **Day 7 (`data-engine/pipeline.py`, `benchmark_week1.py`):** Centralized end-to-end pipeline, negative/quarantine tests, and 100k / 10M-row benchmarks.

### Week 2 — FOCUS 1.0 Standardization & dbt Financial Analytics (Days 8–14)

- **Days 8–9 (`docs/focus/`, `data-engine/standardization/schema/`, `validation/`):** FOCUS 1.0 documentation, canonical 24-column Arrow schema (`decimal128(18, 6)` costs, UTC timestamps), and schema validator.
- **Days 10–12 (`data-engine/standardization/providers/`, `standardization_service.py`):** Provider-specific AWS & Azure FOCUS mappers, auto-detection, unmapped-field auditing, and unified multi-cloud Parquet output (`data/standardized/unified/unified_focus.parquet`).
- **Days 13–14 (`analytics/dbt_project/`):** `dbt-core` (`1.12.8`) + `dbt-duckdb` (`1.12.0`) integration on `data/finops.duckdb`, Parquet external sources, 3 FOCUS staging views, 9 dimensional & spend mart tables (`dim_*`, `fct_*`), `185` passing schema/relationship/reconciliation tests, and generated dbt docs.

See [docs/focus/week2_integration_report.md](docs/focus/week2_integration_report.md) for the full Week 2 report.

---

## Project Folder Structure

```text
Infotect-finopsflow/
├── analytics/
│   └── dbt_project/    # Week 2: dbt-duckdb sources, staging views, marts & tests
├── backend/            # Planned (Week 3+): FastAPI server & REST endpoints
├── data/
│   ├── raw/            # Untouched raw cloud billing CSVs & telemetry
│   ├── processed/      # Cleaned Snappy Parquet files + quarantine CSVs
│   ├── standardized/   # Week 2: FOCUS 1.0 Parquet (aws/, azure/, unified/)
│   └── samples/        # Minimal Day 0 sample CSVs
├── data-engine/        # Week 1 pipeline & Week 2 FOCUS standardization engine
├── docs/               # ARCHITECTURE.md, BILLING_DATASETS.md & docs/focus/
├── frontend/           # Planned (Week 3+): React financial analytics dashboard
├── ml-engine/          # Planned (Week 4): Isolation Forest anomaly detection
├── .gitignore
├── README.md
└── requirements.txt
```

---

## Setup Instructions (Windows + VS Code PowerShell)

1. **Create and activate the virtual environment:**
   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   *(If PowerShell blocks script execution, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`)*

2. **Install Week 1 dependencies:**
   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

---

## Running the Week 1 Pipeline & Benchmarks (PowerShell)

1. **Generate sample AWS & Azure raw CSVs (if not already present):**
   ```powershell
   python data-engine\generate_sample_billing.py
   ```

2. **Run the centralized end-to-end pipeline (both AWS + Azure):**
   ```powershell
   python data-engine\pipeline.py
   ```

3. **Run for a single provider:**
   ```powershell
   python data-engine\pipeline.py --files data/raw/aws_billing.csv
   python data-engine\pipeline.py --files data/raw/azure_billing.csv
   ```

4. **Run automated error-handling tests & 100k / 10M-row benchmarks:**
   ```powershell
   python data-engine\benchmark_week1.py
   ```

---

## Running the Week 2 Pipeline (FOCUS Standardization & dbt Analytics)

1. **Standardize processed AWS & Azure Parquet files into unified FOCUS 1.0 Parquet:**
   ```powershell
   python data-engine\standardization\standardization_service.py
   ```

2. **Run dbt staging & financial mart models, tests, and documentation:**
   ```powershell
   cd analytics\dbt_project
   dbt source freshness --profiles-dir .
   dbt run --profiles-dir .
   dbt test --profiles-dir .
   dbt docs generate --profiles-dir .
   cd ..\..
   ```

---

## Recorded Week 1 & Week 2 Verification Metrics

Observed in `.venv` (`Python 3.12.10`, `DuckDB 2.0.1`, `PyArrow 26.0.1`, `dbt-core 1.12.8`, `dbt-duckdb 1.12.0`):

- **Sample Billing Totals (`INR`, Dec 1–14, 2026):**
  - **AWS:** `84` rows → `332,891.73 INR` (`10,224` bytes Snappy Parquet; Dec 10 `i-0f9e8d7c6b5a43210` spike ratio `2.92x`)
  - **Azure:** `70` rows → `143,358.66 INR` (`9,151` bytes Snappy Parquet)
  - **Combined:** `154` rows → `476,250.39 INR` (`69.9%` AWS / `30.1%` Azure)
- **Week 2 FOCUS & dbt Analytics:**
  - `data/standardized/unified/unified_focus.parquet`: `154` rows × `26` columns (`decimal128(18, 6)` precision, UTC timestamps)
  - dbt build: `3` staging views + `9` mart tables (`12` models total, `PASS=12 WARN=0 ERROR=0`)
  - dbt data quality suite: **`185` passing tests** (`unique`, `not_null`, `accepted_values`, foreign-key `relationships`, and exact financial reconciliation)
- **100,000-Row End-to-End CSV Pipeline:**
  - `13.84 MB` CSV → `1.75 MB` Snappy Parquet (**`7.92x` compression**)
  - Total end-to-end runtime: **`6,947.91 ms`** | Peak Python RAM: **`26.37 MB`** | DuckDB summary query: **`13.29 ms`**
- **10,000,000-Row DuckDB Monthly Aggregation:**
  - `26.21 MB` Snappy Parquet | Monthly `SUM(UnblendedCost)` `GROUP BY`: **`526.57 ms`** (**`< 1 second` target achieved**)

For full pipeline design details, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/focus/week2_integration_report.md](docs/focus/week2_integration_report.md).
