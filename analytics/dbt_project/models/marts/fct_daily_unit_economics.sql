{{
    config(
        materialized='table'
    )
}}

with daily_costs as (

    select
        billing_date,
        billing_month,
        billing_currency,
        cast(sum(allocated_effective_cost) as decimal(18, 6)) as total_cloud_spending,
        cast(sum(case when not is_unallocated and business_unit <> 'Unallocated' then allocated_effective_cost else 0 end) as decimal(18, 6)) as active_user_allocated_cost,
        case
            when sum(case when business_unit = 'Premium Users' then 1 else 0 end) > 0
                then cast(sum(case when business_unit = 'Premium Users' then allocated_effective_cost else 0 end) as decimal(18, 6))
            else cast(null as decimal(18, 6))
        end as premium_user_allocated_cost,
        cast(sum(case when business_unit = 'Core Platform & API' then allocated_effective_cost else 0 end) as decimal(18, 6)) as api_allocated_cost,
        cast(sum(case when business_unit = 'Commerce & Checkout' then allocated_effective_cost else 0 end) as decimal(18, 6)) as transaction_allocated_cost,
        cast(sum(case when business_unit = 'Data & Analytics' then allocated_effective_cost else 0 end) as decimal(18, 6)) as analytics_allocated_cost,
        cast(sum(case when is_unallocated or business_unit = 'Unallocated' then allocated_effective_cost else 0 end) as decimal(18, 6)) as unallocated_cloud_cost
    from {{ ref('fct_allocated_cloud_cost') }}
    group by
        billing_date,
        billing_month,
        billing_currency

),

daily_activity as (

    -- Pre-aggregate telemetry to daily grain before joining to avoid fan-out cost duplication
    select
        activity_date,
        cast(sum(case when activity_domain = 'users' then metric_value else 0 end) as bigint) as active_users,
        cast(sum(case when activity_domain = 'users' and activity_metric = 'premium_users' then metric_value else 0 end) as bigint) as premium_users,
        cast(sum(case when activity_domain = 'api_requests' then metric_value else 0 end) as bigint) as api_requests,
        cast(sum(case when activity_domain = 'transactions' then metric_value else 0 end) as bigint) as successful_transactions
    from {{ ref('stg_business_activity') }}
    group by activity_date

),

joined as (

    select
        md5(concat_ws('|', cast(c.billing_date as varchar), c.billing_currency)) as daily_unit_econ_id,
        c.billing_date,
        c.billing_month,
        c.billing_currency,
        c.total_cloud_spending,
        c.active_user_allocated_cost,
        c.premium_user_allocated_cost,
        c.api_allocated_cost,
        c.transaction_allocated_cost,
        c.analytics_allocated_cost,
        c.unallocated_cloud_cost,
        a.active_users,
        a.premium_users,
        a.api_requests,
        a.successful_transactions,
        cast(round(cast(c.active_user_allocated_cost as double) / nullif(a.active_users, 0), 6) as decimal(18, 6)) as cost_per_active_user,
        cast(round(cast(c.premium_user_allocated_cost as double) / nullif(a.premium_users, 0), 6) as decimal(18, 6)) as cost_per_premium_user,
        cast(round(cast(c.api_allocated_cost as double) / nullif(a.api_requests, 0), 6) as decimal(18, 6)) as cost_per_api_request,
        cast(round((cast(c.api_allocated_cost as double) * 1000.0) / nullif(a.api_requests, 0), 6) as decimal(18, 6)) as cost_per_1k_api_requests,
        cast(round(cast(c.transaction_allocated_cost as double) / nullif(a.successful_transactions, 0), 6) as decimal(18, 6)) as cost_per_transaction
    from daily_costs c
    left join daily_activity a
        on c.billing_date = a.activity_date

)

select * from joined
order by
    billing_date,
    billing_currency
