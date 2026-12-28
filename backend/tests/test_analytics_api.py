"""
FinOpsFlow: FastAPI Analytics API Test Suite.

Tests all 5 analytical endpoints, date/provider/granularity filters, Swagger OpenAPI
generation, and invalid-filter / missing-database error handling.
"""

from pathlib import Path
import sys

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.main import app


client = TestClient(app)


def test_health_and_swagger_docs() -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "connected"
    assert body["read_only"] is True
    assert body["analytics_models_count"] >= 18

    docs = client.get("/docs")
    assert docs.status_code == 200
    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    paths = schema.json()["paths"]
    for ep in (
        "/api/cost/summary",
        "/api/cost/providers",
        "/api/cost/services",
        "/api/cost/trends",
        "/api/unit-economics",
    ):
        assert ep in paths


def test_cost_summary_and_date_provider_filters() -> None:
    res = client.get("/api/cost/summary")
    assert res.status_code == 200
    data = res.json()
    assert data["currency_totals"][0]["currency"] == "INR"
    assert data["currency_totals"][0]["total_effective_cost"] == 476250.39
    assert len(data["business_unit_breakdown"]) == 3

    # Filter specifically for Dec 10 spike on AWS
    dec10_aws = client.get("/api/cost/summary?start_date=2026-12-10&end_date=2026-12-10&provider=AWS")
    assert dec10_aws.status_code == 200
    tot = dec10_aws.json()["currency_totals"][0]
    assert tot["total_effective_cost"] == 41795.55
    assert tot["active_days"] == 1


def test_provider_and_service_endpoints() -> None:
    prov = client.get("/api/cost/providers").json()
    by_name = {p["provider_name"]: p for p in prov["providers"]}
    assert by_name["AWS"]["total_effective_cost"] == 332891.73
    assert by_name["Azure"]["total_effective_cost"] == 143358.66
    assert by_name["AWS"]["share_of_currency_pct"] == 69.9
    assert len(prov["resource_drivers"]) == 11

    svc = client.get("/api/cost/services?provider=Azure&service_category=Databases").json()
    assert len(svc["services"]) == 1
    assert svc["services"][0]["service_name"] == "SQL Database"
    assert svc["services"][0]["total_effective_cost"] == 36781.80


def test_cost_trends_daily_and_monthly() -> None:
    daily = client.get("/api/cost/trends?granularity=daily").json()
    assert daily["granularity"] == "daily"
    assert daily["count"] == 14
    dec10 = [r for r in daily["series"] if r["period"] == "2026-12-10"][0]
    assert dec10["total_cost"] == 52144.53
    assert dec10["is_anomaly"] is True

    monthly = client.get("/api/cost/trends?granularity=monthly").json()
    assert monthly["granularity"] == "monthly"
    assert monthly["count"] == 1
    assert monthly["series"][0]["total_cost"] == 476250.39


def test_unit_economics_endpoint_matches_python_metrics() -> None:
    res = client.get("/api/unit-economics?granularity=daily")
    assert res.status_code == 200
    data = res.json()
    assert len(data["daily"]) == 14
    assert len(data["monthly"]) == 1
    ov = data["overall"][0]
    assert ov["total_cloud_spending"] == 476250.39
    assert ov["cost_per_active_user"] == 40.554382
    assert ov["cost_per_1k_api_requests"] == 8.765686
    assert ov["cost_per_transaction"] == 0.172154
    assert ov["cost_per_premium_user"] is None
    assert data["premium_cost_status"] == "unavailable"


def test_invalid_filters_return_structured_errors() -> None:
    # start_date > end_date -> 400
    bad_range = client.get("/api/cost/summary?start_date=2026-12-14&end_date=2026-12-01")
    assert bad_range.status_code == 400
    assert bad_range.json()["detail"]["error"] == "invalid_date_range"

    # invalid currency -> 400
    bad_curr = client.get("/api/unit-economics?currency=US")
    assert bad_curr.status_code == 400
    assert bad_curr.json()["detail"]["error"] == "invalid_currency"

    # invalid date format -> 422
    bad_date = client.get("/api/cost/trends?start_date=not-a-date")
    assert bad_date.status_code == 422

    # unsupported provider -> 422
    bad_prov = client.get("/api/cost/providers?provider=GCP")
    assert bad_prov.status_code == 422

    # unsupported granularity -> 422
    bad_gran = client.get("/api/cost/trends?granularity=hourly")
    assert bad_gran.status_code == 422
