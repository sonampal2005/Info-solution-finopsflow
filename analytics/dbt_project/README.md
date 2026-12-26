# FinOpsFlow Analytics (`dbt-duckdb`)

This dbt project builds standardized FOCUS 1.0 staging views, Week 2 financial marts, and Week 3 Unit Economics analytical models inside the persistent DuckDB database at `../../data/finops.duckdb`.

## Project Structure

- `dbt_project.yml` — Project config (`staging` materialized as `view`; `marts` materialized as `table`).
- `profiles.yml` — `finopsflow` DuckDB profile pointing to `../../data/finops.duckdb` (`schema: analytics`) with `file_search_path: "../.."` so repo-root Parquet paths resolve cleanly.
- `models/sources.yml` — External Parquet sources:
  - `finops_focus`: `aws_focus`, `azure_focus`, `unified_focus`
  - `finops_unit_economics`: `business_activity`, `allocated_focus` (Day 15–16 outputs)
- `macros/focus_staging_projection.sql` — Shared projection macro enforcing snake_case naming, UTC calendar fields, `DECIMAL(18, 6)` precision, and permitted descriptor null fallbacks.
- `models/staging/` — `stg_aws_billing`, `stg_azure_billing`, `stg_focus_billing`, `stg_business_activity`, `stg_allocated_costs`, and `schema.yml`.
- `models/marts/` —
  - Core billing star schema: `dim_cloud_provider`, `dim_service`, `fct_billing`, `fct_daily_cloud_cost`, `fct_monthly_cloud_cost`, `fct_provider_spend`, `fct_service_spend`, `fct_service_category_spend`, `fct_account_spend`
  - Day 18 Unit Economics & Cost Allocation marts: `fct_allocated_cloud_cost`, `fct_business_unit_cost`, `fct_daily_unit_economics`, `fct_monthly_unit_economics`
- `tests/` — Singular financial reconciliation & validation tests:
  - `assert_mart_financial_reconciliation.sql`
  - `assert_provider_shares_sum_100.sql`
  - `assert_allocated_cost_reconciliation.sql`
  - `assert_valid_unit_economics_values.sql`

## Commands (PowerShell from `analytics\dbt_project`)

```powershell
dbt debug --profiles-dir .
dbt source freshness --profiles-dir .
dbt run --profiles-dir .
dbt test --profiles-dir .
dbt docs generate --profiles-dir .
```
