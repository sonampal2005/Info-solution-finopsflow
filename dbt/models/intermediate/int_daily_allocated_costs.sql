-- DUMMY PLACEHOLDER intermediate model aggregating daily spend by provider and service category.

SELECT
    BillingDate,
    ProviderName,
    ServiceCategory,
    SUM(EffectiveCost) AS TotalCost
FROM {{ ref('stg_focus_billing') }}
GROUP BY
    BillingDate,
    ProviderName,
    ServiceCategory
