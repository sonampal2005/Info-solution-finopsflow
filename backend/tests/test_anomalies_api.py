"""
FinOpsFlow: Automated Tests for DuckDB Anomaly Persistence, FastAPI Endpoints,
Alert Thresholds, Duplicate Prevention, and Signed Webhook Delivery.
"""

import hashlib
import hmac
import json
from pathlib import Path
import shutil
import sys

from fastapi.testclient import TestClient
import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.main import app  # noqa: E402
from backend.services.alert_service import (  # noqa: E402
    AlertPolicy,
    dispatch_webhook_notifications,
    evaluate_alert_condition,
)
from backend.services.anomaly_service import run_anomaly_detection  # noqa: E402


client = TestClient(app)


def test_alert_threshold_evaluation() -> None:
    policy = AlertPolicy(
        min_anomaly_score=0.03,
        min_daily_cost=5000.0,
        allowed_severities=("critical", "high"),
        require_positive_spike=True,
    )

    spike = {
        "is_anomaly": True,
        "severity": "critical",
        "anomaly_score": 0.099391,
        "actual_cost": 29494.08,
        "cost_change_pct": 210.45,
        "provider_name": "AWS",
        "service_name": "AmazonEC2",
        "billing_currency": "INR",
    }
    triggered, reason = evaluate_alert_condition(spike, policy)
    assert triggered is True
    assert "CRITICAL spend spike on AWS AmazonEC2" in reason

    # Negative cost drop or low-cost record must not page
    drop = {**spike, "cost_change_pct": -7.25, "actual_cost": 2091.90}
    triggered_drop, _ = evaluate_alert_condition(drop, policy)
    assert triggered_drop is False

    low_spend = {**spike, "actual_cost": 900.0}
    triggered_low, _ = evaluate_alert_condition(low_spend, policy)
    assert triggered_low is False


