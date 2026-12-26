{{
    config(
        materialized='table'
    )
}}

with allocated as (

    select * from {{ ref('fct_allocated_cloud_cost') }}

),

bu_monthly as (

    select
        billing_month,
        business_unit,
        billing_currency,
        count(*) as allocated_row_count,
        count(distinct source_record_id) as distinct_source_records,
        cast(sum(case when not is_shared_cost and not is_unallocated then allocated_effective_cost else 0 end) as decimal(18, 6)) as direct_effective_cost,
        cast(sum(case when is_shared_cost and not is_unallocated then allocated_effective_cost else 0 end) as decimal(18, 6)) as shared_effective_cost,
        cast(sum(case when is_unallocated then allocated_effective_cost else 0 end) as decimal(18, 6)) as unallocated_effective_cost,
        cast(sum(allocated_billed_cost) as decimal(18, 6)) as total_allocated_billed_cost,
        cast(sum(allocated_effective_cost) as decimal(18, 6)) as total_allocated_effective_cost
    from allocated
    group by
        billing_month,
        business_unit,
        billing_currency

),

final as (

    select
        md5(concat_ws('|', billing_month, business_unit, billing_currency)) as business_unit_cost_id,
        billing_month,
        business_unit,
        billing_currency,
        allocated_row_count,
        distinct_source_records,
        direct_effective_cost,
        shared_effective_cost,
        unallocated_effective_cost,
        total_allocated_billed_cost,
        total_allocated_effective_cost,
        round(
            100.0 * total_allocated_effective_cost / nullif(
                sum(total_allocated_effective_cost) over (
                    partition by billing_month, billing_currency
                ),
                0
            ),
            2
        ) as pct_of_monthly_currency_spend
    from bu_monthly

)

select * from final
order by
    billing_month,
    billing_currency,
    total_allocated_effective_cost desc
