-- Singular test: verifies provider percentage shares sum to 100% (within rounding tolerance).

with share_checks as (
    select
        'fct_provider_spend' as model_name,
        billing_currency as scope_key,
        sum(pct_of_currency_spend) as total_pct
    from {{ ref('fct_provider_spend') }}
    group by billing_currency

    union all

    select
        'fct_monthly_cloud_cost',
        concat_ws('|', billing_month, billing_currency),
        sum(provider_share_pct)
    from {{ ref('fct_monthly_cloud_cost') }}
    group by billing_month, billing_currency

    union all

    select
        'fct_service_spend',
        concat_ws('|', provider_name, billing_currency),
        sum(pct_of_provider_spend)
    from {{ ref('fct_service_spend') }}
    group by provider_name, billing_currency

    union all

    select
        'fct_service_category_spend',
        concat_ws('|', provider_name, billing_currency),
        sum(pct_of_provider_spend)
    from {{ ref('fct_service_category_spend') }}
    group by provider_name, billing_currency

    union all

    select
        'fct_account_spend',
        concat_ws('|', provider_name, billing_currency),
        sum(pct_of_provider_spend)
    from {{ ref('fct_account_spend') }}
    group by provider_name, billing_currency
)

select *
from share_checks
where total_pct < 99.95 or total_pct > 100.05
