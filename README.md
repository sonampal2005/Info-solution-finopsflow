# FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine

FinOpsFlow is a cloud financial intelligence platform that transforms raw multi-cloud billing records (AWS CUR, Azure Billing, GCP Billing) into standardized **FOCUS 1.0** datasets, processes millions of records in **DuckDB / ClickHouse**, models **Unit Economics** with **dbt**, detects spending anomalies using **Isolation Forest**, and presents insights in a **React** dashboard.

---

## Project Objectives

1. Ingest and validate raw AWS and Azure cloud billing datasets.
2. Standardize multi-cloud billing records using **FOCUS 1.0**.
3. Store and analyze billing data in **DuckDB** (and **ClickHouse** for large-scale benchmarks).
4. Transform financial and business activity data using **dbt**.
5. Calculate **Unit Economics** (e.g., Cost per Active User, Cost per API Request).
6. Detect unexpected cost spikes using **Scikit-learn Isolation Forest**.
7. Deliver interactive financial visualizations (Sankey, Waterfall, Trends, Anomalies) via **React** and **FastAPI**.

---

## Technology Stack

- **Data Processing:** Python 3.12, Pandas, NumPy, Apache Arrow (`pyarrow`), CSV, Parquet
- **Standardization:** FOCUS 1.0
- **OLAP Database:** DuckDB (initial), ClickHouse (performance testing)
- **Transformations:** dbt
- **Backend API:** FastAPI, Uvicorn, Pydantic, `python-multipart`, `python-dotenv`
- **Machine Learning:** Scikit-learn (Isolation Forest)
- **Frontend:** React (Sankey & Waterfall charts)

---

## Project Folder Structure

```text
Infotect-finopsflow/
├── backend/            # FastAPI backend server, routes, schemas, and query layer
├── data-engine/        # Billing ingestion, validation, Parquet conversion, FOCUS 1.0 engine
├── analytics/          # DuckDB/ClickHouse schemas, dbt SQL models, Unit Economics
├── ml-engine/          # Isolation Forest anomaly detection & alert triggers
├── frontend/           # React financial analytics dashboard
├── data/
│   ├── raw/            # Untouched raw cloud billing (aws, azure, gcp) & telemetry
│   ├── processed/      # Intermediate cleaned/validated Parquet files
│   ├── standardized/   # Final FOCUS 1.0 standardized Parquet datasets
│   └── samples/        # Small sample CSVs for local development & testing
├── docs/               # Architecture, FOCUS mappings, setup & allocation docs
├── requirements.txt    # Python dependencies
├── README.md
└── .gitignore
```

---

## Setup Instructions (Windows + VS Code PowerShell)

1. **Create a Python virtual environment** (first time only):
   ```powershell
   py -3.12 -m venv .venv
   ```

2. **Activate the virtual environment:**
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
   *(If PowerShell blocks execution, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`)*

3. **Verify Python & pip inside `(.venv)`:**
   ```powershell
   python --version
   pip --version
   ```

4. **Install Day 1 dependencies:**
   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

For system design and pipeline details, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
