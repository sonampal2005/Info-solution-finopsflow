{{
    config(
        materialized='table'
    )
}}

with daily_ue as (

    select * from {{ ref('fct_daily_unit_economics') }}

),

monthly_rollup as (

    -- Additive numerators and additive event counts are summed; daily DAU uses AVG DAU
    -- (never summing daily DAU into fake unique MAU, and never averaging daily cost ratios).
    select
        billing_month,
        billing_currency,
        count(*) as active_days,
        cast(sum(total_cloud_spending) as decimal(18, 6)) as total_cloud_spending,
        cast(sum(active_user_allocated_cost) as decimal(18, 6)) as active_user_allocated_cost,
        case
            when count(premium_user_allocated_cost) > 0
                then cast(sum(premium_user_allocated_cost) as decimal(18, 6))
            else cast(null as decimal(18, 6))
        end as premium_user_allocated_cost,
        cast(sum(api_allocated_cost) as decimal(18, 6)) as api_allocated_cost,
        cast(sum(transaction_allocated_cost) as decimal(18, 6)) as transaction_allocated_cost,
        cast(sum(analytics_allocated_cost) as decimal(18, 6)) as analytics_allocated_cost,
        cast(sum(unallocated_cloud_cost) as decimal(18, 6)) as unallocated_cloud_cost,
        round(avg(active_users), 2) as avg_daily_active_users,
        round(avg(premium_users), 2) as avg_daily_premium_users,
        cast(sum(active_users) as bigint) as total_active_user_days,
        cast(sum(api_requests) as bigint) as api_requests,
        cast(sum(successful_transactions) as bigint) as successful_transactions
    from daily_ue
    group by
        billing_month,
        billing_currency

),

final as (

    select
        md5(concat_ws('|', billing_month, billing_currency)) as monthly_unit_econ_id,
        billing_month,
        billing_currency,
        active_days,
        total_cloud_spending,
        active_user_allocated_cost,
        premium_user_allocated_cost,
        api_allocated_cost,
        transaction_allocated_cost,
        analytics_allocated_cost,
        unallocated_cloud_cost,
        avg_daily_active_users,
        avg_daily_premium_users,
        total_active_user_days,
        api_requests,
        successful_transactions,
        cast(round(cast(active_user_allocated_cost as double) / nullif(avg_daily_active_users, 0), 6) as decimal(18, 6)) as cost_per_active_user,
        cast(round(cast(premium_user_allocated_cost as double) / nullif(avg_daily_premium_users, 0), 6) as decimal(18, 6)) as cost_per_premium_user,
        cast(round(cast(api_allocated_cost as double) / nullif(api_requests, 0), 6) as decimal(18, 6)) as cost_per_api_request,
        cast(round((cast(api_allocated_cost as double) * 1000.0) / nullif(api_requests, 0), 6) as decimal(18, 6)) as cost_per_1k_api_requests,
        cast(round(cast(transaction_allocated_cost as double) / nullif(successful_transactions, 0), 6) as decimal(18, 6)) as cost_per_transaction
    from monthly_rollup

)

select * from final
order by
    billing_month,
    billing_currency
