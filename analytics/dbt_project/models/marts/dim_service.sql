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

    select distinct
        md5(concat_ws('|', s.provider_name, s.service_name, s.service_category)) as service_id,
        p.provider_id,
        s.provider_name,
        s.service_name,
        s.service_category
    from staged s
    inner join providers p
        on s.provider_name = p.provider_name

)

select * from services
order by
    provider_name,
    service_category,
    service_name
