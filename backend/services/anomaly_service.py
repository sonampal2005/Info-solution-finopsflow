"""
FinOpsFlow: Anomaly Detection Execution & Persistence Service.

Connects the Isolation Forest detector, causal feature preparation, DuckDB
`main.cost_anomalies` storage, alert evaluation, and webhook dispatch.
"""

from pathlib import Path
from typing import Any

import httpx
import pandas as pd

from backend.config import DEFAULT_ANOMALY_MODEL_PATH, DEFAULT_DUCKDB_PATH, get_webhook_settings
from backend.db.anomaly_repository import (
    build_anomaly_id,
    update_webhook_statuses,
    upsert_anomalies,
)
from backend.services.alert_service import (
    AlertPolicy,
    dispatch_webhook_notifications,
    evaluate_alert_condition,
)

# Imported via sys.path configured in backend.config
from data_loader import load_historical_billing  # noqa: E402
from dataset_splitter import split_chronologically  # noqa: E402
from feature_engineer import build_causal_features, clean_billing_records  # noqa: E402
from isolation_forest_detector import SpendAnomalyDetector  # noqa: E402


class AnomalyDetectionModelError(RuntimeError):
    """Raised when the trained Isolation Forest artifact is missing or invalid."""


def _tag_dataset_split(features_df: pd.DataFrame, train_date_range: tuple[str, str] | None) -> pd.Series:
    if train_date_range and len(train_date_range) == 2 and train_date_range[1] != "unknown":
        cutoff = pd.to_datetime(train_date_range[1]).date()
        dates = pd.to_datetime(features_df["billing_date"]).dt.date
        return dates.map(lambda d: "train" if d <= cutoff else "test")
    return pd.Series(["scored"] * len(features_df), index=features_df.index)


