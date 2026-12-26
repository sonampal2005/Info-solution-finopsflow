{{
    config(
        materialized='view'
    )
}}

with source as (

    select * from {{ source('finops_unit_economics', 'business_activity') }}

),

standardized as (

    select
        md5(
            concat_ws(
                '|',
                cast(activity_date as varchar),
                lower(trim(cast(activity_domain as varchar))),
                lower(trim(cast(activity_metric as varchar))),
                coalesce(trim(cast(segment as varchar)), ''),
                coalesce(trim(cast(provider_name as varchar)), ''),
                coalesce(trim(cast(service_name as varchar)), ''),
                lower(trim(cast(environment as varchar)))
            )
        ) as activity_record_id,
        cast(activity_date as date) as activity_date,
        cast(activity_month as varchar) as activity_month,
        lower(trim(cast(activity_domain as varchar))) as activity_domain,
        lower(trim(cast(activity_metric as varchar))) as activity_metric,
        cast(metric_value as decimal(18, 4)) as metric_value,
        lower(trim(cast(metric_unit as varchar))) as metric_unit,
        nullif(trim(cast(provider_name as varchar)), '') as provider_name,
        nullif(trim(cast(service_name as varchar)), '') as service_name,
        nullif(trim(cast(segment as varchar)), '') as segment,
        lower(trim(cast(environment as varchar))) as environment,
        cast(source_file as varchar) as source_file
    from source

)

select * from standardized
