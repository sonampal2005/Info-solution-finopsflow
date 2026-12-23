-- Singular test: verifies every mart model reconciles exactly with stg_focus_billing
-- on record counts, total billed_cost, and total effective_cost per provider & currency.

with baseline as (
    select
        provider_name,
        billing_currency,
        count(*) as expected_rows,
        cast(sum(billed_cost) as decimal(18, 6)) as expected_billed,
        cast(sum(effective_cost) as decimal(18, 6)) as expected_effective
    from {{ ref('stg_focus_billing') }}
    group by provider_name, billing_currency
),

mart_totals as (
    select 'fct_billing' as model_name, provider_name, billing_currency,
           count(*) as row_cnt,
           cast(sum(billed_cost) as decimal(18, 6)) as billed_sum,
           cast(sum(effective_cost) as decimal(18, 6)) as effective_sum
    from {{ ref('fct_billing') }}
    group by provider_name, billing_currency

    union all

    select 'fct_daily_cloud_cost', provider_name, billing_currency,
           sum(line_item_count),
           cast(sum(total_billed_cost) as decimal(18, 6)),
           cast(sum(total_effective_cost) as decimal(18, 6))
    from {{ ref('fct_daily_cloud_cost') }}
    group by provider_name, billing_currency

    union all

    select 'fct_monthly_cloud_cost', provider_name, billing_currency,
           sum(line_item_count),
           cast(sum(total_billed_cost) as decimal(18, 6)),
           cast(sum(total_effective_cost) as decimal(18, 6))
    from {{ ref('fct_monthly_cloud_cost') }}
    group by provider_name, billing_currency

    union all

    select 'fct_provider_spend', provider_name, billing_currency,
           sum(line_item_count),
           cast(sum(total_billed_cost) as decimal(18, 6)),
           cast(sum(total_effective_cost) as decimal(18, 6))
    from {{ ref('fct_provider_spend') }}
    group by provider_name, billing_currency

    union all

    select 'fct_service_spend', provider_name, billing_currency,
           sum(line_item_count),
           cast(sum(total_billed_cost) as decimal(18, 6)),
           cast(sum(total_effective_cost) as decimal(18, 6))
    from {{ ref('fct_service_spend') }}
    group by provider_name, billing_currency

    union all

    select 'fct_service_category_spend', provider_name, billing_currency,
           sum(line_item_count),
           cast(sum(total_billed_cost) as decimal(18, 6)),
           cast(sum(total_effective_cost) as decimal(18, 6))
    from {{ ref('fct_service_category_spend') }}
    group by provider_name, billing_currency

    union all

    select 'fct_account_spend', provider_name, billing_currency,
           sum(line_item_count),
           cast(sum(total_billed_cost) as decimal(18, 6)),
           cast(sum(total_effective_cost) as decimal(18, 6))
    from {{ ref('fct_account_spend') }}
    group by provider_name, billing_currency
)

select
    m.model_name,
    m.provider_name,
    m.billing_currency,
    b.expected_rows,
    m.row_cnt as actual_rows,
    b.expected_billed,
    m.billed_sum as actual_billed,
    b.expected_effective,
    m.effective_sum as actual_effective
from mart_totals m
full outer join baseline b
    on m.provider_name = b.provider_name
    and m.billing_currency = b.billing_currency
where
    m.row_cnt is distinct from b.expected_rows
    or m.billed_sum is distinct from b.expected_billed
    or m.effective_sum is distinct from b.expected_effective
