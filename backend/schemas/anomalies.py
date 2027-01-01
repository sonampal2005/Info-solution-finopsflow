"""
FinOpsFlow: Pydantic Request & Response Schemas for Anomaly Detection APIs.
"""

from typing import Any
from pydantic import BaseModel, Field


class AnomalyFilters(BaseModel):
    start_date: str | None = None
    end_date: str | None = None
    provider: str | None = None
    service_name: str | None = None
    severity: str | None = None
    currency: str | None = None
    alert_only: bool = False


class AnomalyRecordItem(BaseModel):
    anomaly_id: str
    billing_date: str
    provider_name: str
    service_name: str
    resource_id: str
    billing_currency: str
    actual_cost: float
    previous_day_cost: float | None = None
    rolling_avg_7d: float | None = None
    cost_change_pct: float | None = None
    rolling_zscore_7d: float | None = None
    anomaly_label: int
    is_anomaly: bool
    decision_score: float
    anomaly_score: float
    raw_score_sample: float | None = None
    severity: str
    dataset_split: str | None = None
    alert_triggered: bool
    alert_reason: str | None = None
    webhook_notified: bool
    webhook_status: str | None = None
    detected_at: str


class AnomaliesListResponse(BaseModel):
    filters: AnomalyFilters
    table_initialized: bool
    total_count: int
    returned_count: int
    anomalies: list[AnomalyRecordItem]


class AnomalySummaryResponse(BaseModel):
    filters: AnomalyFilters
    table_initialized: bool
    currency_totals: list[dict[str, Any]]
    by_provider: list[dict[str, Any]]
    by_severity: list[dict[str, Any]]
    top_services: list[dict[str, Any]]


class DetectAnomaliesRequest(BaseModel):
    retrain: bool = Field(
        default=False,
        description="If true, refit the Isolation Forest chronologically before scoring.",
    )
    notify: bool = Field(
        default=True,
        description="If true, dispatch webhook notifications for qualifying spend alerts.",
    )
    force_notify: bool = Field(
        default=False,
        description="If true, re-send webhooks even for previously notified anomalies.",
    )


class WebhookDeliveryStatus(BaseModel):
    status: str
    reason: str
    sent_count: int
    http_status: int | None = None
    error: str | None = None


class DetectAnomaliesResponse(BaseModel):
    status: str
    model_retrained: bool
    records_evaluated: int
    anomalies_detected: int
    anomalies_inserted: int
    anomalies_updated: int
    alerts_triggered: int
    alerts_dispatched: int
    alert_policy: dict[str, Any]
    webhook: WebhookDeliveryStatus
