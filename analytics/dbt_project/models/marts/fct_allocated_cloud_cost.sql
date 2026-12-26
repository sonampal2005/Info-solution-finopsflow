{{
    config(
        materialized='table'
    )
}}

with allocated as (

    select * from {{ ref('stg_allocated_costs') }}

),

providers as (

    select
        provider_id,
        provider_name
    from {{ ref('dim_cloud_provider') }}

),

final as (

    select
        a.allocation_id,
        a.source_record_id,
        p.provider_id,
        a.billing_date,
        a.billing_month,
        a.provider_name,
        a.billing_account_id,
        a.service_name,
        a.service_category,
        a.resource_id,
        a.billing_currency,
        a.rule_id,
        a.business_unit,
        a.allocation_strategy,
        a.allocation_driver,
        a.allocation_weight,
        a.source_billed_cost,
        a.source_effective_cost,
        a.allocated_billed_cost,
        a.allocated_effective_cost,
        a.is_shared_cost,
        a.is_unallocated
    from allocated a
    inner join providers p
        on a.provider_name = p.provider_name

)

select * from final
order by
    billing_date,
    provider_name,
    business_unit,
    allocation_id
