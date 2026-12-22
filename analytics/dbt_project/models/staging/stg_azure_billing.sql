{{
    config(
        materialized='view'
    )
}}

with source as (

    select * from {{ source('finops_focus', 'azure_focus') }}

),

standardized as (

    select
        {{ focus_staging_projection() }}
    from source

)

select * from standardized
