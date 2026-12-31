"""
FinOpsFlow: Unsupervised Evaluation & Provider Breakdown for Isolation Forest Results.

Evaluates split-level detection rates, provider (`AWS` / `Azure`) and service
breakdowns, score separation between normal and anomalous days, extreme-spike
capture accuracy, and `contamination` hyperparameter sensitivity.
"""

from typing import Any, Iterable

import pandas as pd

from isolation_forest_detector import IsolationForestConfig, SpendAnomalyDetector


def summarize_split(scored_df: pd.DataFrame, split_name: str) -> dict[str, Any]:
    """Compute counts, anomaly rate, and score distribution summary for a scored split."""
    total = int(len(scored_df))
    anomalies = int(scored_df["is_anomaly"].sum()) if total else 0
    normals = total - anomalies
    rate_pct = round((anomalies / total) * 100.0, 2) if total else 0.0

    dates = pd.to_datetime(scored_df["billing_date"]).dt.strftime("%Y-%m-%d")
    return {
        "split": split_name,
        "date_range": [dates.min(), dates.max()],
        "total_records": total,
        "normal_records": normals,
        "anomalous_records": anomalies,
        "anomaly_rate_pct": rate_pct,
        "decision_score_stats": {
            "min": round(float(scored_df["decision_score"].min()), 6),
            "p5": round(float(scored_df["decision_score"].quantile(0.05)), 6),
            "median": round(float(scored_df["decision_score"].median()), 6),
            "mean": round(float(scored_df["decision_score"].mean()), 6),
            "max": round(float(scored_df["decision_score"].max()), 6),
        },
    }


def breakdown_by_provider(scored_df: pd.DataFrame) -> list[dict[str, Any]]:
    """Aggregate anomaly detections by cloud provider and currency."""
    rows: list[dict[str, Any]] = []
    grouped = scored_df.groupby(["provider_name", "billing_currency"], sort=True)
    for (provider, currency), grp in grouped:
        total = int(len(grp))
        anom_grp = grp[grp["is_anomaly"]]
        anom_count = int(len(anom_grp))
        rows.append(
            {
                "provider_name": str(provider),
                "billing_currency": str(currency),
                "total_records": total,
                "anomalous_records": anom_count,
                "anomaly_rate_pct": round((anom_count / total) * 100.0, 2) if total else 0.0,
                "total_daily_cost": round(float(grp["DailyCost"].sum()), 2),
                "anomalous_daily_cost": round(float(anom_grp["DailyCost"].sum()), 2),
                "max_anomaly_score": round(float(grp["anomaly_score"].max()), 6),
            }
        )
    return rows


def breakdown_by_service(scored_df: pd.DataFrame) -> list[dict[str, Any]]:
    """Aggregate anomaly detections by provider, service, and currency."""
    rows: list[dict[str, Any]] = []
    grouped = scored_df.groupby(["provider_name", "service_name", "billing_currency"], sort=True)
    for (provider, service, currency), grp in grouped:
        anom_grp = grp[grp["is_anomaly"]]
        rows.append(
            {
                "provider_name": str(provider),
                "service_name": str(service),
                "billing_currency": str(currency),
                "total_records": int(len(grp)),
                "anomalous_records": int(len(anom_grp)),
                "anomalous_daily_cost": round(float(anom_grp["DailyCost"].sum()), 2),
                "max_daily_cost": round(float(grp["DailyCost"].max()), 2),
                "max_anomaly_score": round(float(grp["anomaly_score"].max()), 6),
            }
        )
    return sorted(rows, key=lambda r: (r["anomalous_records"], r["max_anomaly_score"]), reverse=True)


