"""
FinOpsFlow: FastAPI DuckDB Analytics Repository.

Connects FastAPI read-only to `data/finops.duckdb` using the existing
context-managed `get_duckdb_connection` helper to avoid Windows file locks.
"""

from datetime import date
from pathlib import Path
from typing import Any

import duckdb

from backend.config import DEFAULT_DUCKDB_PATH
from database.duckdb_connection import (
    DuckDBConnectionError,
    get_duckdb_connection,
    verify_duckdb_connection,
)


class AnalyticsDatabaseError(RuntimeError):
    """Raised when DuckDB analytics tables are missing or unreachable."""


def _fetch_dicts(
    sql: str,
    params: list[Any] | None = None,
    db_path: Path = DEFAULT_DUCKDB_PATH,
) -> list[dict[str, Any]]:
    """Run a parameterized read-only SQL query and return list-of-dicts JSON records."""
    try:
        with get_duckdb_connection(db_path, read_only=True) as conn:
            cursor = conn.execute(sql, params or [])
            cols = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
    except FileNotFoundError as exc:
        raise AnalyticsDatabaseError(str(exc)) from exc
    except (DuckDBConnectionError, duckdb.Error) as exc:
        raise AnalyticsDatabaseError(f"DuckDB query failed: {exc}") from exc

    records: list[dict[str, Any]] = []
    for row in rows:
        item: dict[str, Any] = {}
        for col, val in zip(cols, row):
            if isinstance(val, date):
                item[col] = val.isoformat()
            elif hasattr(val, "__float__") and type(val).__name__ == "Decimal":
                item[col] = float(val)
            else:
                item[col] = val
        records.append(item)
    return records


def _build_billing_where(
    start_date: date | None,
    end_date: date | None,
    provider: str | None,
    currency: str | None,
    service_category: str | None = None,
) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if start_date is not None:
        clauses.append("billing_date >= ?")
        params.append(start_date)
    if end_date is not None:
        clauses.append("billing_date <= ?")
        params.append(end_date)
    if provider is not None:
        clauses.append("provider_name = ?")
        params.append(provider)
    if currency is not None:
        clauses.append("billing_currency = ?")
        params.append(currency)
    if service_category is not None:
        clauses.append("service_category = ?")
        params.append(service_category)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


def get_health_status(db_path: Path = DEFAULT_DUCKDB_PATH) -> dict[str, Any]:
    """Verify read-only DuckDB connectivity and list analytics mart table count."""
    try:
        info = verify_duckdb_connection(db_path, read_only=True)
        tables = _fetch_dicts(
            "SELECT COUNT(*) AS table_count FROM information_schema.tables WHERE table_schema = 'analytics'",
            db_path=db_path,
        )
        return {
            **info,
            "analytics_models_count": int(tables[0]["table_count"]) if tables else 0,
        }
    except (FileNotFoundError, DuckDBConnectionError, AnalyticsDatabaseError) as exc:
        raise AnalyticsDatabaseError(str(exc)) from exc


