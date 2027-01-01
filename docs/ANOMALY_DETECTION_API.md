# FinOpsFlow — Spend Anomaly Persistence, REST API & Webhook Alerting Guide

## 1. DuckDB Anomaly Table (`main.cost_anomalies`)

Detected Isolation Forest spend anomalies are persisted in `data/finops.duckdb` inside `main.cost_anomalies` using deterministic SHA-256 primary keys (`anomaly_id` derived from `billing_date | provider_name | service_name | resource_id | billing_currency`) and DuckDB `ON CONFLICT (anomaly_id) DO UPDATE`.

**Stored columns include:**
- **Identity & Context:** `anomaly_id`, `billing_date`, `provider_name`, `service_name`, `resource_id`, `billing_currency`, `dataset_split`
- **Spend & Features:** `actual_cost` (`DECIMAL(18, 6)`), `previous_day_cost`, `rolling_avg_7d`, `cost_change_pct`, `rolling_zscore_7d`
- **Model Outputs:** `anomaly_label` (`-1`/`1`), `is_anomaly`, `decision_score`, `anomaly_score`, `raw_score_sample`, `severity` (`critical`, `high`, `medium`)
- **Alert & Delivery Audit:** `alert_triggered`, `alert_reason`, `webhook_notified`, `webhook_status`, `detected_at`

Re-running detection updates existing scores without creating duplicate anomaly rows or re-sending already-notified alerts (unless `force_notify=true`).

---

## 2. Alert Policy & Signed Webhook Configuration

Alert thresholds and webhook credentials are read strictly from environment variables (see [.env.example](../.env.example); never hardcode secrets):

| Variable | Default | Purpose |
|---|---|---|
| `FINOPS_WEBHOOK_URL` | *(empty)* | Target HTTP webhook endpoint (skipped cleanly if unset) |
| `FINOPS_WEBHOOK_SECRET` | *(empty)* | HMAC-SHA256 signing secret sent via `X-FinOpsFlow-Signature: sha256=...` |
| `FINOPS_WEBHOOK_TIMEOUT_SECONDS` | `5.0` | HTTP client timeout for webhook POST |
| `FINOPS_ALERT_MIN_SCORE` | `0.03` | Minimum positive `anomaly_score` to raise an alert |
| `FINOPS_ALERT_MIN_DAILY_COST` | `5000.0` | Minimum `actual_cost` threshold to avoid noisy alerts on small spend drops |
| `FINOPS_ALERT_SEVERITIES` | `critical,high` | Qualifying model severity levels |

Network failures, timeouts, and non-2xx responses are recorded in `webhook_status` (`failed: ...`) and returned in the API response without crashing detection.

---

## 3. FastAPI Anomaly Endpoints

- **`POST /api/anomalies/detect`** — Loads `data/standardized/ml/models/isolation_forest_spend.joblib` (or retrains chronologically if `retrain=true`), scores DuckDB billing records, upserts anomalies into `main.cost_anomalies`, evaluates alert rules, and dispatches webhooks.
- **`GET /api/anomalies`** — Queries stored anomalies with optional filters: `start_date`, `end_date`, `provider` (`AWS`/`Azure`), `service_name`, `severity`, `currency`, `alert_only`, `limit`, `offset`.
- **`GET /api/anomalies/summary`** — Returns currency-isolated totals, alert/webhook counts, provider breakdown, severity breakdown, and top affected services.

---

## 4. Verification Commands (PowerShell)

```powershell
# Run anomaly API, deduplication, alert, and webhook tests + existing analytics API tests
.\.venv\Scripts\pytest.exe -v backend\tests\test_anomalies_api.py backend\tests\test_analytics_api.py

# Trigger anomaly detection against DuckDB via FastAPI (or start uvicorn and test via Swagger UI / PowerShell)
uvicorn backend.main:app --reload --port 8000
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/api/anomalies/detect" -ContentType "application/json" -Body '{"retrain":false,"notify":true}' | ConvertTo-Json -Depth 5
Invoke-RestMethod "http://127.0.0.1:8000/api/anomalies" | ConvertTo-Json -Depth 5
Invoke-RestMethod "http://127.0.0.1:8000/api/anomalies/summary" | ConvertTo-Json -Depth 5
```