def run_contamination_sensitivity(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    base_config: IsolationForestConfig,
    contaminations: Iterable[float] = (0.01, 0.02, 0.03, 0.05),
) -> list[dict[str, Any]]:
    """Evaluate sensitivity to `contamination` without fitting on test records."""
    results: list[dict[str, Any]] = []
    for cont in contaminations:
        cfg = IsolationForestConfig(
            feature_columns=base_config.feature_columns,
            contamination=float(cont),
            n_estimators=base_config.n_estimators,
            max_samples=base_config.max_samples,
            random_state=base_config.random_state,
        )
        detector = SpendAnomalyDetector(cfg).fit(train_df, validate_against_df=test_df)
        tr_scored = detector.predict(train_df)
        te_scored = detector.predict(test_df)

        te_anom = te_scored[te_scored["is_anomaly"]].sort_values("anomaly_score", ascending=False)
        top_row = None
        if not te_anom.empty:
            top = te_anom.iloc[0]
            top_row = {
                "billing_date": str(top["billing_date"]),
                "provider_name": str(top["provider_name"]),
                "service_name": str(top["service_name"]),
                "DailyCost": round(float(top["DailyCost"]), 2),
                "anomaly_score": float(top["anomaly_score"]),
            }

        results.append(
            {
                "contamination": float(cont),
                "train_anomalies": int(tr_scored["is_anomaly"].sum()),
                "test_anomalies": int(te_scored["is_anomaly"].sum()),
                "top_test_anomaly": top_row,
            }
        )
    return results


def _format_record_list(df: pd.DataFrame) -> list[dict[str, Any]]:
    cols = [
        "billing_date",
        "provider_name",
        "service_name",
        "resource_id",
        "billing_currency",
        "DailyCost",
        "PreviousDayCost",
        "RollingAverage7D",
        "CostChangePercent",
        "RollingZScore7D",
        "anomaly_label",
        "decision_score",
        "anomaly_score",
        "severity",
    ]
    available = [c for c in cols if c in df.columns]
    out = df[available].copy()
    if "billing_date" in out.columns:
        out["billing_date"] = out["billing_date"].astype(str)
    return out.to_dict(orient="records")


def evaluate_model(
    train_scored: pd.DataFrame,
    test_scored: pd.DataFrame,
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    config: IsolationForestConfig,
) -> dict[str, Any]:
    """Generate a comprehensive unsupervised evaluation report for the trained detector."""
    extreme_mask = (test_scored["RollingZScore7D"] >= 5.0) | (test_scored["CostChangePercent"] >= 100.0)
    extreme_events = test_scored[extreme_mask]
    extreme_total = int(len(extreme_events))
    extreme_detected = int(extreme_events["is_anomaly"].sum()) if extreme_total else 0
    extreme_capture_rate = round(extreme_detected / extreme_total, 4) if extreme_total else None

    test_anomalies = test_scored[test_scored["is_anomaly"]].sort_values("anomaly_score", ascending=False)
    test_normals = test_scored[~test_scored["is_anomaly"]].sort_values("anomaly_score", ascending=False).head(5)
    train_anomalies = train_scored[train_scored["is_anomaly"]].sort_values("anomaly_score", ascending=False)

    return {
        "split_metrics": {
            "train": summarize_split(train_scored, "train"),
            "test": summarize_split(test_scored, "test"),
        },
        "extreme_spike_verification": {
            "criteria": "RollingZScore7D >= 5.0 OR CostChangePercent >= 100.0",
            "extreme_test_events": extreme_total,
            "detected_as_anomalous": extreme_detected,
            "extreme_spike_detection_rate": extreme_capture_rate,
        },
        "provider_breakdown": {
            "test": breakdown_by_provider(test_scored),
            "train": breakdown_by_provider(train_scored),
        },
        "service_breakdown_test": breakdown_by_service(test_scored),
        "contamination_sensitivity": run_contamination_sensitivity(train_df, test_df, config),
        "detected_test_anomalies": _format_record_list(test_anomalies),
        "closest_normal_test_records": _format_record_list(test_normals),
        "flagged_train_boundary_records": _format_record_list(train_anomalies),
    }