def fetch_cost_summary(
    start_date: date | None = None,
    end_date: date | None = None,
    provider: str | None = None,
    currency: str | None = None,
    db_path: Path = DEFAULT_DUCKDB_PATH,
) -> dict[str, Any]:
    """Fetch currency-isolated cloud spend summary, Business Unit split, and top services."""
    where_sql, params = _build_billing_where(start_date, end_date, provider, currency)

    currency_totals = _fetch_dicts(
        f"""
        SELECT
            billing_currency AS currency,
            COUNT(*) AS line_items,
            COUNT(DISTINCT billing_date) AS active_days,
            COUNT(DISTINCT provider_name) AS provider_count,
            COUNT(DISTINCT service_name) AS service_count,
            COUNT(DISTINCT billing_account_id) AS account_count,
            MIN(billing_date) AS min_date,
            MAX(billing_date) AS max_date,
            ROUND(SUM(billed_cost), 2) AS total_billed_cost,
            ROUND(SUM(effective_cost), 2) AS total_effective_cost
        FROM analytics.fct_billing
        {where_sql}
        GROUP BY billing_currency
        ORDER BY billing_currency
        """,
        params=params,
        db_path=db_path,
    )

    bu_breakdown = _fetch_dicts(
        f"""
        WITH scoped AS (
            SELECT
                business_unit,
                billing_currency AS currency,
                COUNT(*) AS allocated_rows,
                SUM(CASE WHEN NOT is_shared_cost AND NOT is_unallocated THEN allocated_effective_cost ELSE 0 END) AS direct_cost,
                SUM(CASE WHEN is_shared_cost AND NOT is_unallocated THEN allocated_effective_cost ELSE 0 END) AS shared_cost,
                SUM(allocated_effective_cost) AS total_cost
            FROM analytics.fct_allocated_cloud_cost
            {where_sql}
            GROUP BY business_unit, billing_currency
        )
        SELECT
            business_unit,
            currency,
            allocated_rows,
            ROUND(direct_cost, 2) AS direct_cost,
            ROUND(shared_cost, 2) AS shared_cost,
            ROUND(total_cost, 2) AS total_cost,
            ROUND(100.0 * total_cost / NULLIF(SUM(total_cost) OVER (PARTITION BY currency), 0), 2) AS share_pct
        FROM scoped
        ORDER BY currency, total_cost DESC
        """,
        params=params,
        db_path=db_path,
    )

    top_services = _fetch_dicts(
        f"""
        SELECT
            provider_name,
            service_name,
            service_category,
            billing_currency AS currency,
            COUNT(*) AS line_items,
            ROUND(SUM(effective_cost), 2) AS total_effective_cost
        FROM analytics.fct_billing
        {where_sql}
        GROUP BY provider_name, service_name, service_category, billing_currency
        ORDER BY total_effective_cost DESC
        LIMIT 6
        """,
        params=params,
        db_path=db_path,
    )

    return {
        "currency_totals": currency_totals,
        "business_unit_breakdown": bu_breakdown,
        "top_services": top_services,
    }


def fetch_provider_spending(
    start_date: date | None = None,
    end_date: date | None = None,
    provider: str | None = None,
    currency: str | None = None,
    db_path: Path = DEFAULT_DUCKDB_PATH,
) -> dict[str, Any]:
    """Fetch AWS vs Azure spending comparison and resource-level cost drivers."""
    where_sql, params = _build_billing_where(start_date, end_date, provider, currency)

    providers = _fetch_dicts(
        f"""
        WITH daily_prov AS (
            SELECT
                provider_name,
                billing_currency AS currency,
                billing_date,
                SUM(effective_cost) AS day_cost
            FROM analytics.fct_billing
            {where_sql}
            GROUP BY provider_name, billing_currency, billing_date
        ),
        agg AS (
            SELECT
                b.provider_name,
                MIN(b.publisher_name) AS publisher_name,
                b.billing_currency AS currency,
                COUNT(DISTINCT b.billing_account_id) AS accounts,
                COUNT(DISTINCT b.service_name) AS services,
                COUNT(*) AS line_items,
                ROUND(SUM(b.billed_cost), 2) AS total_billed_cost,
                ROUND(SUM(b.effective_cost), 2) AS total_effective_cost
            FROM analytics.fct_billing b
            {where_sql}
            GROUP BY b.provider_name, b.billing_currency
        ),
        day_stats AS (
            SELECT
                provider_name,
                currency,
                ROUND(AVG(day_cost), 2) AS avg_daily_cost,
                ROUND(MAX(day_cost), 2) AS peak_daily_cost
            FROM daily_prov
            GROUP BY provider_name, currency
        )
        SELECT
            a.provider_name,
            a.publisher_name,
            a.currency,
            a.accounts,
            a.services,
            a.line_items,
            a.total_billed_cost,
            a.total_effective_cost,
            d.avg_daily_cost,
            d.peak_daily_cost,
            ROUND(
                100.0 * a.total_effective_cost / NULLIF(
                    SUM(a.total_effective_cost) OVER (PARTITION BY a.currency), 0
                ),
                2
            ) AS share_of_currency_pct
        FROM agg a
        JOIN day_stats d
          ON a.provider_name = d.provider_name AND a.currency = d.currency
        ORDER BY a.currency, a.total_effective_cost DESC
        """,
        params=params + params,
        db_path=db_path,
    )

    resources = _fetch_dicts(
        f"""
        SELECT
            provider_name,
            service_name,
            resource_id,
            billing_currency AS currency,
            COUNT(*) AS line_items,
            ROUND(SUM(effective_cost), 2) AS total_effective_cost,
            ROUND(MAX(effective_cost), 2) AS peak_daily_cost
        FROM analytics.fct_billing
        {where_sql}
        GROUP BY provider_name, service_name, resource_id, billing_currency
        ORDER BY total_effective_cost DESC
        """,
        params=params,
        db_path=db_path,
    )

    return {"providers": providers, "resource_drivers": resources}


