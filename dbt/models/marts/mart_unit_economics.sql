-- DUMMY PLACEHOLDER mart model for Unit Economics (Cost Per Active User).
-- Replace hard-coded telemetry CTE with real business activity table in Week 3.

WITH daily_costs AS (
    SELECT
        BillingDate,
        SUM(TotalCost) AS TotalCloudSpend
    FROM {{ ref('int_daily_allocated_costs') }}
    GROUP BY BillingDate
),
dummy_telemetry AS (
    SELECT
        DATE '2026-12-01' AS ActivityDate,
        1000 AS DailyActiveUsers
)

SELECT
    c.BillingDate,
    c.TotalCloudSpend,
    t.DailyActiveUsers,
    c.TotalCloudSpend / NULLIF(t.DailyActiveUsers, 0) AS CostPerActiveUser
FROM daily_costs c
LEFT JOIN dummy_telemetry t
    ON c.BillingDate = t.ActivityDate
