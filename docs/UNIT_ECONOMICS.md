# FinOpsFlow — Unit Economics & Business Activity Schema (Day 15)

## 1. What Unit Economics Means in FinOps

Raw cloud spend alone does not tell engineering or finance teams whether infrastructure is becoming more efficient or wasteful. For example, if daily cloud spend rises from `₹32,000` to `₹45,000`:
- If **active users doubled**, cost *per user* actually **fell** — healthy, scalable growth.
- If **active users stayed flat**, cost *per user* **spiked** — an efficiency regression or cost anomaly.

**FinOps Unit Economics** connects standardized cloud **EffectiveCost** (from FOCUS 1.0 billing data) to measurable **business demand drivers** (users, API requests, transactions) so teams track **cost efficiency** alongside raw expenditure.

---

## 2. Core Unit Economics Metrics

| Metric | Formula | FinOps Decision Value | Zero-Division / Currency Guard |
|---|---|---|---|
| **Cost per Active User (`CPAU`)** | `Total EffectiveCost / Active Users` | Measures overall platform infrastructure efficiency per active user | Return `NULL` if `Active Users = 0`; group strictly by `billing_currency` |
| **Cost per Premium User (`CPPU`)** | `Total (or Premium-Allocated) EffectiveCost / Active Premium Users` | Tracks infrastructure margin against paid-subscriber base | Return `NULL` if `Premium Users = 0`; distinguish shared vs. dedicated allocation |
| **Cost per API Request (`CPAR`)** | `EffectiveCost / Total API Requests` *(and `× 1,000` for Cost per 1k Requests)* | Pinpoints compute/serverless unit efficiency per API call | Return `NULL` if `Requests = 0`; attribute by `provider_name`/`service_name` where mapped |
| **Cost per Transaction (`CPT`)** | `EffectiveCost / Successful Transactions` | Direct Cloud COGS per revenue-generating business event | Exclude failed transactions from denominator (`successful_transactions > 0`) |

---

## 3. Mock Business Activity Datasets (`data/raw/telemetry/`)

Generated deterministically (`seed=42`) by [generate_sample_telemetry.py](../data-engine/generate_sample_telemetry.py) across **`2026-12-01` to `2026-12-14`** (`14` days matching the AWS & Azure billing window):

### 3.1 `data/raw/telemetry/users.csv` (`56` rows | `164,409` total user-days, `38,358` premium)
| Column | Type | Example | Description |
|---|---|---|---|
| `date` | `DATE` | `2026-12-01` | UTC activity date |
| `user_tier` | `VARCHAR` | `free`, `premium` | Subscription tier |
| `region` | `VARCHAR` | `ap-south-1`, `central-india` | User traffic region |
| `environment` | `VARCHAR` | `production` | Serving environment |
| `active_users` | `INTEGER` | `5392` | Daily active users in segment |
| `new_signups` | `INTEGER` | `253` | First-time signups that day |
| `returning_users` | `INTEGER` | `5139` | Returning active users |
| `avg_session_minutes` | `FLOAT` | `15.42` | Average session duration |

### 3.2 `data/raw/telemetry/api_requests.csv` (`56` rows | `20,398,075` total requests)
| Column | Type | Example | Description |
|---|---|---|---|
| `date` | `DATE` | `2026-12-01` | UTC activity date |
| `provider_name` | `VARCHAR` | `AWS`, `Azure` | Cloud provider serving the endpoint |
| `service_name` | `VARCHAR` | `AWSLambda`, `AmazonEC2`, `Azure App Service`, `Virtual Machines` | FOCUS `ServiceName` attribution |
| `endpoint` | `VARCHAR` | `/v1/orders` | API route |
| `environment` | `VARCHAR` | `production` | Serving environment |
| `request_count` | `INTEGER` | `510112` | Total requests handled |
| `error_count` | `INTEGER` | `2111` | HTTP 5xx / failed responses |
| `avg_latency_ms` | `FLOAT` | `64.15` | Mean response latency (ms) |

### 3.3 `data/raw/telemetry/transactions.csv` (`56` rows | `426,100` successful transactions)
| Column | Type | Example | Description |
|---|---|---|---|
| `date` | `DATE` | `2026-12-01` | UTC activity date |
| `transaction_type` | `VARCHAR` | `checkout`, `subscription_renewal`, `report_export` | Business event type |
| `user_tier` | `VARCHAR` | `free`, `premium` | Originating tier |
| `environment` | `VARCHAR` | `production`, `analytics` | Workload environment |
| `successful_transactions` | `INTEGER` | `14102` | Completed transactions (unit cost denominator) |
| `failed_transactions` | `INTEGER` | `312` | Failed attempts |
| `gross_transaction_value` | `FLOAT` | `5922840.00` | Transaction value in `currency` |
| `currency` | `VARCHAR` | `INR` | ISO 4217 currency code |

---

## 4. How Business Activity Relates to Cloud Billing Data

