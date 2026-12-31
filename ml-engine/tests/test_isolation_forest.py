"""
FinOpsFlow: Automated Tests for Isolation Forest Spend Anomaly Detection.

Verifies leakage guards, parameter validation, model persistence round-trip,
provider/service context preservation, anomaly scoring, and end-to-end
evaluation against the prepared AWS/Azure Parquet splits.
"""

from datetime import date, timedelta
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

ML_ANOMALY_DIR = Path(__file__).resolve().parents[1] / "anomaly_detection"
if str(ML_ANOMALY_DIR) not in sys.path:
    sys.path.insert(0, str(ML_ANOMALY_DIR))

from isolation_forest_detector import IsolationForestConfig, SpendAnomalyDetector  # noqa: E402
from train_and_evaluate import run_training_and_evaluation  # noqa: E402


def _make_synthetic_split(days: int = 30, start: date = date(2026, 12, 1), seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    prev_cost = 1000.0
    for offset in range(days):
        d = start + timedelta(days=offset)
        cost = round(1000.0 + float(rng.normal(0.0, 25.0)), 2)
        pct = round(((cost - prev_cost) / prev_cost) * 100.0, 4)
        z = round((cost - 1000.0) / 25.0, 4)
        rows.append(
            {
                "billing_date": d,
                "provider_name": "AWS",
                "service_name": "AmazonEC2",
                "resource_id": "i-test-01",
                "billing_currency": "INR",
                "DailyCost": cost,
                "PreviousDayCost": prev_cost,
                "RollingAverage7D": 1000.0,
                "RollingStd7D": 25.0,
                "CostChangePercent": pct,
                "CostChangeAbs": round(cost - prev_cost, 2),
                "RollingZScore7D": z,
                "DayOfWeek": d.weekday(),
                "IsWeekend": int(d.weekday() >= 5),
                "HasPriorHistory": 1,
            }
        )
        prev_cost = cost
    return pd.DataFrame(rows)


def test_detector_rejects_temporal_leakage_and_invalid_params() -> None:
    """Overlapping train/test dates and invalid hyperparameters must fail loudly."""
    train_df = _make_synthetic_split(days=6, start=date(2026, 12, 1))
    overlapping_test_df = _make_synthetic_split(days=4, start=date(2026, 12, 6))

    detector = SpendAnomalyDetector()
    with pytest.raises(ValueError, match="Temporal data leakage detected"):
        detector.fit(train_df, validate_against_df=overlapping_test_df)

    with pytest.raises(ValueError, match="contamination"):
        IsolationForestConfig(contamination=0.8).validate()

    bad_feature_df = train_df.drop(columns=["RollingZScore7D"])
    with pytest.raises(ValueError, match="Missing required model feature"):
        detector.fit(bad_feature_df)


def test_train_predict_save_and_reload_round_trip(tmp_path: Path) -> None:
    """Trained detector must isolate injected spikes, preserve provider fields, and reload identically."""
    train_df = _make_synthetic_split(days=30, start=date(2026, 11, 1), seed=7)
    test_df = _make_synthetic_split(days=4, start=date(2026, 12, 1), seed=19)

    # Inject a strong 4x spend spike on the second test day
    test_df.loc[1, "DailyCost"] = 4200.0
    test_df.loc[1, "CostChangePercent"] = 320.0
    test_df.loc[1, "RollingZScore7D"] = 35.0

    detector = SpendAnomalyDetector(IsolationForestConfig(contamination=0.02, random_state=42))
    detector.fit(train_df, validate_against_df=test_df)

    model_file = detector.save(tmp_path / "iso_forest.joblib")
    assert model_file.exists()
    reloaded = SpendAnomalyDetector.load(model_file)

    scored_orig = detector.predict(test_df)
    scored_reloaded = reloaded.predict(test_df)
    pd.testing.assert_frame_equal(scored_orig, scored_reloaded)

    # Provider/service columns preserved and injected spike detected as anomaly (-1)
    assert {"provider_name", "service_name", "resource_id", "billing_currency"}.issubset(scored_reloaded.columns)
    spike_row = scored_reloaded.iloc[1]
    assert bool(spike_row["is_anomaly"]) is True
    assert int(spike_row["anomaly_label"]) == -1
    assert float(spike_row["anomaly_score"]) > 0.0
    assert float(spike_row["decision_score"]) < 0.0
    assert spike_row["severity"] == "critical"

    normal_rows = scored_reloaded.drop(index=1)
    assert (normal_rows["anomaly_label"] == 1).all()


def test_end_to_end_repo_isolation_forest_training_and_evaluation(tmp_path: Path) -> None:
    """Verify full training, scoring, Parquet export, and spike detection on prepared AWS/Azure splits."""
    result = run_training_and_evaluation(
        model_path=tmp_path / "models" / "isolation_forest_spend.joblib",
        predictions_path=tmp_path / "anomaly_predictions.parquet",
        report_path=tmp_path / "anomaly_evaluation_report.json",
    )

    assert result["status"] == "trained_and_evaluated"
    assert result["leakage_verified"] is True
    assert result["train_date_range"] == ["2026-12-01", "2026-12-09"]
    assert result["test_date_range"] == ["2026-12-10", "2026-12-14"]
    assert Path(result["artifacts"]["model_joblib_path"]).exists()
    assert Path(result["artifacts"]["predictions_parquet_path"]).exists()
    assert Path(result["artifacts"]["evaluation_report_path"]).exists()
    assert result["artifacts"]["predictions_rows_written"] == 154

    ev = result["evaluation"]
    assert ev["split_metrics"]["train"]["total_records"] == 99
    assert ev["split_metrics"]["test"]["total_records"] == 55
    assert ev["extreme_spike_verification"]["extreme_spike_detection_rate"] == 1.0

    # AWS and Azure must both be preserved in provider breakdown
    providers_in_test = {row["provider_name"] for row in ev["provider_breakdown"]["test"]}
    assert providers_in_test == {"AWS", "Azure"}

    # The Dec 10 EC2 spike (i-0f9e8d7c6b5a43210) must be detected with zero Dec 11-14 false positives
    detected = ev["detected_test_anomalies"]
    assert len(detected) == 1
    assert detected[0]["billing_date"] == "2026-12-10"
    assert detected[0]["provider_name"] == "AWS"
    assert detected[0]["service_name"] == "AmazonEC2"
    assert detected[0]["resource_id"] == "i-0f9e8d7c6b5a43210"
    assert detected[0]["DailyCost"] == 29494.08
    assert detected[0]["severity"] == "critical"
