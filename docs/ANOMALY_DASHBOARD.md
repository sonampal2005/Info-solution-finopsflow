# FinOpsFlow — React Anomaly Dashboard Guide

## 1. Overview

The **Anomaly Alerts** view (`frontend/src/pages/AnomalyDashboardPage.jsx`) connects directly to the FastAPI + DuckDB anomaly endpoints (`GET /api/anomalies`, `GET /api/anomalies/summary`, and `POST /api/anomalies/detect`) without falling back to synthetic/dummy anomaly data.

## 2. Dashboard Capabilities

- **Live Alert Notifications:**
  - Sidebar navigation (`Sidebar.jsx`) and topbar (`DashboardLayout.jsx`) display the active alert count badge from DuckDB (`alert_triggered = true`), linking directly to the Anomaly Alerts page.
  - Active alert callout banners display the provider, service, resource ID, expected vs. actual spend delta, severity badge (`critical` / `high` / `medium`), and webhook delivery status.
- **Resource-Wise Actual vs. Expected Spend Chart (`AnomalySpikeComparisonChart.jsx`):**
  - Grouped bar chart comparing each flagged resource's **Expected (7D Avg)** (`rolling_avg_7d`) against **Actual Spend** (`actual_cost`), paired with per-resource variance summary cards.
- **Anomaly History & Multi-Dimensional Filtering:**
  - Date range (`startDate`, `endDate`), quick window presets, cloud provider (`AWS` / `Azure` / `All`), severity (`critical` / `high` / `medium`), and **Actionable Alerts Only** toggle.
  - **Run Anomaly Scan** button calls `POST /api/anomalies/detect` to re-score DuckDB billing records and immediately refresh the UI.
- **Loading, Empty & Error States (`StateFeedback.jsx`):**
  - Displays skeleton loading cards while querying DuckDB, clear empty-state guidance when date/severity filters match zero anomalies, and structured error alerts (`400`/`422` filter validation or unreachable FastAPI backend) with retry/reset actions.

## 3. Verification Commands (PowerShell)

```powershell
# Run frontend unit tests and production Vite bundle check
cd frontend
npm test
npm run build

# Start FastAPI backend + React frontend locally
uvicorn backend.main:app --reload --port 8000
cd frontend; npm run dev
```