def fetch_service_spending(
    start_date: date | None = None,
    end_date: date | None = None,
    provider: str | None = None,
    service_category: str | None = None,
    currency: str | None = None,
    limit: int = 50,
    db_path: Path = DEFAULT_DUCKDB_PATH,
) -> dict[str, Any]:
    """Fetch service-wise, FOCUS ServiceCategory, and account-wise spending."""
    where_sql, params = _build_billing_where(
        start_date, end_date, provider, currency, service_category=service_category
    )

    services = _fetch_dicts(
        f"""
        WITH svc AS (
            SELECT
                provider_name,
                service_name,
                service_category,
                billing_currency AS currency,
                COUNT(*) AS line_items,
                ROUND(SUM(effective_cost), 2) AS total_effective_cost
            FROM analytics.fct_billing
            {where_sql}
            GROUP BY provider_name, service_name, service_category, billing_currency
        )
        SELECT
            provider_name,
            service_name,
            service_category,
            currency,
            line_items,
            total_effective_cost,
            ROUND(
                100.0 * total_effective_cost / NULLIF(
                    SUM(total_effective_cost) OVER (PARTITION BY provider_name, currency), 0
                ),
                2
            ) AS share_of_provider_pct
        FROM svc
        ORDER BY total_effective_cost DESC
        LIMIT ?
        """,
        params=params + [limit],
        db_path=db_path,
    )

    categories = _fetch_dicts(
        f"""
        SELECT
            service_category,
            billing_currency AS currency,
            COUNT(DISTINCT service_name) AS service_count,
            COUNT(*) AS line_items,
            ROUND(SUM(effective_cost), 2) AS total_effective_cost
        FROM analytics.fct_billing
        {where_sql}
        GROUP BY service_category, billing_currency
        ORDER BY total_effective_cost DESC
        """,
        params=params,
        db_path=db_path,
    )

    accounts = _fetch_dicts(
        f"""
        WITH acc AS (
            SELECT
                provider_name,
                billing_account_id,
                billing_currency AS currency,
                COUNT(DISTINCT service_name) AS service_count,
                COUNT(*) AS line_items,
                ROUND(SUM(effective_cost), 2) AS total_effective_cost
            FROM analytics.fct_billing
            {where_sql}
            GROUP BY provider_name, billing_account_id, billing_currency
        )
        SELECT
            provider_name,
            billing_account_id,
            currency,
            service_count,
            line_items,
            total_effective_cost,
            ROUND(
                100.0 * total_effective_cost / NULLIF(
                    SUM(total_effective_cost) OVER (PARTITION BY provider_name, currency), 0
                ),
                2
            ) AS share_of_provider_pct
        FROM acc
        ORDER BY total_effective_cost DESC
        """,
        params=params,
        db_path=db_path,
    )

    return {"services": services, "categories": categories, "accounts": accounts}