def run_anomaly_detection(
    *,
    retrain: bool = False,
    notify: bool = True,
    force_notify: bool = False,
    db_path: Path = DEFAULT_DUCKDB_PATH,
    model_path: Path = DEFAULT_ANOMALY_MODEL_PATH,
    webhook_transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """
    Execute Isolation Forest scoring on DuckDB billing data, persist anomalies
    without duplicates, evaluate alert conditions, and dispatch webhooks.
    """
    raw_df = load_historical_billing(source="duckdb", db_path=db_path)
    daily_df, _ = clean_billing_records(raw_df)
    features_df = build_causal_features(daily_df)

    if retrain:
        train_df, test_df, _ = split_chronologically(features_df, train_ratio=0.70)
        detector = SpendAnomalyDetector().fit(train_df, validate_against_df=test_df)
        detector.save(model_path)
    else:
        if not model_path.exists():
            raise AnomalyDetectionModelError(
                f"Trained Isolation Forest model not found at '{model_path}'. "
                "Run ml-engine/anomaly_detection/train_and_evaluate.py or pass retrain=true."
            )
        detector = SpendAnomalyDetector.load(model_path)

    scored_df = detector.predict(features_df)
    scored_df["dataset_split"] = _tag_dataset_split(scored_df, detector.train_date_range)

    settings = get_webhook_settings()
    policy = AlertPolicy(
        min_anomaly_score=float(settings["alert_min_score"]),
        min_daily_cost=float(settings["alert_min_daily_cost"]),
        allowed_severities=tuple(settings["alert_severities"]),  # type: ignore[arg-type]
    )

    anomalous_df = scored_df[scored_df["is_anomaly"]].copy()
    records_to_persist: list[dict[str, Any]] = []
    for row in anomalous_df.to_dict(orient="records"):
        billing_date_str = str(row["billing_date"])
        anomaly_id = build_anomaly_id(
            billing_date=billing_date_str,
            provider_name=str(row["provider_name"]),
            service_name=str(row["service_name"]),
            resource_id=str(row["resource_id"]),
            billing_currency=str(row["billing_currency"]),
        )
        candidate = {
            "anomaly_id": anomaly_id,
            "billing_date": billing_date_str,
            "provider_name": str(row["provider_name"]),
            "service_name": str(row["service_name"]),
            "resource_id": str(row["resource_id"]),
            "billing_currency": str(row["billing_currency"]),
            "actual_cost": round(float(row["DailyCost"]), 6),
            "previous_day_cost": round(float(row["PreviousDayCost"]), 6),
            "rolling_avg_7d": round(float(row["RollingAverage7D"]), 6),
            "cost_change_pct": float(row["CostChangePercent"]),
            "rolling_zscore_7d": float(row["RollingZScore7D"]),
            "anomaly_label": int(row["anomaly_label"]),
            "is_anomaly": bool(row["is_anomaly"]),
            "decision_score": float(row["decision_score"]),
            "anomaly_score": float(row["anomaly_score"]),
            "raw_score_sample": float(row["raw_score_sample"]),
            "severity": str(row["severity"]),
            "dataset_split": str(row["dataset_split"]),
        }
        alert_triggered, alert_reason = evaluate_alert_condition(candidate, policy)
        candidate["alert_triggered"] = alert_triggered
        candidate["alert_reason"] = alert_reason
        records_to_persist.append(candidate)

    upsert_res = upsert_anomalies(records_to_persist, db_path=db_path)
    notified_map: dict[str, bool] = upsert_res["notified_map"]

    qualifying_alerts = [
        rec
        for rec in records_to_persist
        if rec["alert_triggered"] and (force_notify or not notified_map.get(rec["anomaly_id"], False))
    ]

    if not notify:
        webhook_result: dict[str, Any] = {
            "status": "skipped",
            "reason": "notifications_disabled",
            "sent_count": 0,
            "http_status": None,
            "error": None,
        }
    elif not qualifying_alerts and any(rec["alert_triggered"] for rec in records_to_persist):
        webhook_result = {
            "status": "skipped",
            "reason": "alerts_already_notified",
            "sent_count": 0,
            "http_status": None,
            "error": None,
        }
    else:
        webhook_result = dispatch_webhook_notifications(
            alerts=qualifying_alerts,
            webhook_url=settings["webhook_url"],  # type: ignore[arg-type]
            webhook_secret=settings["webhook_secret"],  # type: ignore[arg-type]
            timeout_seconds=float(settings["webhook_timeout_seconds"]),
            transport=webhook_transport,
        )

    if qualifying_alerts and webhook_result["status"] == "sent":
        status_updates = [
            (a["anomaly_id"], True, f"sent (HTTP {webhook_result['http_status']})")
            for a in qualifying_alerts
        ]
        update_webhook_statuses(status_updates, db_path=db_path)
    elif qualifying_alerts and webhook_result["status"] == "failed":
        status_updates = [
            (a["anomaly_id"], False, f"failed: {webhook_result['reason']}")
            for a in qualifying_alerts
        ]
        update_webhook_statuses(status_updates, db_path=db_path)
    elif qualifying_alerts and webhook_result["status"] == "skipped":
        status_updates = [
            (a["anomaly_id"], False, f"skipped: {webhook_result['reason']}")
            for a in qualifying_alerts
        ]
        update_webhook_statuses(status_updates, db_path=db_path)

    return {
        "status": "completed",
        "model_retrained": retrain,
        "records_evaluated": int(len(scored_df)),
        "anomalies_detected": int(len(records_to_persist)),
        "anomalies_inserted": int(upsert_res["inserted_count"]),
        "anomalies_updated": int(upsert_res["updated_count"]),
        "alerts_triggered": int(sum(1 for r in records_to_persist if r["alert_triggered"])),
        "alerts_dispatched": int(len(qualifying_alerts)) if webhook_result["status"] == "sent" else 0,
        "alert_policy": {
            "min_anomaly_score": policy.min_anomaly_score,
            "min_daily_cost": policy.min_daily_cost,
            "allowed_severities": list(policy.allowed_severities),
            "require_positive_spike": policy.require_positive_spike,
        },
        "webhook": webhook_result,
    }
