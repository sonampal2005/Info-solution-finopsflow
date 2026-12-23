{{
    config(
        materialized='table'
    )
}}

with staged as (

    select * from {{ ref('stg_focus_billing') }}

),

providers as (

    select
        provider_id,
        provider_name
    from {{ ref('dim_cloud_provider') }}

),

services as (

    select
        service_id,
        provider_name,
        service_name,
        service_category
    from {{ ref('dim_service') }}

),

final as (

    select
        s.source_record_id,
        s.source_file,
        p.provider_id,
        svc.service_id,
        s.provider_name,
        s.publisher_name,
        s.billing_account_id,
        s.billing_account_name,
        s.billing_period_start,
        s.billing_period_end,
        s.charge_period_start,
        s.charge_period_end,
        s.billing_date,
        s.billing_month,
        s.charge_category,
        s.charge_description,
        s.service_name,
        s.service_category,
        s.resource_id,
        s.resource_type,
        s.billing_currency,
        s.pricing_currency,
        s.billed_cost,
        s.effective_cost,
        s.list_cost,
        s.contracted_cost,
        s.pricing_quantity,
        s.pricing_unit,
        s.consumed_quantity,
        s.consumed_unit
    from staged s
    inner join providers p
        on s.provider_name = p.provider_name
    inner join services svc
        on s.provider_name = svc.provider_name
        and s.service_name = svc.service_name
        and s.service_category = svc.service_category

)

select * from final
order by
    billing_date,
    provider_name,
    source_record_id
