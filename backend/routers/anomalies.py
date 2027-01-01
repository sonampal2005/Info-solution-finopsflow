"""
FinOpsFlow: FastAPI Anomaly Detection & Alerting Endpoints.

Exposes:
  - GET  /api/anomalies         -> Retrieve stored anomalies with filtering
  - GET  /api/anomalies/summary -> Aggregated anomaly metrics by provider & severity
  - POST /api/anomalies/detect  -> Trigger Isolation Forest scoring, DuckDB upsert & webhooks
"""

from datetime import date
import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from backend.db.anomaly_repository import fetch_anomalies, fetch_anomaly_summary
from backend.schemas.anomalies import (
    AnomaliesListResponse,
    AnomalyFilters,
    AnomalySummaryResponse,
    DetectAnomaliesRequest,
    DetectAnomaliesResponse,
)
from backend.services.anomaly_service import AnomalyDetectionModelError, run_anomaly_detection


router = APIRouter(prefix="/api/anomalies", tags=["Anomaly Detection"])
ISO_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


def _validate_filters(
    start_date: date | None,
    end_date: date | None,
    currency: str | None,
) -> str | None:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "invalid_date_range",
                "message": f"start_date ({start_date.isoformat()}) cannot be after end_date ({end_date.isoformat()}).",
            },
        )
    if currency is None:
        return None
    clean_curr = currency.strip().upper()
    if not ISO_CURRENCY_RE.match(clean_curr):
        raise HTTPException(
            status_code=400,
            detail={
                "error": "invalid_currency",
                "message": f"Invalid currency '{currency}'. Expected a 3-letter ISO 4217 code (e.g., INR).",
            },
        )
    return clean_curr


@router.get(
    "",
    response_model=AnomaliesListResponse,
    summary="Retrieve Detected Cloud Spend Anomalies",
)
def get_anomalies(
    start_date: date | None = Query(default=None, description="Inclusive start date (YYYY-MM-DD)"),
    end_date: date | None = Query(default=None, description="Inclusive end date (YYYY-MM-DD)"),
    provider: Literal["AWS", "Azure"] | None = Query(default=None, description="Filter by cloud provider"),
    service_name: str | None = Query(default=None, description="Filter by cloud service name"),
    severity: Literal["critical", "high", "medium"] | None = Query(default=None, description="Filter by alert severity"),
    currency: str | None = Query(default=None, description="Filter by 3-letter ISO currency"),
    alert_only: bool = Query(default=False, description="Return only records that triggered an alert condition"),
    limit: int = Query(default=100, ge=1, le=500, description="Maximum anomalies to return"),
    offset: int = Query(default=0, ge=0, description="Pagination offset"),
) -> AnomaliesListResponse:
    clean_currency = _validate_filters(start_date, end_date, currency)
    payload = fetch_anomalies(
        start_date=start_date,
        end_date=end_date,
        provider=provider,
        service_name=service_name,
        severity=severity,
        currency=clean_currency,
        alert_only=alert_only,
        limit=limit,
        offset=offset,
    )
    return AnomaliesListResponse(
        filters=AnomalyFilters(
            start_date=start_date.isoformat() if start_date else None,
            end_date=end_date.isoformat() if end_date else None,
            provider=provider,
            service_name=service_name,
            severity=severity,
            currency=clean_currency,
            alert_only=alert_only,
        ),
        table_initialized=payload["table_initialized"],
        total_count=payload["total_count"],
        returned_count=len(payload["anomalies"]),
        anomalies=payload["anomalies"],
    )


@router.get(
    "/summary",
    response_model=AnomalySummaryResponse,
    summary="Aggregated Spend Anomaly Summary",
)
def get_anomaly_summary(
    start_date: date | None = Query(default=None, description="Inclusive start date (YYYY-MM-DD)"),
    end_date: date | None = Query(default=None, description="Inclusive end date (YYYY-MM-DD)"),
    provider: Literal["AWS", "Azure"] | None = Query(default=None, description="Filter by cloud provider"),
    currency: str | None = Query(default=None, description="Filter by 3-letter ISO currency"),
) -> AnomalySummaryResponse:
    clean_currency = _validate_filters(start_date, end_date, currency)
    payload = fetch_anomaly_summary(
        start_date=start_date,
        end_date=end_date,
        provider=provider,
        currency=clean_currency,
    )
    return AnomalySummaryResponse(
        filters=AnomalyFilters(
            start_date=start_date.isoformat() if start_date else None,
            end_date=end_date.isoformat() if end_date else None,
            provider=provider,
            currency=clean_currency,
        ),
        **payload,
    )


@router.post(
    "/detect",
    response_model=DetectAnomaliesResponse,
    summary="Trigger Isolation Forest Anomaly Detection & Alerting",
)
def detect_anomalies(
    request: DetectAnomaliesRequest | None = None,
) -> DetectAnomaliesResponse:
    opts = request or DetectAnomaliesRequest()
    try:
        result = run_anomaly_detection(
            retrain=opts.retrain,
            notify=opts.notify,
            force_notify=opts.force_notify,
        )
    except AnomalyDetectionModelError as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "anomaly_model_unavailable",
                "message": str(exc),
            },
        ) from exc
    return DetectAnomaliesResponse(**result)
