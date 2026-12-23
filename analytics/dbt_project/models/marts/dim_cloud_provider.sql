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
        md5(provider_name) as provider_id,
        provider_name,
        string_agg(distinct publisher_name, ', ' order by publisher_name) as primary_publishers,
        count(distinct billing_account_id) as billing_account_count,
        count(distinct service_name) as distinct_service_count,
        string_agg(distinct billing_currency, ', ' order by billing_currency) as billing_currencies,
        min(billing_date) as first_billing_date,
        max(billing_date) as last_billing_date
    from staged
    group by provider_name

)

select * from providers
order by provider_name
