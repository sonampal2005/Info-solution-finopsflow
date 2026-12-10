# FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine

> **Status:** Initial repository skeleton with placeholder (dummy) stubs. Modules will be replaced incrementally following the 4-week development roadmap.

## Overview

FinOpsFlow transforms raw multi-cloud billing datasets (AWS CUR, Azure Billing, GCP Billing) into standardized **FOCUS 1.0** financial records, stores them in a columnar **OLAP database (DuckDB / ClickHouse)**, models **Unit Economics** with **dbt**, detects spending anomalies using **Isolation Forest**, and visualizes insights in a financial analytics dashboard.

## Project Structure

```text
Infotect-finopsflow/
├── config/                  # App, database, and webhook configuration templates
├── data/
│   ├── raw/                 # Raw vendor billing & telemetry files (ignored in Git)
│   ├── standardized/        # FOCUS 1.0 standardized Parquet outputs
│   └── samples/             # Small dummy sample datasets for development
├── src/
│   ├── ingestion/           # Week 1: Raw CSV/Parquet readers & validation
│   ├── focus/               # Week 2: FOCUS 1.0 standardization engine
│   ├── warehouse/           # Week 1-2: DuckDB / ClickHouse loaders & queries
│   ├── unit_economics/      # Week 3: Cost allocation & DAU/API unit metrics
│   ├── anomaly_detection/   # Week 4: Scikit-learn Isolation Forest & webhooks
│   └── api/                 # FastAPI backend serving dashboard metrics
├── dbt/                     # SQL transformation models (staging, intermediate, marts)
├── dashboard/
│   ├── frontend/            # React dashboard (KPIs, Sankey, Waterfall, Anomalies)
│   └── superset/            # Optional Apache Superset configuration
├── scripts/                 # Benchmark & pipeline runner scripts
├── tests/                   # Unit & integration tests
└── docs/                    # Architecture, FOCUS mapping & methodology docs
```

## Planned Tech Stack

- **Data Engineering:** Python, Pandas, PyArrow (Apache Arrow), Parquet, FOCUS 1.0
- **OLAP Warehouse:** DuckDB (local dev) & ClickHouse (10M-row benchmark)
- **Transformations:** dbt (`dbt-core`, `dbt-duckdb`, `dbt-clickhouse`)
- **Machine Learning & Alerts:** Scikit-learn (Isolation Forest), Webhooks
- **API & Dashboard:** FastAPI, React (Sankey & Waterfall visualizations) / Apache Superset
