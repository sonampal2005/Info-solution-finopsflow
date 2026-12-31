# FinOpsFlow — Isolation Forest Spend Anomaly Detection Guide

## 1. Model Overview

`ml-engine/anomaly_detection/` trains an unsupervised **Scikit-learn `IsolationForest`** wrapped in a `Pipeline` with **`RobustScaler`** to detect abnormal daily cloud spend across AWS and Azure resources:

- **`RobustScaler` (fitted strictly on `train_spend_features.parquet`):** Centers and scales features using median and interquartile range (IQR), preventing multi-service spend scale differences or future test observations from distorting decision boundaries.
- **`IsolationForest(n_estimators=200, contamination=0.02, random_state=42)`:** Builds random binary partition trees over the scaled feature space. Normal recurring cloud spend clusters around daily baselines and takes many splits to isolate (`decision_score >= 0`, label `1`), while sudden spikes sit in sparse feature regions and isolate near tree roots in very few splits (`decision_score < 0`, label `-1`).

---

## 2. Feature Selection & Contamination Rationale

- **Selected Model Features (`MODEL_FEATURE_COLUMNS`):**
  1. `DailyCost`: Absolute daily effective spend per `(provider_name, service_name, resource_id, billing_currency)`.
  2. `CostChangePercent`: Day-over-day relative spend velocity (`%` change from `PreviousDayCost`).
  3. `RollingZScore7D`: Standard deviations away from the strictly causal prior 7-day rolling mean.
  - *Why exclude raw `RollingAverage7D` / `RollingStd7D` from tree splits?* When an isolated spike occurs (e.g., Dec 10 EC2 surge), the spike enters the subsequent 7-day rolling window on Dec 11–14, inflating `RollingStd7D` even after daily cost returns to normal. Using `DailyCost`, `CostChangePercent`, and `RollingZScore7D` isolates the Dec 10 spike cleanly with zero post-spike carryover false positives.
- **Contamination (`0.02`):** Assumes a conservative ~2% anomaly prior on mostly clean historical cloud billing baselines (`2026-12-01` – `2026-12-09`). Sensitivity runs across `[0.01, 0.02, 0.03, 0.05]` are recorded in the evaluation report.

---

## 3. Data Leakage Controls & Outputs

1. **Strict Chronological Isolation:** `assert_chronological_no_leakage()` verifies `max(train_df.billing_date) < min(test_df.billing_date)` (`2026-12-09 < 2026-12-10`) before fitting both `RobustScaler` and `IsolationForest`.
2. **FOCUS Metadata Preservation:** Scoring retains `billing_date`, `provider_name`, `service_name`, `resource_id`, and `billing_currency` alongside `anomaly_label` (`1` / `-1`), `is_anomaly`, `decision_score`, `anomaly_score` (`-decision_score`), `raw_score_sample`, and `severity` (`normal`, `medium`, `high`, `critical`).
3. **Generated Artifacts (`data/standardized/ml/`):**
   - `models/isolation_forest_spend.joblib` — Persisted `SpendAnomalyDetector` bundle (`Pipeline`, feature schema, hyperparameters, train date range).
   - `anomaly_predictions.parquet` — Snappy Parquet with all `154` scored train + test rows (`dataset_split` tagged).
   - `anomaly_evaluation_report.json` — Split metrics, provider/service breakdowns, extreme-spike capture check, and contamination sensitivity results.

---

## 4. Verification Commands (PowerShell)

```powershell
# Train Isolation Forest on historical train split, persist joblib model, score & evaluate
.\.venv\Scripts\python.exe ml-engine\anomaly_detection\train_and_evaluate.py

# Run Isolation Forest unit and end-to-end tests
.\.venv\Scripts\pytest.exe -v ml-engine\tests\test_isolation_forest.py ml-engine\tests\test_data_preparation.py
```
