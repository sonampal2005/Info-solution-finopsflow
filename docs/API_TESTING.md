# FinOpsFlow — FastAPI Analytics API & Swagger Testing Guide (Day 20)

## 1. Architecture Overview

The backend (`backend/`) connects **read-only** to `data/finops.duckdb` using the existing Week 1 `get_duckdb_connection(read_only=True)` context manager so API requests never create Windows file locks and stay strictly synchronized with the Day 14 & Day 18 dbt marts (`analytics.fct_*`).

- **Backend Entry Point:** [backend/main.py](../backend/main.py)
- **Analytics Router:** [backend/routers/analytics.py](../backend/routers/analytics.py)
- **DuckDB Repository:** [backend/db/duckdb_service.py](../backend/db/duckdb_service.py)
- **Frontend Client & Proxy:** [frontend/src/services/finopsApi.js](../frontend/src/services/finopsApi.js) & [frontend/vite.config.js](../frontend/vite.config.js)

---

## 2. Running FastAPI & React Together (Windows PowerShell)

1. **Terminal 1 — Start FastAPI backend:**
   ```powershell
   .\.venv\Scripts\Activate.ps1
   uvicorn backend.main:app --reload --port 8000
   ```
   - Swagger UI: `http://127.0.0.1:8000/docs`
   - ReDoc: `http://127.0.0.1:8000/redoc`
   - Health Check: `http://127.0.0.1:8000/api/health`

2. **Terminal 2 — Start React Vite frontend:**
   ```powershell
   cd frontend
   npm run dev
   ```
   - Open `http://localhost:5173/`. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`, switching the topbar badge to **`Live FastAPI + DuckDB`**.

---

## 3. Endpoints & Query Parameters

| Endpoint | Purpose | Query Parameters |
|---|---|---|
| `GET /api/health` | DuckDB connectivity & mart table count | None |
| `GET /api/cost/summary` | Currency-isolated total spend, Business Unit split, top services | `start_date`, `end_date`, `provider` (`AWS`/`Azure`), `currency` |
| `GET /api/cost/providers` | AWS vs. Azure comparison + resource drivers | `start_date`, `end_date`, `provider`, `currency` |
| `GET /api/cost/services` | Service, FOCUS `ServiceCategory`, and account spend | `start_date`, `end_date`, `provider`, `service_category`, `currency`, `limit` |
| `GET /api/cost/trends` | Daily or monthly AWS vs. Azure spend time series | `granularity` (`daily`/`monthly`), `start_date`, `end_date`, `provider`, `currency` |
| `GET /api/unit-economics` | Cost/Active User, Cost/API Request, Cost/Tx (daily, monthly & overall) | `granularity` (`daily`/`monthly`), `start_date`, `end_date`, `currency` |

---

## 4. Testing via Swagger UI & PowerShell

### Swagger UI Verification Steps
1. Open `http://127.0.0.1:8000/docs`.
2. Expand **`GET /api/cost/summary`** → click **Try it out** → test `start_date=2026-12-10`, `end_date=2026-12-10`, `provider=AWS` → verify `total_effective_cost = 41795.55`.
3. Expand **`GET /api/cost/trends`** → set `granularity=monthly` → verify `total_cost = 476250.39`.
4. Expand **`GET /api/unit-economics`** → click **Execute** → verify `cost_per_active_user = 40.554382`, `cost_per_1k_api_requests = 8.765686`, `cost_per_transaction = 0.172154`, and `cost_per_premium_user = null` (`premium_cost_status = "unavailable"`).
5. Test invalid filters in Swagger UI (`start_date=2026-12-14`, `end_date=2026-12-01` → `400 Bad Request`; `provider=GCP` → `422 Unprocessable Entity`).

### PowerShell API & Automated Pytest Commands
```powershell
# Automated FastAPI TestClient suite (all 5 endpoints + error handling)
pytest -v backend\tests\test_analytics_api.py

# Live endpoint checks (while uvicorn is running on port 8000)
Invoke-RestMethod "http://127.0.0.1:8000/api/cost/summary?start_date=2026-12-10&end_date=2026-12-10&provider=AWS" | ConvertTo-Json -Depth 5
Invoke-RestMethod "http://127.0.0.1:8000/api/unit-economics?granularity=monthly" | ConvertTo-Json -Depth 5
```
