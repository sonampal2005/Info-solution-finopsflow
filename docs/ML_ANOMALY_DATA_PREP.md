# FinOpsFlow — ML Spend Anomaly Data Preparation Guide

## 1. Anomaly Detection & Isolation Forest in Cloud FinOps

In cloud financial management, **spend anomaly detection** automatically identifies unexpected cost surges (such as runaway autoscaling, misconfigured EC2/VM instance sizes, or accidental data egress) before the end-of-month invoice arrives.

**Why Isolation Forest fits cloud billing:**
- **Unsupervised:** Production cloud billing rarely comes with labeled "normal" vs. "anomaly" rows ahead of time. Isolation Forest learns normal spending geometry from historical data without manual labels.
- **Isolates spikes fast:** Instead of computing expensive distance matrices, Isolation Forest builds random binary partition trees. Normal days require many splits to isolate because they cluster tightly around rolling baselines, whereas extreme cost spikes (e.g., `i-0f9e8d7c6b5a43210` jumping `2.92x` to `₹29,494.08` on Dec 10) sit far from normal points and get isolated near the root in **very few splits** (short path length → high anomaly score).
- **Handles multi-dimensional temporal features:** Combining raw daily spend with relative change (`CostChangePercent`) and historical context (`RollingAverage7D`, `RollingStd7D`, `RollingZScore7D`) helps the model separate genuine organic growth from sudden abnormal spikes.

*(Note: This module prepares the clean, leakage-free datasets only; model training happens in the next stage.)*

---

## 2. Historical Dataset & Data Cleaning Rules

- **Source (`ml-engine/data_prep/data_loader.py`):** Reuses `database.duckdb_connection.get_duckdb_connection(read_only=True)` on `data/finops.duckdb` (`analytics.fct_billing`, `154` rows across `11` distinct `(provider_name, service_name, resource_id, billing_currency)` time series over `2026-12-01` – `2026-12-14`) and also supports reading `data/standardized/unified/unified_focus.parquet` via `ingestion.parquet_reader`.
- **Cleaning (`ml-engine/data_prep/feature_engineer.py`):**
  - **Duplicates:** Drops exact duplicate `source_record_id` rows (or composite entity/date/cost keys).
  - **Missing Values:** Normalizes missing `resource_id` values to `'Unallocated'`.
  - **Invalid Costs & Dates:** Drops unparseable dates and `NaN` / `Inf` / unexpected negative non-credit costs (preserving legitimate `Credit` and `Adjustment` lines).
  - **Currency Consistency:** Uppercases and validates 3-letter ISO 4217 currency codes and includes `billing_currency` in the entity grouping key so unlike currencies never mix.

---

## 3. Causal Features & Data Leakage Prevention

Features are computed **independently per `(provider_name, service_name, resource_id, billing_currency)`** sorted chronologically:

| Feature | Definition | Leakage Guard |
|---|---|---|
| `DailyCost` | Daily summed `effective_cost` per entity & currency | Entity-isolated & currency-isolated |
| `PreviousDayCost` | `DailyCost(t - 1)` via `.shift(1)` | Strictly past day; causal cold-start on day 0 (`HasPriorHistory = 0`, never backfilled from future) |
| `RollingAverage7D` | Mean of `[t-7 .. t-1]` (`shift(1).rolling(7, min_periods=1).mean()`) | Excludes current day `t` so spikes do not mask their own baseline |
| `RollingStd7D` | Std dev of `[t-7 .. t-1]` (`shift(1).rolling(7, min_periods=2).std(ddof=0)`) | Excludes current day `t` and future days |
| `CostChangePercent` | `((DailyCost - PreviousDayCost) / PreviousDayCost) * 100` | Guarded against division by zero |
| `CostChangeAbs` | `DailyCost - PreviousDayCost` | Direct currency delta |
| `RollingZScore7D` | `(DailyCost - RollingAverage7D) / RollingStd7D` | Zero-guarded; highlights multi-sigma deviations |
| `DayOfWeek` / `IsWeekend` | Calendar weekday (`0–6`) and weekend flag (`0/1`) | Captures weekday vs. weekend traffic cadence |

---

## 4. Chronological Train / Test Split & Parquet Outputs

- **Split (`ml-engine/data_prep/dataset_splitter.py`):** Splits strictly by calendar `billing_date` (`train_ratio = 0.70` → cutoff `2026-12-09`) rather than random shuffling:
  - **Train (`2026-12-01` – `2026-12-09`):** `99` rows (`9` baseline days × `11` entities) saved to `data/standardized/ml/train_spend_features.parquet`.
  - **Test (`2026-12-10` – `2026-12-14`):** `55` rows (`5` evaluation days × `11` entities, containing the Dec 10 compute spike) saved to `data/standardized/ml/test_spend_features.parquet`.
  - **Full & Metadata:** `data/standardized/ml/features_full.parquet` (`154` rows) and `data/standardized/ml/dataset_metadata.json` written using `processing.parquet_writer.write_parquet_file(..., compression="snappy", verify=True)`.

---

## 5. Verification Commands (PowerShell)

```powershell
# Run ML data preparation (generates Parquet train/test splits without training a model)
python ml-engine\data_prep\prepare_datasets.py

# Run automated ML data preparation & zero-leakage tests
pytest -v ml-engine\tests\test_data_preparation.py
```
