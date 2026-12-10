# FinOpsFlow Architecture & Methodology (Placeholder)

> This document summarizes the target architecture and will be expanded as each week's module is built.

## Pipeline Overview

1. **Ingestion (`src/ingestion`):** Read raw AWS CUR, Azure, and GCP billing files and output intermediate Parquet files while preserving raw inputs in `data/raw/`.
2. **FOCUS 1.0 Standardization (`src/focus`):** Map provider-specific fields (e.g., `lineItem/UnblendedCost` -> `EffectiveCost`) into a unified FOCUS schema saved in `data/standardized/`.
3. **OLAP Warehouse (`src/warehouse`):** Load standardized Parquet datasets into DuckDB / ClickHouse (target benchmark: aggregate `SUM(EffectiveCost)` by `BillingMonth` across 10M rows in < 1s in ClickHouse).
4. **dbt Modeling (`dbt/`):** Build staging, intermediate, and mart SQL models for daily/monthly cost, provider/service comparisons, and unit economics.
5. **Unit Economics (`src/unit_economics` & `dbt/models/marts`):** Allocate shared compute/database costs across Daily Active Users (DAU), premium users, and API requests.
6. **Anomaly Detection (`src/anomaly_detection`):** Run Scikit-learn Isolation Forest over daily resource cost features and dispatch webhook alerts.
7. **Dashboard (`dashboard/frontend` / `dashboard/superset`):** Visualize spend distribution (Sankey), period variance (Waterfall), unit economics, and anomalies.
