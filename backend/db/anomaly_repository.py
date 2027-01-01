"""
FinOpsFlow: DuckDB Anomaly Storage & Query Repository (`main.cost_anomalies`).

Creates the anomaly table, persists Isolation Forest detections with
deterministic primary keys (`ON CONFLICT DO UPDATE`) to prevent duplicate records,
and serves filtered queries and aggregated anomaly summaries.
"""

from datetime import date, datetime, timezone
import hashlib
from pathlib import Path
from typing import Any

import duckdb

from backend.config import DEFAULT_DUCKDB_PATH
from backend.db.duckdb_service import AnalyticsDatabaseError
from database.duckdb_connection import DuckDBConnectionError, get_duckdb_connection


ANOMALIES_TABLE_FQN = "main.cost_anomalies"

CREATE_ANOMALIES_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {ANOMALIES_TABLE_FQN} (
    anomaly_id VARCHAR PRIMARY KEY,
    billing_date DATE NOT NULL,
    provider_name VARCHAR NOT NULL,
    service_name VARCHAR NOT NULL,
    resource_id VARCHAR NOT NULL,
    billing_currency VARCHAR NOT NULL,
    actual_cost DECIMAL(18, 6) NOT NULL,
    previous_day_cost DECIMAL(18, 6),
    rolling_avg_7d DECIMAL(18, 6),
    cost_change_pct DOUBLE,
    rolling_zscore_7d DOUBLE,
    anomaly_label INTEGER NOT NULL,
    is_anomaly BOOLEAN NOT NULL,
    decision_score DOUBLE NOT NULL,
    anomaly_score DOUBLE NOT NULL,
    raw_score_sample DOUBLE,
    severity VARCHAR NOT NULL,
    dataset_split VARCHAR,
    alert_triggered BOOLEAN NOT NULL DEFAULT FALSE,
    alert_reason VARCHAR,
    webhook_notified BOOLEAN NOT NULL DEFAULT FALSE,
    webhook_status VARCHAR,
    detected_at TIMESTAMP NOT NULL
)
"""


def build_anomaly_id(
    billing_date: str | date,
    provider_name: str,
    service_name: str,
    resource_id: str,
    billing_currency: str,
) -> str:
    """Create a deterministic unique ID per (date, provider, service, resource, currency)."""
    date_str = billing_date.isoformat() if isinstance(billing_date, date) else str(billing_date)
    raw_key = f"{date_str}|{provider_name}|{service_name}|{resource_id}|{billing_currency}"
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:24]


def _serialize_rows(cols: list[str], rows: list[tuple[Any, ...]]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for row in rows:
        item: dict[str, Any] = {}
        for col, val in zip(cols, row):
            if isinstance(val, datetime):
                item[col] = val.isoformat()
            elif isinstance(val, date):
                item[col] = val.isoformat()
            elif hasattr(val, "__float__") and type(val).__name__ == "Decimal":
                item[col] = float(val)
            else:
                item[col] = val
        records.append(item)
    return records


def _anomalies_table_exists(conn: duckdb.DuckDBPyConnection) -> bool:
    row = conn.execute(
        """
        SELECT COUNT(*)
        FROM information_schema.tables
        WHERE table_schema = 'main' AND table_name = 'cost_anomalies'
        """
    ).fetchone()
    return bool(row and row[0] > 0)


def ensure_anomalies_table(db_path: Path = DEFAULT_DUCKDB_PATH) -> None:
    """Ensure `main.cost_anomalies` exists in DuckDB."""
    try:
        with get_duckdb_connection(db_path, read_only=False) as conn:
            conn.execute(CREATE_ANOMALIES_TABLE_SQL)
    except (FileNotFoundError, DuckDBConnectionError, duckdb.Error) as exc:
        raise AnalyticsDatabaseError(f"Failed to initialize anomaly table: {exc}") from exc


def upsert_anomalies(
    records: list[dict[str, Any]],
    db_path: Path = DEFAULT_DUCKDB_PATH,
) -> dict[str, Any]:
    """
    Upsert detected anomalies into `main.cost_anomalies` without duplicates.

    Preserves existing `webhook_notified` and `webhook_status` flags if the same
    anomaly is re-scored on subsequent detection runs.
    """
    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    inserted_count = 0
    updated_count = 0

    try:
        with get_duckdb_connection(db_path, read_only=False) as conn:
            conn.execute(CREATE_ANOMALIES_TABLE_SQL)
            existing_rows = conn.execute(
                f"SELECT anomaly_id, webhook_notified FROM {ANOMALIES_TABLE_FQN}"
            ).fetchall()
            existing_map = {str(r[0]): bool(r[1]) for r in existing_rows}

            for rec in records:
                aid = rec["anomaly_id"]
                if aid in existing_map:
                    updated_count += 1
                else:
                    inserted_count += 1

                conn.execute(
                    f"""
                    INSERT INTO {ANOMALIES_TABLE_FQN} (
                        anomaly_id, billing_date, provider_name, service_name,
                        resource_id, billing_currency, actual_cost, previous_day_cost,
                        rolling_avg_7d, cost_change_pct, rolling_zscore_7d,
                        anomaly_label, is_anomaly, decision_score, anomaly_score,
                        raw_score_sample, severity, dataset_split,
                        alert_triggered, alert_reason, webhook_notified,
                        webhook_status, detected_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT (anomaly_id) DO UPDATE SET
                        actual_cost = excluded.actual_cost,
                        previous_day_cost = excluded.previous_day_cost,
                        rolling_avg_7d = excluded.rolling_avg_7d,
                        cost_change_pct = excluded.cost_change_pct,
                        rolling_zscore_7d = excluded.rolling_zscore_7d,
                        anomaly_label = excluded.anomaly_label,
                        is_anomaly = excluded.is_anomaly,
                        decision_score = excluded.decision_score,
                        anomaly_score = excluded.anomaly_score,
                        raw_score_sample = excluded.raw_score_sample,
                        severity = excluded.severity,
                        dataset_split = excluded.dataset_split,
                        alert_triggered = excluded.alert_triggered,
                        alert_reason = excluded.alert_reason,
                        detected_at = excluded.detected_at
                    """,
                    [
                        aid,
                        rec["billing_date"],
                        rec["provider_name"],
                        rec["service_name"],
                        rec["resource_id"],
                        rec["billing_currency"],
                        rec["actual_cost"],
                        rec.get("previous_day_cost"),
                        rec.get("rolling_avg_7d"),
                        rec.get("cost_change_pct"),
                        rec.get("rolling_zscore_7d"),
                        rec["anomaly_label"],
                        rec["is_anomaly"],
                        rec["decision_score"],
                        rec["anomaly_score"],
                        rec.get("raw_score_sample"),
                        rec["severity"],
                        rec.get("dataset_split"),
                        rec["alert_triggered"],
                        rec.get("alert_reason"),
                        False,
                        "pending" if rec["alert_triggered"] else "not_applicable",
                        now_utc,
                    ],
                )

            refreshed = conn.execute(
                f"SELECT anomaly_id, webhook_notified FROM {ANOMALIES_TABLE_FQN}"
            ).fetchall()
            notified_map = {str(r[0]): bool(r[1]) for r in refreshed}
    except (FileNotFoundError, DuckDBConnectionError, duckdb.Error) as exc:
        raise AnalyticsDatabaseError(f"Failed to persist anomalies to DuckDB: {exc}") from exc

    return {
        "inserted_count": inserted_count,
        "updated_count": updated_count,
        "notified_map": notified_map,
    }


def update_webhook_statuses(
    updates: list[tuple[str, bool, str]],
    db_path: Path = DEFAULT_DUCKDB_PATH,
) -> None:
    """Update `webhook_notified` and `webhook_status` for alerted anomaly IDs."""
    if not updates:
        return
    try:
        with get_duckdb_connection(db_path, read_only=False) as conn:
            for anomaly_id, notified, status_text in updates:
                conn.execute(
                    f"""
                    UPDATE {ANOMALIES_TABLE_FQN}
                    SET webhook_notified = ?, webhook_status = ?
                    WHERE anomaly_id = ?
                    """,
                    [notified, status_text, anomaly_id],
                )
    except (FileNotFoundError, DuckDBConnectionError, duckdb.Error) as exc:
        raise AnalyticsDatabaseError(f"Failed to update webhook status in DuckDB: {exc}") from exc


def _build_anomaly_where(
    start_date: date | None = None,
    end_date: date | None = None,
    provider: str | None = None,
    service_name: str | None = None,
    severity: str | None = None,
    currency: str | None = None,
    alert_only: bool = False,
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
    if service_name is not None:
        clauses.append("service_name = ?")
        params.append(service_name)
    if severity is not None:
        clauses.append("severity = ?")
        params.append(severity)
    if currency is not None:
        clauses.append("billing_currency = ?")
        params.append(currency)
    if alert_only:
        clauses.append("alert_triggered = TRUE")
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


def fetch_anomalies(
    start_date: date | None = None,
    end_date: date | None = None,
    provider: str | None = None,
    service_name: str | None = None,
    severity: str | None = None,
    currency: str | None = None,
    alert_only: bool = False,
    limit: int = 100,
    offset: int = 0,
    db_path: Path = DEFAULT_DUCKDB_PATH,
) -> dict[str, Any]:
    """Query detected anomalies from DuckDB `main.cost_anomalies`."""
    where_sql, params = _build_anomaly_where(
        start_date=start_date,
        end_date=end_date,
        provider=provider,
        service_name=service_name,
        severity=severity,
        currency=currency,
        alert_only=alert_only,
    )

    try:
        with get_duckdb_connection(db_path, read_only=True) as conn:
            if not _anomalies_table_exists(conn):
                return {"table_initialized": False, "total_count": 0, "anomalies": []}

            count_row = conn.execute(
                f"SELECT COUNT(*) FROM {ANOMALIES_TABLE_FQN} {where_sql}",
                params,
            ).fetchone()
            total_count = int(count_row[0]) if count_row else 0

            cursor = conn.execute(
                f"""
                SELECT
                    anomaly_id,
                    billing_date,
                    provider_name,
                    service_name,
                    resource_id,
                    billing_currency,
                    ROUND(CAST(actual_cost AS DOUBLE), 2) AS actual_cost,
                    ROUND(CAST(previous_day_cost AS DOUBLE), 2) AS previous_day_cost,
                    ROUND(CAST(rolling_avg_7d AS DOUBLE), 2) AS rolling_avg_7d,
                    cost_change_pct,
                    rolling_zscore_7d,
                    anomaly_label,
                    is_anomaly,
                    decision_score,
                    anomaly_score,
                    raw_score_sample,
                    severity,
                    dataset_split,
                    alert_triggered,
                    alert_reason,
                    webhook_notified,
                    webhook_status,
                    detected_at
                FROM {ANOMALIES_TABLE_FQN}
                {where_sql}
                ORDER BY anomaly_score DESC, billing_date DESC
                LIMIT ? OFFSET ?
                """,
                params + [limit, offset],
            )
            cols = [d[0] for d in cursor.description]
            anomalies = _serialize_rows(cols, cursor.fetchall())
    except FileNotFoundError as exc:
        raise AnalyticsDatabaseError(str(exc)) from exc
    except (DuckDBConnectionError, duckdb.Error) as exc:
        raise AnalyticsDatabaseError(f"Failed to query anomalies from DuckDB: {exc}") from exc

    return {
        "table_initialized": True,
        "total_count": total_count,
        "anomalies": anomalies,
    }


def fetch_anomaly_summary(
    start_date: date | None = None,
    end_date: date | None = None,
    provider: str | None = None,
    currency: str | None = None,
    db_path: Path = DEFAULT_DUCKDB_PATH,
) -> dict[str, Any]:
    """Fetch aggregated anomaly counts, costs, provider breakdown, and severity counts."""
    where_sql, params = _build_anomaly_where(
        start_date=start_date,
        end_date=end_date,
        provider=provider,
        currency=currency,
    )

    try:
        with get_duckdb_connection(db_path, read_only=True) as conn:
            if not _anomalies_table_exists(conn):
                return {
                    "table_initialized": False,
                    "currency_totals": [],
                    "by_provider": [],
                    "by_severity": [],
                    "top_services": [],
                }

            cur_totals = conn.execute(
                f"""
                SELECT
                    billing_currency AS currency,
                    COUNT(*) AS total_anomalies,
                    SUM(CASE WHEN alert_triggered THEN 1 ELSE 0 END) AS alert_triggered_count,
                    SUM(CASE WHEN webhook_notified THEN 1 ELSE 0 END) AS webhook_notified_count,
                    ROUND(SUM(CAST(actual_cost AS DOUBLE)), 2) AS total_anomalous_cost,
                    ROUND(SUM(CASE WHEN alert_triggered THEN CAST(actual_cost AS DOUBLE) ELSE 0 END), 2) AS alert_anomalous_cost,
                    ROUND(MAX(anomaly_score), 6) AS max_anomaly_score,
                    MIN(billing_date) AS earliest_anomaly_date,
                    MAX(billing_date) AS latest_anomaly_date,
                    MAX(detected_at) AS last_detected_at
                FROM {ANOMALIES_TABLE_FQN}
                {where_sql}
                GROUP BY billing_currency
                ORDER BY billing_currency
                """,
                params,
            )
            currency_totals = _serialize_rows([d[0] for d in cur_totals.description], cur_totals.fetchall())

            cur_prov = conn.execute(
                f"""
                SELECT
                    provider_name,
                    billing_currency AS currency,
                    COUNT(*) AS anomaly_count,
                    SUM(CASE WHEN alert_triggered THEN 1 ELSE 0 END) AS alert_count,
                    ROUND(SUM(CAST(actual_cost AS DOUBLE)), 2) AS total_anomalous_cost,
                    ROUND(MAX(anomaly_score), 6) AS max_anomaly_score
                FROM {ANOMALIES_TABLE_FQN}
                {where_sql}
                GROUP BY provider_name, billing_currency
                ORDER BY total_anomalous_cost DESC
                """,
                params,
            )
            by_provider = _serialize_rows([d[0] for d in cur_prov.description], cur_prov.fetchall())

            cur_sev = conn.execute(
                f"""
                SELECT
                    severity,
                    COUNT(*) AS anomaly_count,
                    SUM(CASE WHEN alert_triggered THEN 1 ELSE 0 END) AS alert_count,
                    ROUND(SUM(CAST(actual_cost AS DOUBLE)), 2) AS total_anomalous_cost
                FROM {ANOMALIES_TABLE_FQN}
                {where_sql}
                GROUP BY severity
                ORDER BY total_anomalous_cost DESC
                """,
                params,
            )
            by_severity = _serialize_rows([d[0] for d in cur_sev.description], cur_sev.fetchall())

            cur_svc = conn.execute(
                f"""
                SELECT
                    provider_name,
                    service_name,
                    billing_currency AS currency,
                    COUNT(*) AS anomaly_count,
                    SUM(CASE WHEN alert_triggered THEN 1 ELSE 0 END) AS alert_count,
                    ROUND(SUM(CAST(actual_cost AS DOUBLE)), 2) AS total_anomalous_cost,
                    ROUND(MAX(anomaly_score), 6) AS max_anomaly_score
                FROM {ANOMALIES_TABLE_FQN}
                {where_sql}
                GROUP BY provider_name, service_name, billing_currency
                ORDER BY total_anomalous_cost DESC
                LIMIT 10
                """,
                params,
            )
            top_services = _serialize_rows([d[0] for d in cur_svc.description], cur_svc.fetchall())
    except FileNotFoundError as exc:
        raise AnalyticsDatabaseError(str(exc)) from exc
    except (DuckDBConnectionError, duckdb.Error) as exc:
        raise AnalyticsDatabaseError(f"Failed to summarize anomalies from DuckDB: {exc}") from exc

    return {
        "table_initialized": True,
        "currency_totals": currency_totals,
        "by_provider": by_provider,
        "by_severity": by_severity,
        "top_services": top_services,
    }
