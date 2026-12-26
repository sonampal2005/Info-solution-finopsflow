{{
    config(
        materialized='view'
    )
}}

with source as (

    select * from {{ source('finops_unit_economics', 'allocated_focus') }}

),

standardized as (

    select
        cast(allocation_id as varchar) as allocation_id,
        cast(source_record_id as varchar) as source_record_id,
        cast(billing_date as date) as billing_date,
        cast(billing_month as varchar) as billing_month,
        cast(provider_name as varchar) as provider_name,
        cast(billing_account_id as varchar) as billing_account_id,
        cast(service_name as varchar) as service_name,
        cast(service_category as varchar) as service_category,
        coalesce(nullif(trim(cast(resource_id as varchar)), ''), 'Unallocated') as resource_id,
        upper(trim(cast(billing_currency as varchar))) as billing_currency,
        cast(rule_id as varchar) as rule_id,
        trim(cast(business_unit as varchar)) as business_unit,
        lower(trim(cast(allocation_strategy as varchar))) as allocation_strategy,
        cast(allocation_driver as varchar) as allocation_driver,
        cast(allocation_weight as double) as allocation_weight,
        cast(source_billed_cost as decimal(18, 6)) as source_billed_cost,
        cast(source_effective_cost as decimal(18, 6)) as source_effective_cost,
        cast(allocated_billed_cost as decimal(18, 6)) as allocated_billed_cost,
        cast(allocated_effective_cost as decimal(18, 6)) as allocated_effective_cost,
        cast(is_shared_cost as boolean) as is_shared_cost,
        cast(is_unallocated as boolean) as is_unallocated
    from source

)

select * from standardized
