{{
    config(
        materialized='table'
    )
}}

with billing as (

    select * from {{ ref('fct_billing') }}

),

provider_totals as (

    select
        provider_id,
        provider_name,
        billing_currency,
        count(*) as line_item_count,
        count(distinct billing_account_id) as distinct_account_count,
        count(distinct service_id) as distinct_service_count,
        count(distinct case when resource_id <> 'Unallocated' then resource_id end) as distinct_resource_count,
        cast(sum(billed_cost) as decimal(18, 6)) as total_billed_cost,
        cast(sum(effective_cost) as decimal(18, 6)) as total_effective_cost
    from billing
    group by
        provider_id,
        provider_name,
        billing_currency

),

final as (

    select
        md5(concat_ws('|', provider_name, billing_currency)) as provider_spend_id,
        provider_id,
        provider_name,
        billing_currency,
        line_item_count,
        distinct_account_count,
        distinct_service_count,
        distinct_resource_count,
        total_billed_cost,
        total_effective_cost,
        round(
            100.0 * total_effective_cost / nullif(
                sum(total_effective_cost) over (partition by billing_currency),
                0
            ),
            2
        ) as pct_of_currency_spend
    from provider_totals

)

select * from final
order by
    billing_currency,
    total_effective_cost desc