def fetch_cost_trends(
    granularity: str = "daily",
    start_date: date | None = None,
    end_date: date | None = None,
    provider: str | None = None,
    currency: str | None = None,
    db_path: Path = DEFAULT_DUCKDB_PATH,
) -> list[dict[str, Any]]:
    """Fetch daily or monthly AWS vs Azure spending trends."""
    where_sql, params = _build_billing_where(start_date, end_date, provider, currency)

    if granularity == "monthly":
        return _fetch_dicts(
            f"""
            SELECT
                billing_month AS period,
                billing_currency AS currency,
                COUNT(DISTINCT billing_date) AS active_days,
                ROUND(SUM(CASE WHEN provider_name = 'AWS' THEN effective_cost ELSE 0 END), 2) AS aws_cost,
                ROUND(SUM(CASE WHEN provider_name = 'Azure' THEN effective_cost ELSE 0 END), 2) AS azure_cost,
                ROUND(SUM(effective_cost), 2) AS total_cost
            FROM analytics.fct_billing
            {where_sql}
            GROUP BY billing_month, billing_currency
            ORDER BY billing_month, billing_currency
            """,
            params=params,
            db_path=db_path,
        )

    rows = _fetch_dicts(
        f"""
        SELECT
            billing_date AS period,
            billing_currency AS currency,
            ROUND(SUM(CASE WHEN provider_name = 'AWS' THEN effective_cost ELSE 0 END), 2) AS aws_cost,
            ROUND(SUM(CASE WHEN provider_name = 'Azure' THEN effective_cost ELSE 0 END), 2) AS azure_cost,
            ROUND(SUM(effective_cost), 2) AS total_cost
        FROM analytics.fct_billing
        {where_sql}
        GROUP BY billing_date, billing_currency
        ORDER BY billing_date, billing_currency
        """,
        params=params,
        db_path=db_path,
    )

    # Flag dynamic spike days (> 1.4x average daily cost in the returned window)
    if rows:
        avg_total = sum(r["total_cost"] for r in rows) / len(rows)
        for r in rows:
            r["is_anomaly"] = bool(avg_total > 0 and r["total_cost"] > avg_total * 1.4)
    return rows