1. **Primary Join Grain (`activity_date = billing_date`):**
   - `fct_daily_cloud_cost` is aggregated per `(billing_date, provider_name, billing_currency)`.
   - Telemetry tables contain multiple segment rows per day (e.g., 4 user segments/day). **Never join raw segment rows directly to billing rows** without aggregating telemetry to daily totals first—otherwise costs fan out and get double-counted (`4×` inflation!).
2. **Two Attribution Modes:**
   - **Platform-Wide Unit Cost:** Aggregate `fct_daily_cloud_cost` to `(billing_date, billing_currency)` and divide by daily total `active_users`, `premium_users`, or `successful_transactions`.
   - **Provider / Service-Attributed Unit Cost:** Join `api_requests` on `(activity_date, provider_name, service_name)` against `fct_billing` aggregated to `(billing_date, provider_name, service_name, billing_currency)` to measure endpoint-level API unit cost.
3. **Why This Exposes the Dec 10 Compute Anomaly:**
   - On **Dec 09**: `31,358.77 INR` spend across `12,537` DAU → **`2.5013 INR/user`**, **`20.36 INR / 1k API requests`**, **`0.9765 INR/tx`**.
   - On **Dec 10**: Traffic stayed normal (`12,127` DAU, `1.55M` requests, `31,896` tx), while AWS EC2 spiked (`52,144.53 INR` total) → unit costs surged to **`4.2999 INR/user`** (+71.9%), **`33.55 INR / 1k requests`**, and **`1.6348 INR/tx`**.

---

## 5. Common Business Activity Schema (`v1.0`)

Defined in code at [activity_schema.py](../data-engine/standardization/schema/activity_schema.py) (`ACTIVITY_ARROW_SCHEMA`) so all telemetry domains share one standardized structure alongside FOCUS 1.0 billing data:

| Column | Arrow Type | Nullable | Description |
|---|---|---|---|
| `activity_date` | `date32` | No | UTC calendar date (`YYYY-MM-DD`); joins to `billing_date` |
| `activity_month` | `string` | No | Month key (`YYYY-MM`); joins to `billing_month` |
| `activity_domain` | `string` | No | `'users'`, `'api_requests'`, or `'transactions'` |
| `activity_metric` | `string` | No | Canonical metric (`'active_users'`, `'premium_users'`, `'api_requests'`, `'successful_transactions'`, etc.) |
| `metric_value` | `decimal128(18, 4)` | No | Non-negative activity count or monetary value |
| `metric_unit` | `string` | No | `'users'`, `'requests'`, `'transactions'`, or `'INR'` |
| `provider_name` | `string` | Yes | Optional `'AWS'` / `'Azure'` attribution; `NULL` if shared |
| `service_name` | `string` | Yes | Optional FOCUS `ServiceName` attribution; `NULL` if shared |
| `segment` | `string` | Yes | Segment detail (`user_tier`, `endpoint`, or `transaction_type`) |
| `environment` | `string` | No | `'production'`, `'analytics'`, or `'shared'` |
| `source_file` | `string` | No | Origin CSV file name for lineage |

---

## 6. dbt Unit Economics Models (Day 18)

Implemented inside [analytics/dbt_project/](../analytics/dbt_project/README.md) against `data/finops.duckdb`:

- **Sources (`models/sources.yml` → `finops_unit_economics`):**
  - `business_activity` (`data/standardized/allocated/business_activity.parquet`)
  - `allocated_focus` (`data/standardized/allocated/allocated_focus.parquet`)
- **Staging Views (`models/staging/`):**
  - `stg_business_activity.sql` (`168` rows) — deterministic `activity_record_id`, standardized dates/domains/metrics.
  - `stg_allocated_costs.sql` (`196` rows) — typed allocated FOCUS costs (`DECIMAL(18, 6)`), strategies, and Business Units.
- **Analytical Mart Tables (`models/marts/`):**
  - `fct_allocated_cloud_cost.sql` (`196` rows) — line-item allocated cost table linked via foreign keys to `fct_billing` and `dim_cloud_provider`.
  - `fct_business_unit_cost.sql` (`3` rows) — monthly Business-Unit cost rollup (`Data & Analytics 47.05%`, `Core Platform & API 37.54%`, `Commerce & Checkout 15.40%`).
  - `fct_daily_unit_economics.sql` (`14` rows) — daily unit economics pre-aggregating telemetry before joining to avoid fan-out.
  - `fct_monthly_unit_economics.sql` (`1` row) — monthly unit economics (`40.554382 INR/user`, `8.765686 INR / 1k API req`, `0.172154 INR/tx`; `cost_per_premium_user = NULL` until tier allocation is supplied).
- **Quality & Reconciliation (`258` passing dbt tests):**
  - Schema `unique`, `not_null`, `accepted_values`, and `relationships` tests plus `assert_allocated_cost_reconciliation.sql` and `assert_valid_unit_economics_values.sql`.
  - Verified `0` discrepancies between dbt DuckDB tables and Day 17 Python outputs (`0.000000` ratio difference across all `14` daily rows and monthly rollup).