def test_webhook_signing_and_failure_handling() -> None:
    alerts = [
        {
            "anomaly_id": "abc123",
            "billing_date": "2026-12-10",
            "provider_name": "AWS",
            "service_name": "AmazonEC2",
            "resource_id": "i-0f9e8d7c6b5a43210",
            "billing_currency": "INR",
            "actual_cost": 29494.08,
            "rolling_avg_7d": 10091.4,
            "cost_change_pct": 210.45,
            "rolling_zscore_7d": 41.13,
            "anomaly_score": 0.099391,
            "severity": "critical",
            "alert_reason": "CRITICAL spend spike",
        }
    ]

    # 1. Missing webhook URL skips cleanly
    skipped = dispatch_webhook_notifications(alerts, webhook_url=None)
    assert skipped["status"] == "skipped"
    assert skipped["reason"] == "webhook_url_not_configured"

    # 2. Signed delivery succeeds and matches HMAC-SHA256 signature
    captured: dict[str, object] = {}

    def _ok_handler(request: httpx.Request) -> httpx.Response:
        captured["headers"] = dict(request.headers)
        captured["body"] = request.content
        return httpx.Response(200, json={"ok": True})

    secret = "test-webhook-secret"
    sent = dispatch_webhook_notifications(
        alerts,
        webhook_url="https://hooks.example.test/finops",
        webhook_secret=secret,
        transport=httpx.MockTransport(_ok_handler),
    )
    assert sent["status"] == "sent"
    assert sent["sent_count"] == 1
    assert sent["http_status"] == 200

    body_bytes = captured["body"]
    assert isinstance(body_bytes, bytes)
    expected_sig = "sha256=" + hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
    headers = captured["headers"]
    assert isinstance(headers, dict)
    assert headers["x-finopsflow-signature"] == expected_sig
    decoded = json.loads(body_bytes.decode("utf-8"))
    assert decoded["alert_count"] == 1
    assert decoded["alerts"][0]["provider_name"] == "AWS"

    # 3. Non-2xx webhook response fails gracefully without crashing
    err_500 = dispatch_webhook_notifications(
        alerts,
        webhook_url="https://hooks.example.test/finops",
        transport=httpx.MockTransport(lambda _req: httpx.Response(500, text="server error")),
    )
    assert err_500["status"] == "failed"
    assert err_500["reason"] == "http_error_500"
    assert err_500["http_status"] == 500

    # 4. Network error fails gracefully
    def _raise_conn(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    err_net = dispatch_webhook_notifications(
        alerts,
        webhook_url="https://hooks.example.test/finops",
        transport=httpx.MockTransport(_raise_conn),
    )
    assert err_net["status"] == "failed"
    assert err_net["reason"] == "request_error"


def test_detection_deduplication_and_api_endpoints(tmp_path: Path, monkeypatch) -> None:
    import duckdb

    src_db = REPO_ROOT / "data" / "finops.duckdb"
    test_db = tmp_path / "finops_test.duckdb"
    shutil.copy2(src_db, test_db)
    with duckdb.connect(str(test_db)) as conn:
        conn.execute("DROP TABLE IF EXISTS main.cost_anomalies")

    monkeypatch.setenv("FINOPS_WEBHOOK_URL", "https://hooks.example.test/finops")
    monkeypatch.setenv("FINOPS_WEBHOOK_SECRET", "super-secret")

    webhook_calls: list[bytes] = []

    def _mock_transport_handler(request: httpx.Request) -> httpx.Response:
        webhook_calls.append(request.content)
        return httpx.Response(202, json={"accepted": True})

    transport = httpx.MockTransport(_mock_transport_handler)

    # First detection run inserts 3 anomalies and delivers 1 critical alert
    first_run = run_anomaly_detection(
        retrain=False,
        notify=True,
        db_path=test_db,
        webhook_transport=transport,
    )
    assert first_run["status"] == "completed"
    assert first_run["records_evaluated"] == 154
    assert first_run["anomalies_detected"] == 3
    assert first_run["anomalies_inserted"] == 3
    assert first_run["anomalies_updated"] == 0
    assert first_run["alerts_triggered"] == 1
    assert first_run["alerts_dispatched"] == 1
    assert first_run["webhook"]["status"] == "sent"
    assert len(webhook_calls) == 1

    # Second run updates without duplicating DuckDB rows or re-sending already-notified alerts
    second_run = run_anomaly_detection(
        retrain=False,
        notify=True,
        db_path=test_db,
        webhook_transport=transport,
    )
    assert second_run["anomalies_detected"] == 3
    assert second_run["anomalies_inserted"] == 0
    assert second_run["anomalies_updated"] == 3
    assert second_run["alerts_dispatched"] == 0
    assert second_run["webhook"]["reason"] == "alerts_already_notified"
    assert len(webhook_calls) == 1

    # Route FastAPI queries to isolated test DuckDB and verify API endpoints
    import backend.routers.anomalies as anomalies_router_mod
    from backend.db.anomaly_repository import fetch_anomalies as _fetch_anomalies
    from backend.db.anomaly_repository import fetch_anomaly_summary as _fetch_summary

    monkeypatch.setattr(
        anomalies_router_mod,
        "fetch_anomalies",
        lambda **kw: _fetch_anomalies(**kw, db_path=test_db),
    )
    monkeypatch.setattr(
        anomalies_router_mod,
        "fetch_anomaly_summary",
        lambda **kw: _fetch_summary(**kw, db_path=test_db),
    )
    monkeypatch.setattr(
        anomalies_router_mod,
        "run_anomaly_detection",
        lambda **kw: run_anomaly_detection(**kw, db_path=test_db, webhook_transport=transport),
    )

    all_res = client.get("/api/anomalies")
    assert all_res.status_code == 200
    all_body = all_res.json()
    assert all_body["table_initialized"] is True
    assert all_body["total_count"] == 3

    alert_res = client.get("/api/anomalies?alert_only=true&provider=AWS&severity=critical")
    assert alert_res.status_code == 200
    alerts_data = alert_res.json()
    assert alerts_data["total_count"] == 1
    top = alerts_data["anomalies"][0]
    assert top["billing_date"] == "2026-12-10"
    assert top["service_name"] == "AmazonEC2"
    assert top["actual_cost"] == 29494.08
    assert top["webhook_notified"] is True

    summary_res = client.get("/api/anomalies/summary")
    assert summary_res.status_code == 200
    summary = summary_res.json()
    assert summary["currency_totals"][0]["total_anomalies"] == 3
    assert summary["currency_totals"][0]["alert_triggered_count"] == 1
    assert summary["currency_totals"][0]["webhook_notified_count"] == 1

    post_res = client.post("/api/anomalies/detect", json={"retrain": False, "notify": False})
    assert post_res.status_code == 200
    assert post_res.json()["anomalies_inserted"] == 0
    assert post_res.json()["anomalies_updated"] == 3


def test_anomaly_api_error_handling_and_openapi(tmp_path: Path, monkeypatch) -> None:
    # OpenAPI schema lists all 3 anomaly routes
    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    paths = schema.json()["paths"]
    for ep in ("/api/anomalies", "/api/anomalies/summary", "/api/anomalies/detect"):
        assert ep in paths

    # Invalid date range -> 400
    bad_range = client.get("/api/anomalies?start_date=2026-12-14&end_date=2026-12-01")
    assert bad_range.status_code == 400
    assert bad_range.json()["detail"]["error"] == "invalid_date_range"

    # Invalid severity -> 422
    bad_sev = client.get("/api/anomalies?severity=extreme")
    assert bad_sev.status_code == 422

    # Missing model file during POST /detect -> 503
    import backend.routers.anomalies as anomalies_router_mod

    monkeypatch.setattr(
        anomalies_router_mod,
        "run_anomaly_detection",
        lambda **kw: run_anomaly_detection(
            **kw,
            model_path=tmp_path / "missing_model.joblib",
        ),
    )
    missing_model_res = client.post("/api/anomalies/detect", json={"retrain": False})
    assert missing_model_res.status_code == 503
    assert missing_model_res.json()["detail"]["error"] == "anomaly_model_unavailable"
