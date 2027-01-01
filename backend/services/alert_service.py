"""
FinOpsFlow: Anomaly Alert Evaluation & Webhook Notification Service.

Evaluates score, severity, spend magnitude, and upward-spike conditions before
sending signed webhook notifications (`FINOPS_WEBHOOK_URL` / `FINOPS_WEBHOOK_SECRET`
from environment variables). Gracefully handles missing URLs and delivery errors.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import json
from typing import Any

import httpx


@dataclass(frozen=True)
class AlertPolicy:
    """Threshold policy defining when a model anomaly triggers an actionable alert."""

    min_anomaly_score: float = 0.03
    min_daily_cost: float = 5000.0
    allowed_severities: tuple[str, ...] = ("critical", "high")
    require_positive_spike: bool = True


def evaluate_alert_condition(
    record: dict[str, Any],
    policy: AlertPolicy,
) -> tuple[bool, str]:
    """
    Determine whether an anomaly record warrants an alert and webhook notification.

    Prevents false-alarm webhook spam on minor cost drops or low-spend noise.
    """
    if not bool(record.get("is_anomaly")):
        return False, "Record classified as normal."

    severity = str(record.get("severity", "normal")).lower()
    score = float(record.get("anomaly_score", 0.0))
    actual_cost = float(record.get("actual_cost", 0.0))
    cost_change_pct = float(record.get("cost_change_pct", 0.0))

    if severity not in policy.allowed_severities:
        return (
            False,
            f"Severity '{severity}' outside alert severities {list(policy.allowed_severities)}.",
        )
    if score < policy.min_anomaly_score:
        return (
            False,
            f"Anomaly score {score:.4f} below alert threshold {policy.min_anomaly_score:.4f}.",
        )
    if actual_cost < policy.min_daily_cost:
        return (
            False,
            f"Actual cost {actual_cost:.2f} below minimum alert spend {policy.min_daily_cost:.2f}.",
        )
    if policy.require_positive_spike and cost_change_pct <= 0.0:
        return (
            False,
            f"Cost change ({cost_change_pct:.2f}%) is not an upward spending surge.",
        )

    return (
        True,
        (
            f"{severity.upper()} spend spike on {record.get('provider_name')} "
            f"{record.get('service_name')} ({actual_cost:.2f} {record.get('billing_currency')}, "
            f"+{cost_change_pct:.2f}%, score={score:.4f})."
        ),
    )


def build_webhook_payload(alerts: list[dict[str, Any]]) -> dict[str, Any]:
    """Build structured JSON notification payload for important cloud spend alerts."""
    return {
        "event": "finopsflow.spend_anomaly.detected",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "alert_count": len(alerts),
        "alerts": [
            {
                "anomaly_id": a["anomaly_id"],
                "billing_date": str(a["billing_date"]),
                "provider_name": a["provider_name"],
                "service_name": a["service_name"],
                "resource_id": a["resource_id"],
                "billing_currency": a["billing_currency"],
                "actual_cost": a["actual_cost"],
                "rolling_avg_7d": a.get("rolling_avg_7d"),
                "cost_change_pct": a.get("cost_change_pct"),
                "rolling_zscore_7d": a.get("rolling_zscore_7d"),
                "anomaly_score": a["anomaly_score"],
                "severity": a["severity"],
                "alert_reason": a.get("alert_reason"),
            }
            for a in alerts
        ],
    }


def sign_webhook_body(body_bytes: bytes, secret: str) -> str:
    """Compute HMAC-SHA256 signature header value without transmitting raw secret."""
    digest = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def dispatch_webhook_notifications(
    alerts: list[dict[str, Any]],
    webhook_url: str | None,
    webhook_secret: str | None = None,
    timeout_seconds: float = 5.0,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """
    Send webhook HTTP POST notification for qualifying spend anomalies.

    Never raises on network/HTTP failures; returns detailed delivery status so
    callers can persist status to DuckDB and surface warnings cleanly.
    """
    if not alerts:
        return {
            "status": "skipped",
            "reason": "no_qualifying_alerts",
            "sent_count": 0,
            "http_status": None,
            "error": None,
        }

    if not webhook_url:
        return {
            "status": "skipped",
            "reason": "webhook_url_not_configured",
            "sent_count": 0,
            "http_status": None,
            "error": None,
        }

    payload = build_webhook_payload(alerts)
    body_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "FinOpsFlow-AnomalyAlert/1.0",
        "X-FinOpsFlow-Event": "spend_anomaly.detected",
    }
    if webhook_secret:
        headers["X-FinOpsFlow-Signature"] = sign_webhook_body(body_bytes, webhook_secret)

    try:
        with httpx.Client(timeout=timeout_seconds, transport=transport) as client:
            response = client.post(webhook_url, content=body_bytes, headers=headers)
        if 200 <= response.status_code < 300:
            return {
                "status": "sent",
                "reason": "delivered",
                "sent_count": len(alerts),
                "http_status": response.status_code,
                "error": None,
            }
        return {
            "status": "failed",
            "reason": f"http_error_{response.status_code}",
            "sent_count": 0,
            "http_status": response.status_code,
            "error": f"Webhook endpoint returned HTTP {response.status_code}",
        }
    except httpx.TimeoutException as exc:
        return {
            "status": "failed",
            "reason": "timeout",
            "sent_count": 0,
            "http_status": None,
            "error": f"Webhook delivery timed out: {exc}",
        }
    except httpx.RequestError as exc:
        return {
            "status": "failed",
            "reason": "request_error",
            "sent_count": 0,
            "http_status": None,
            "error": f"Webhook delivery failed: {exc}",
        }
