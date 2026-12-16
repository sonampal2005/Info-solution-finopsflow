# FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine

FinOpsFlow is a cloud financial intelligence platform that ingests multi-cloud billing exports (AWS CUR, Azure Billing), validates and cleans financial records into compressed Parquet storage, analyzes spend in **DuckDB** (and **ClickHouse** at scale), standardizes schemas with **FOCUS 1.0**, models **Unit Economics** with **dbt**, detects anomalies with **Isolation Forest**, and presents insights in a **React** dashboard.

---

## Week 1 Status (Completed)

- **Days 1–2:** Virtual environment, core dependencies, clean 28-day structure, synthetic AWS (`84` rows) & Azure (`70` rows) datasets, Pandas EDA, and schema documentation ([docs/BILLING_DATASETS.md](docs/BILLING_DATASETS.md)).
- **Day 3 (`data-engine/ingestion/`):** CSV & PyArrow Parquet readers, format detection, chunked CSV / Arrow `RecordBatch` streaming, and 8-field `IngestionSummary`.
- **Day 4 (`data-engine/validation/`):** Provider-aware schema, null (`reject`/`review`/`handle`), cost (distinguishing credits from unusual negatives), and UTC date validation with row quarantine.
- **Day 5 (`data-engine/processing/`):** String/null cleaning, duplicate auditing (preserving legitimate repeated usage), strict Arrow dtype normalization, and Snappy Parquet output in `data/processed/`.
- **Day 6 (`data-engine/database/`):** Context-managed DuckDB (`data/finops.duckdb`), Parquet table loader, currency-aware analytical SQL, `EXPLAIN ANALYZE` profiling, and timed query executor.
- **Day 7 (`data-engine/pipeline.py`, `benchmark_week1.py`):** Centralized end-to-end pipeline, negative/quarantine tests, and 100k / 10M-row benchmarks.

---

## Project Folder Structure

```text
Infotect-finopsflow/
├── analytics/          # Planned (Week 2+): dbt SQL models & Unit Economics
├── backend/            # Planned (Week 3+): FastAPI server & REST endpoints
├── data/
│   ├── raw/            # Untouched raw cloud billing CSVs & telemetry
│   ├── processed/      # Cleaned Snappy Parquet files + quarantine CSVs
│   ├── standardized/   # Planned (Week 2): FOCUS 1.0 standardized Parquet
│   └── samples/        # Minimal Day 0 sample CSVs
├── data-engine/        # Week 1 pipeline: ingestion, validation, processing, database
├── docs/               # ARCHITECTURE.md & BILLING_DATASETS.md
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

## Recorded Week 1 Verification & Benchmark Metrics

Observed in `.venv` (`Python 3.12.10`, `DuckDB 2.0.1`, `PyArrow 26.0.1`):

- **Sample Billing Totals (`INR`, Dec 1–14, 2026):**
  - **AWS:** `84` rows → `332,891.73 INR` (`10,224` bytes Snappy Parquet; Dec 10 `i-0f9e8d7c6b5a43210` spike ratio `2.92x`)
  - **Azure:** `70` rows → `143,358.66 INR` (`9,151` bytes Snappy Parquet)
  - **Combined:** `154` rows → `476,250.39 INR` (`69.9%` AWS / `30.1%` Azure)
- **100,000-Row End-to-End CSV Pipeline:**
  - `13.84 MB` CSV → `1.75 MB` Snappy Parquet (**`7.92x` compression**)
  - Total end-to-end runtime: **`6,947.91 ms`** | Peak Python RAM: **`26.37 MB`** | DuckDB summary query: **`13.29 ms`**
- **10,000,000-Row DuckDB Monthly Aggregation:**
  - `26.21 MB` Snappy Parquet | Monthly `SUM(UnblendedCost)` `GROUP BY`: **`526.57 ms`** (**`< 1 second` target achieved**)

For full pipeline design details, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