def fetch_unit_economics(
    granularity: str = "daily",
    start_date: date | None = None,
    end_date: date | None = None,
    currency: str | None = None,
    db_path: Path = DEFAULT_DUCKDB_PATH,
) -> dict[str, Any]:
    """Fetch daily or monthly unit economics metrics plus filtered period summary."""
    clauses: list[str] = []
    params: list[Any] = []
    if start_date is not None:
        clauses.append("billing_date >= ?")
        params.append(start_date)
    if end_date is not None:
        clauses.append("billing_date <= ?")
        params.append(end_date)
    if currency is not None:
        clauses.append("billing_currency = ?")
        params.append(currency)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    daily = _fetch_dicts(
        f"""
        SELECT
            billing_date AS date,
            billing_month AS month,
            billing_currency AS currency,
            ROUND(total_cloud_spending, 2) AS total_cloud_spending,
            ROUND(active_user_allocated_cost, 2) AS active_user_allocated_cost,
            ROUND(api_allocated_cost, 2) AS api_allocated_cost,
            ROUND(transaction_allocated_cost, 2) AS transaction_allocated_cost,
            ROUND(analytics_allocated_cost, 2) AS analytics_allocated_cost,
            ROUND(unallocated_cloud_cost, 2) AS unallocated_cloud_cost,
            active_users,
            premium_users,
            api_requests,
            successful_transactions,
            CAST(cost_per_active_user AS DOUBLE) AS cost_per_active_user,
            CAST(cost_per_premium_user AS DOUBLE) AS cost_per_premium_user,
            CAST(cost_per_api_request AS DOUBLE) AS cost_per_api_request,
            CAST(cost_per_1k_api_requests AS DOUBLE) AS cost_per_1k_api_requests,
            CAST(cost_per_transaction AS DOUBLE) AS cost_per_transaction
        FROM analytics.fct_daily_unit_economics
        {where_sql}
        ORDER BY billing_date, billing_currency
        """,
        params=params,
        db_path=db_path,
    )

    monthly = _fetch_dicts(
        f"""
        WITH scoped AS (
            SELECT * FROM analytics.fct_daily_unit_economics {where_sql}
        ),
        agg AS (
            SELECT
                billing_month AS month,
                billing_currency AS currency,
                COUNT(*) AS active_days,
                ROUND(SUM(total_cloud_spending), 2) AS total_cloud_spending,
                ROUND(SUM(active_user_allocated_cost), 2) AS active_user_allocated_cost,
                ROUND(SUM(api_allocated_cost), 2) AS api_allocated_cost,
                ROUND(SUM(transaction_allocated_cost), 2) AS transaction_allocated_cost,
                ROUND(SUM(analytics_allocated_cost), 2) AS analytics_allocated_cost,
                ROUND(SUM(unallocated_cloud_cost), 2) AS unallocated_cloud_cost,
                ROUND(AVG(active_users), 2) AS avg_daily_active_users,
                ROUND(AVG(premium_users), 2) AS avg_daily_premium_users,
                SUM(api_requests) AS api_requests,
                SUM(successful_transactions) AS successful_transactions,
                CASE WHEN COUNT(premium_user_allocated_cost) > 0 THEN SUM(premium_user_allocated_cost) ELSE NULL END AS premium_cost
            FROM scoped
            GROUP BY billing_month, billing_currency
        )
        SELECT
            month,
            currency,
            active_days,
            total_cloud_spending,
            active_user_allocated_cost,
            api_allocated_cost,
            transaction_allocated_cost,
            analytics_allocated_cost,
            unallocated_cloud_cost,
            avg_daily_active_users,
            avg_daily_premium_users,
            api_requests,
            successful_transactions,
            ROUND(active_user_allocated_cost / NULLIF(avg_daily_active_users, 0), 6) AS cost_per_active_user,
            ROUND(premium_cost / NULLIF(avg_daily_premium_users, 0), 6) AS cost_per_premium_user,
            ROUND(api_allocated_cost / NULLIF(api_requests, 0), 6) AS cost_per_api_request,
            ROUND((api_allocated_cost * 1000.0) / NULLIF(api_requests, 0), 6) AS cost_per_1k_api_requests,
            ROUND(transaction_allocated_cost / NULLIF(successful_transactions, 0), 6) AS cost_per_transaction
        FROM agg
        ORDER BY month, currency
        """,
        params=params,
        db_path=db_path,
    )

    overall = _fetch_dicts(
        f"""
        WITH scoped AS (
            SELECT * FROM analytics.fct_daily_unit_economics {where_sql}
        ),
        agg AS (
            SELECT
                billing_currency AS currency,
                COUNT(*) AS active_days,
                ROUND(SUM(total_cloud_spending), 2) AS total_cloud_spending,
                ROUND(SUM(active_user_allocated_cost), 2) AS active_user_allocated_cost,
                ROUND(SUM(api_allocated_cost), 2) AS api_allocated_cost,
                ROUND(SUM(transaction_allocated_cost), 2) AS transaction_allocated_cost,
                ROUND(SUM(analytics_allocated_cost), 2) AS analytics_allocated_cost,
                ROUND(SUM(unallocated_cloud_cost), 2) AS unallocated_cloud_cost,
                ROUND(AVG(active_users), 2) AS avg_daily_active_users,
                ROUND(AVG(premium_users), 2) AS avg_daily_premium_users,
                SUM(api_requests) AS api_requests,
                SUM(successful_transactions) AS successful_transactions,
                CASE WHEN COUNT(premium_user_allocated_cost) > 0 THEN SUM(premium_user_allocated_cost) ELSE NULL END AS premium_cost
            FROM scoped
            GROUP BY billing_currency
        )
        SELECT
            currency,
            active_days,
            total_cloud_spending,
            active_user_allocated_cost,
            api_allocated_cost,
            transaction_allocated_cost,
            analytics_allocated_cost,
            unallocated_cloud_cost,
            avg_daily_active_users,
            avg_daily_premium_users,
            api_requests,
            successful_transactions,
            ROUND(active_user_allocated_cost / NULLIF(avg_daily_active_users, 0), 6) AS cost_per_active_user,
            ROUND(premium_cost / NULLIF(avg_daily_premium_users, 0), 6) AS cost_per_premium_user,
            ROUND(api_allocated_cost / NULLIF(api_requests, 0), 6) AS cost_per_api_request,
            ROUND((api_allocated_cost * 1000.0) / NULLIF(api_requests, 0), 6) AS cost_per_1k_api_requests,
            ROUND(transaction_allocated_cost / NULLIF(successful_transactions, 0), 6) AS cost_per_transaction
        FROM agg
        ORDER BY currency
        """,
        params=params,
        db_path=db_path,
    )

    return {
        "granularity": granularity,
        "overall": overall,
        "series": monthly if granularity == "monthly" else daily,
        "daily": daily,
        "monthly": monthly,
        "premium_cost_status": "unavailable",
        "premium_cost_note": "No dedicated 'Premium Users' allocation bucket in cost allocation output; not fabricated.",
    }
