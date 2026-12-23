# FinOpsFlow Analytics (`dbt-duckdb`)

This dbt project builds standardized FOCUS 1.0 staging views and financial analytics marts on top of the Week 2 unified Parquet outputs inside the persistent DuckDB database at `../../data/finops.duckdb`.

## Project Structure

- `dbt_project.yml` — Project config (`staging` materialized as `view`; `marts` materialized as `table`).
- `profiles.yml` — `finopsflow` DuckDB profile pointing to `../../data/finops.duckdb` (`schema: analytics`) with `file_search_path: "../.."` so repo-root Parquet paths resolve cleanly.
- `models/sources.yml` — External Parquet source definitions (`finops_focus.aws_focus`, `azure_focus`, `unified_focus`) with `ChargePeriodStart` freshness checks.
- `macros/focus_staging_projection.sql` — Shared projection macro enforcing snake_case naming, UTC calendar fields, `DECIMAL(18, 6)` precision, and permitted descriptor null fallbacks.
- `models/staging/` — `stg_aws_billing`, `stg_azure_billing`, `stg_focus_billing`, and `schema.yml` (`78` staging data tests).
- `models/marts/` — Star schema dimensions (`dim_cloud_provider`, `dim_service`), line-item fact (`fct_billing`), and spend marts (`fct_daily_cloud_cost`, `fct_monthly_cloud_cost`, `fct_provider_spend`, `fct_service_spend`, `fct_service_category_spend`, `fct_account_spend`) with `schema.yml` (`105` mart tests including foreign-key relationships).
- `tests/` — Singular financial reconciliation tests (`assert_mart_financial_reconciliation.sql`, `assert_provider_shares_sum_100.sql`).

## Commands (PowerShell from `analytics\dbt_project`)

```powershell
dbt debug --profiles-dir .
dbt source freshness --profiles-dir .
dbt run --profiles-dir .
dbt test --profiles-dir .
dbt docs generate --profiles-dir .
```
