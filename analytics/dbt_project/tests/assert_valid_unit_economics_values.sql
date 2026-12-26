-- Singular test: ensures unit economics costs, drivers, and ratios are valid and non-negative.

select
    'fct_daily_unit_economics' as model_name,
    cast(billing_date as varchar) as period_label,
    billing_currency
from {{ ref('fct_daily_unit_economics') }}
where
    total_cloud_spending < 0
    or api_allocated_cost < 0
    or transaction_allocated_cost < 0
    or active_users < 0
    or api_requests < 0
    or successful_transactions < 0
    or cost_per_active_user < 0
    or cost_per_api_request < 0
    or cost_per_transaction < 0

union all

select
    'fct_monthly_unit_economics',
    billing_month,
    billing_currency
from {{ ref('fct_monthly_unit_economics') }}
where
    total_cloud_spending < 0
    or avg_daily_active_users < 0
    or api_requests < 0
    or successful_transactions < 0
    or cost_per_active_user < 0
    or cost_per_api_request < 0
    or cost_per_transaction < 0

union all

select
    'fct_allocated_cloud_cost',
    source_record_id,
    billing_currency
from {{ ref('fct_allocated_cloud_cost') }}
where allocated_effective_cost < 0
