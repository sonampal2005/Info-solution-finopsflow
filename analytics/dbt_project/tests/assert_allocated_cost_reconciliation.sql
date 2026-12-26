-- Singular test: verifies Day 18 allocated cost & unit economics marts reconcile
-- identically to stg_focus_billing on total billed and effective costs per currency.

with baseline_currency as (
    select
        billing_currency,
        cast(sum(billed_cost) as decimal(18, 6)) as expected_billed,
        cast(sum(effective_cost) as decimal(18, 6)) as expected_effective
    from {{ ref('stg_focus_billing') }}
    group by billing_currency
),

mart_currency_totals as (
    select
        'fct_allocated_cloud_cost' as model_name,
        billing_currency,
        cast(sum(allocated_billed_cost) as decimal(18, 6)) as actual_billed,
        cast(sum(allocated_effective_cost) as decimal(18, 6)) as actual_effective
    from {{ ref('fct_allocated_cloud_cost') }}
    group by billing_currency

    union all

    select
        'fct_business_unit_cost',
        billing_currency,
        cast(sum(total_allocated_billed_cost) as decimal(18, 6)),
        cast(sum(total_allocated_effective_cost) as decimal(18, 6))
    from {{ ref('fct_business_unit_cost') }}
    group by billing_currency

    union all

    select
        'fct_daily_unit_economics',
        billing_currency,
        cast(null as decimal(18, 6)),
        cast(sum(total_cloud_spending) as decimal(18, 6))
    from {{ ref('fct_daily_unit_economics') }}
    group by billing_currency

    union all

    select
        'fct_monthly_unit_economics',
        billing_currency,
        cast(null as decimal(18, 6)),
        cast(sum(total_cloud_spending) as decimal(18, 6))
    from {{ ref('fct_monthly_unit_economics') }}
    group by billing_currency
)

select
    m.model_name,
    m.billing_currency,
    b.expected_billed,
    m.actual_billed,
    b.expected_effective,
    m.actual_effective
from mart_currency_totals m
full outer join baseline_currency b
    on m.billing_currency = b.billing_currency
where
    m.actual_effective is distinct from b.expected_effective
    or (m.actual_billed is not null and m.actual_billed is distinct from b.expected_billed)
