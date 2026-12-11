# FinOpsFlow Architecture & Methodology

> This document outlines the FinOpsFlow system architecture and will be expanded incrementally as each module is built across the 28-day roadmap.

## High-Level Data Flow

```text
Cloud Billing Sources (AWS CUR / Azure / GCP) + Telemetry (DAU / API Calls)
        │
        ▼
  data/raw/                  (Untouched source files)
        │
        ▼
  data-engine/               (Ingestion, validation, Parquet -> data/processed/)
        │
        ▼
  data-engine/               (FOCUS 1.0 standardization -> data/standardized/)
        │
        ▼
  analytics/                 (DuckDB / ClickHouse OLAP + dbt SQL + Unit Economics)
        │
        ├────────────────────────────┐
        ▼                            ▼
  ml-engine/                   backend/
  (Isolation Forest            (FastAPI REST endpoints)
   + webhook alerts)                 │
        │                            ▼
        └────────────────────► frontend/
                               (React Dashboard: KPIs, Sankey, Waterfall, Anomalies)
```

## Pipeline Layers

1. **Ingestion (`data-engine/` → `data/processed/`):** Read raw AWS CUR, Azure, and GCP billing files plus business telemetry from `data/raw/`, validate schemas, and save intermediate Parquet files while keeping raw sources untouched.
2. **FOCUS 1.0 Standardization (`data-engine/` → `data/standardized/`):** Map vendor-specific fields (e.g., AWS `lineItem/UnblendedCost` → `EffectiveCost`) into the standardized FOCUS 1.0 schema stored as Parquet.
3. **OLAP Warehouse & dbt Transformations (`analytics/`):** Load standardized Parquet datasets into DuckDB (and ClickHouse for the 10M-row `< 1s` monthly aggregation benchmark) and build staging, intermediate, and mart SQL models.
4. **Unit Economics (`analytics/`):** Join standardized cloud spend with Daily Active Users (DAU) and API request telemetry using a documented cost-allocation methodology to compute Cost per Active User and Cost per API Request.
5. **Anomaly Detection (`ml-engine/`):** Run Scikit-learn Isolation Forest on daily resource cost patterns and trigger webhook alerts on unexpected spend spikes.
6. **API & Dashboard (`backend/` → `frontend/`):** Expose analytical metrics and anomaly records through FastAPI and visualize them in React (Executive Overview, Sankey spend flow, Waterfall variance, and Anomaly alerts).
