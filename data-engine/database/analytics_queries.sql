-- FinOpsFlow — Day 6: Currency-Aware DuckDB Financial Analytics Queries
-- Named query markers (`-- name: <query_name>`) allow Task 5's query_executor.py
-- to load and execute each query cleanly without duplicating SQL in Python.

-- name: total_spend_by_currency
WITH unified_spend AS (
    SELECT
        "lineItem/CurrencyCode" AS currency,
        "lineItem/UnblendedCost" AS cost
    FROM aws_billing
    UNION ALL
    SELECT
        "BillingCurrency" AS currency,
        "CostInBillingCurrency" AS cost
    FROM azure_billing
)
SELECT
    currency,
    COUNT(*) AS total_records,
    ROUND(SUM(cost), 2) AS total_cost
FROM unified_spend
GROUP BY currency
ORDER BY total_cost DESC;

-- name: provider_spend_summary
WITH provider_spend AS (
    SELECT
        'AWS' AS provider_name,
        "lineItem/CurrencyCode" AS currency,
        "lineItem/UnblendedCost" AS cost
    FROM aws_billing
    UNION ALL
    SELECT
        'Azure' AS provider_name,
        "BillingCurrency" AS currency,
        "CostInBillingCurrency" AS cost
    FROM azure_billing
)
SELECT
    provider_name,
    currency,
    COUNT(*) AS record_count,
    ROUND(SUM(cost), 2) AS total_cost
FROM provider_spend
GROUP BY provider_name, currency
ORDER BY total_cost DESC;

-- name: service_spend_summary
WITH service_spend AS (
    SELECT
        'AWS' AS provider_name,
        "ProductCode" AS service_name,
        "lineItem/CurrencyCode" AS currency,
        "lineItem/UnblendedCost" AS cost
    FROM aws_billing
    UNION ALL
    SELECT
        'Azure' AS provider_name,
        "MeterCategory" || ' (' || "ConsumedService" || ')' AS service_name,
        "BillingCurrency" AS currency,
        "CostInBillingCurrency" AS cost
    FROM azure_billing
)
SELECT
    provider_name,
    service_name,
    currency,
    COUNT(*) AS record_count,
    ROUND(SUM(cost), 2) AS total_cost
FROM service_spend
GROUP BY provider_name, service_name, currency
ORDER BY total_cost DESC;

-- name: daily_spend_trend
WITH daily_spend AS (
    SELECT
        CAST("lineItem/UsageStartDate" AT TIME ZONE 'UTC' AS DATE) AS billing_date,
        'AWS' AS provider_name,
        "lineItem/CurrencyCode" AS currency,
        "lineItem/UnblendedCost" AS cost
    FROM aws_billing
    UNION ALL
    SELECT
        CAST("Date" AT TIME ZONE 'UTC' AS DATE) AS billing_date,
        'Azure' AS provider_name,
        "BillingCurrency" AS currency,
        "CostInBillingCurrency" AS cost
    FROM azure_billing
)
SELECT
    billing_date,
    currency,
    ROUND(SUM(CASE WHEN provider_name = 'AWS' THEN cost ELSE 0 END), 2) AS aws_cost,
    ROUND(SUM(CASE WHEN provider_name = 'Azure' THEN cost ELSE 0 END), 2) AS azure_cost,
    ROUND(SUM(cost), 2) AS total_cost
FROM daily_spend
GROUP BY billing_date, currency
ORDER BY billing_date ASC, currency ASC;

-- name: monthly_spend_summary
WITH monthly_spend AS (
    SELECT
        STRFTIME(DATE_TRUNC('month', "lineItem/UsageStartDate" AT TIME ZONE 'UTC'), '%Y-%m') AS billing_month,
        'AWS' AS provider_name,
        "lineItem/CurrencyCode" AS currency,
        "lineItem/UnblendedCost" AS cost
    FROM aws_billing
    UNION ALL
    SELECT
        STRFTIME(DATE_TRUNC('month', "Date" AT TIME ZONE 'UTC'), '%Y-%m') AS billing_month,
        'Azure' AS provider_name,
        "BillingCurrency" AS currency,
        "CostInBillingCurrency" AS cost
    FROM azure_billing
)
SELECT
    billing_month,
    provider_name,
    currency,
    COUNT(*) AS record_count,
    ROUND(SUM(cost), 2) AS total_cost
FROM monthly_spend
GROUP BY billing_month, provider_name, currency
ORDER BY billing_month ASC, total_cost DESC;

