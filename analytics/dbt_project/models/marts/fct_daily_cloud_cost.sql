{{
    config(
        materialized='table'
    )
}}

with staged as (

    select * from {{ ref('stg_focus_billing') }}

),

daily_aggregated as (

    select
        billing_date,
        billing_month,
        provider_name,
        billing_currency,
        count(*) as line_item_count,
        count(distinct service_name) as distinct_service_count,
        count(distinct case when resource_id <> 'Unallocated' then resource_id end) as distinct_resource_count,
        cast(sum(billed_cost) as decimal(18, 6)) as total_billed_cost,
        cast(sum(effective_cost) as decimal(18, 6)) as total_effective_cost
    from staged
    group by
        billing_date,
        billing_month,
        provider_name,
        billing_currency

),

final as (

    select
        md5(concat_ws('|', cast(billing_date as varchar), provider_name, billing_currency)) as daily_cost_id,
        billing_date,
        billing_month,
        provider_name,
        billing_currency,
        line_item_count,
        distinct_service_count,
        distinct_resource_count,
        total_billed_cost,
        total_effective_cost
    from daily_aggregated

)

select * from final
order by
    billing_date,
    provider_name,
    billing_currency
