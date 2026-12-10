-- DUMMY PLACEHOLDER singular dbt test ensuring EffectiveCost is never negative in sample marts.

SELECT *
FROM {{ ref('mart_unit_economics') }}
WHERE TotalCloudSpend < 0
