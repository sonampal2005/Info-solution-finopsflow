-- DUMMY PLACEHOLDER staging model over standardized FOCUS billing data.
-- Replace source() once standardized Parquet tables are loaded into DuckDB/ClickHouse.

SELECT
    'AWS' AS ProviderName,
    DATE '2026-12-01' AS BillingDate,
    'Compute' AS ServiceCategory,
    'AmazonEC2' AS ServiceName,
    5000.00 AS EffectiveCost