-- name: service_category_breakdown
WITH categorized AS (
    SELECT
        'AWS' AS provider_name,
        CASE
            WHEN "ProductCode" IN ('AmazonEC2', 'AWSLambda') THEN 'Compute'
            WHEN "ProductCode" = 'AmazonRDS' THEN 'Database'
            WHEN "ProductCode" = 'AmazonS3' THEN 'Storage'
            WHEN "ProductCode" = 'AWSSupport' THEN 'Support'
            ELSE 'Other'
        END AS service_category,
        "ProductCode" AS raw_service,
        "lineItem/CurrencyCode" AS currency,
        "lineItem/UnblendedCost" AS cost
    FROM aws_billing
    UNION ALL
    SELECT
        'Azure' AS provider_name,
        CASE
            WHEN "MeterCategory" IN ('Virtual Machines', 'Azure App Service') THEN 'Compute'
            WHEN "MeterCategory" = 'SQL Database' THEN 'Database'
            WHEN "MeterCategory" = 'Storage' THEN 'Storage'
            WHEN "MeterCategory" = 'Bandwidth' THEN 'Networking'
            ELSE 'Other'
        END AS service_category,
        "MeterCategory" AS raw_service,
        "BillingCurrency" AS currency,
        "CostInBillingCurrency" AS cost
    FROM azure_billing
)
SELECT
    provider_name,
    service_category,
    currency,
    COUNT(*) AS record_count,
    ROUND(SUM(cost), 2) AS total_cost,
    ROUND(SUM(cost) * 100.0 / SUM(SUM(cost)) OVER (PARTITION BY provider_name, currency), 2) AS pct_of_provider_spend
FROM categorized
GROUP BY provider_name, service_category, currency
ORDER BY provider_name ASC, total_cost DESC;

-- name: top_cost_drivers
WITH resource_spend AS (
    SELECT
        'AWS' AS provider_name,
        "ProductCode" AS service_name,
        "lineItem/ResourceId" AS resource_id,
        "lineItem/CurrencyCode" AS currency,
        "lineItem/UnblendedCost" AS cost
    FROM aws_billing
    UNION ALL
    SELECT
        'Azure' AS provider_name,
        "MeterCategory" AS service_name,
        "ResourceId" AS resource_id,
        "BillingCurrency" AS currency,
        "CostInBillingCurrency" AS cost
    FROM azure_billing
)
SELECT
    provider_name,
    service_name,
    resource_id,
    currency,
    COUNT(*) AS record_count,
    ROUND(SUM(cost), 2) AS total_cost,
    ROUND(AVG(cost), 2) AS avg_daily_cost,
    ROUND(MAX(cost), 2) AS max_daily_cost
FROM resource_spend
GROUP BY provider_name, service_name, resource_id, currency
ORDER BY total_cost DESC
LIMIT 10;

-- name: dec10_spike_verification
WITH resource_daily AS (
    SELECT
        'AWS' AS provider_name,
        "ProductCode" AS service_name,
        "lineItem/ResourceId" AS resource_id,
        "lineItem/CurrencyCode" AS currency,
        CAST("lineItem/UsageStartDate" AT TIME ZONE 'UTC' AS DATE) AS billing_date,
        "lineItem/UnblendedCost" AS cost
    FROM aws_billing
    UNION ALL
    SELECT
        'Azure' AS provider_name,
        "MeterCategory" AS service_name,
        "ResourceId" AS resource_id,
        "BillingCurrency" AS currency,
        CAST("Date" AT TIME ZONE 'UTC' AS DATE) AS billing_date,
        "CostInBillingCurrency" AS cost
    FROM azure_billing
)
SELECT
    provider_name,
    service_name,
    resource_id,
    currency,
    ROUND(AVG(CASE WHEN billing_date <> DATE '2026-12-10' THEN cost END), 2) AS baseline_avg_cost,
    ROUND(SUM(CASE WHEN billing_date = DATE '2026-12-10' THEN cost ELSE 0 END), 2) AS dec10_cost,
    ROUND(
        SUM(CASE WHEN billing_date = DATE '2026-12-10' THEN cost ELSE 0 END)
        / NULLIF(AVG(CASE WHEN billing_date <> DATE '2026-12-10' THEN cost END), 0),
        2
    ) AS spike_ratio
FROM resource_daily
GROUP BY provider_name, service_name, resource_id, currency
ORDER BY spike_ratio DESC;

-- name: provider_currency_comparison
WITH combined AS (
    SELECT
        'AWS' AS provider_name,
        "lineItem/CurrencyCode" AS currency,
        "lineItem/UnblendedCost" AS cost
    FROM aws_billing
    UNION ALL
    SELECT
        'Azure' AS provider_name,
        "BillingCurrency" AS currency,
        "CostInBillingCurrency" AS cost
    FROM azure_billing
)
SELECT
    currency,
    ROUND(SUM(CASE WHEN provider_name = 'AWS' THEN cost ELSE 0 END), 2) AS aws_total_cost,
    ROUND(SUM(CASE WHEN provider_name = 'Azure' THEN cost ELSE 0 END), 2) AS azure_total_cost,
    ROUND(SUM(cost), 2) AS combined_same_currency_total,
    ROUND(SUM(CASE WHEN provider_name = 'AWS' THEN cost ELSE 0 END) * 100.0 / NULLIF(SUM(cost), 0), 2) AS aws_share_pct,
    ROUND(SUM(CASE WHEN provider_name = 'Azure' THEN cost ELSE 0 END) * 100.0 / NULLIF(SUM(cost), 0), 2) AS azure_share_pct
FROM combined
GROUP BY currency
ORDER BY combined_same_currency_total DESC;
