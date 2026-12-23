{{
    config(
        materialized='table'
    )
}}

with daily_costs as (

    select * from {{ ref('fct_daily_cloud_cost') }}

),

monthly_aggregated as (

    select
        billing_month,
        provider_name,
        billing_currency,
        count(*) as active_billing_days,
        sum(line_item_count) as line_item_count,
        cast(sum(total_billed_cost) as decimal(18, 6)) as total_billed_cost,
        cast(sum(total_effective_cost) as decimal(18, 6)) as total_effective_cost,
        cast(avg(total_effective_cost) as decimal(18, 2)) as avg_daily_effective_cost,
        cast(max(total_effective_cost) as decimal(18, 6)) as peak_daily_effective_cost
    from daily_costs
    group by
        billing_month,
        provider_name,
        billing_currency

),

with_trends_and_shares as (

    select
        md5(concat_ws('|', billing_month, provider_name, billing_currency)) as monthly_cost_id,
        billing_month,
        provider_name,
        billing_currency,
        active_billing_days,
        line_item_count,
        total_billed_cost,
        total_effective_cost,
        avg_daily_effective_cost,
        peak_daily_effective_cost,
        cast(
            sum(total_effective_cost) over (
                partition by billing_month, billing_currency
            ) as decimal(18, 6)
        ) as monthly_currency_total_effective_cost,
        round(
            100.0 * total_effective_cost / nullif(
                sum(total_effective_cost) over (
                    partition by billing_month, billing_currency
                ),
                0
            ),
            2
        ) as provider_share_pct,
        lag(total_effective_cost) over (
            partition by provider_name, billing_currency
            order by billing_month
        ) as prev_month_effective_cost
    from monthly_aggregated

),

final as (

    select
        monthly_cost_id,
        billing_month,
        provider_name,
        billing_currency,
        active_billing_days,
        line_item_count,
        total_billed_cost,
        total_effective_cost,
        avg_daily_effective_cost,
        peak_daily_effective_cost,
        monthly_currency_total_effective_cost,
        provider_share_pct,
        prev_month_effective_cost,
        cast(total_effective_cost - prev_month_effective_cost as decimal(18, 6)) as mom_effective_cost_change,
        round(
            100.0 * (total_effective_cost - prev_month_effective_cost) / nullif(prev_month_effective_cost, 0),
            2
        ) as mom_pct_change
    from with_trends_and_shares

)

select * from final
order by
    billing_month,
    billing_currency,
    total_effective_cost desc
