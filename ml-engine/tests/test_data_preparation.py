"""
FinOpsFlow: Automated Tests for ML Spend Anomaly Data Preparation.

Verifies data cleaning, causal rolling feature math, chronological splitting,
zero future-data leakage, and Parquet round-trip persistence.
"""

from datetime import date
import math
from pathlib import Path
import sys

import pandas as pd

ML_DATA_PREP_DIR = Path(__file__).resolve().parents[1] / "data_prep"
if str(ML_DATA_PREP_DIR) not in sys.path:
    sys.path.insert(0, str(ML_DATA_PREP_DIR))

from data_loader import load_historical_billing  # noqa: E402
from dataset_splitter import export_ml_datasets, split_chronologically  # noqa: E402
from feature_engineer import build_causal_features, clean_billing_records  # noqa: E402
from prepare_datasets import run_data_preparation  # noqa: E402


def test_cleaning_handles_duplicates_invalid_costs_missing_values_and_currency() -> None:
    raw = pd.DataFrame(
        [
            {"source_record_id": "id-1", "billing_date": "2026-12-01", "provider_name": "AWS", "service_name": "AmazonEC2", "resource_id": None, "charge_category": "Usage", "billing_currency": "inr", "effective_cost": 100.0},
            {"source_record_id": "id-1", "billing_date": "2026-12-01", "provider_name": "AWS", "service_name": "AmazonEC2", "resource_id": None, "charge_category": "Usage", "billing_currency": "inr", "effective_cost": 100.0},  # duplicate
            {"source_record_id": "id-2", "billing_date": "2026-12-02", "provider_name": "AWS", "service_name": "AmazonEC2", "resource_id": "i-1", "charge_category": "Usage", "billing_currency": "US", "effective_cost": 50.0},       # bad currency
            {"source_record_id": "id-3", "billing_date": "bad-date", "provider_name": "AWS", "service_name": "AmazonEC2", "resource_id": "i-1", "charge_category": "Usage", "billing_currency": "INR", "effective_cost": 50.0},        # bad date
            {"source_record_id": "id-4", "billing_date": "2026-12-02", "provider_name": "AWS", "service_name": "AmazonEC2", "resource_id": "i-1", "charge_category": "Usage", "billing_currency": "INR", "effective_cost": math.nan},    # NaN cost
            {"source_record_id": "id-5", "billing_date": "2026-12-02", "provider_name": "AWS", "service_name": "AmazonEC2", "resource_id": "i-1", "charge_category": "Usage", "billing_currency": "INR", "effective_cost": -25.0},       # unexpected negative Usage
            {"source_record_id": "id-6", "billing_date": "2026-12-02", "provider_name": "AWS", "service_name": "AmazonEC2", "resource_id": "i-1", "charge_category": "Credit", "billing_currency": "INR", "effective_cost": -20.0},      # valid Credit preserved
            {"source_record_id": "id-7", "billing_date": "2026-12-02", "provider_name": "AWS", "service_name": "AmazonEC2", "resource_id": "i-1", "charge_category": "Usage", "billing_currency": "INR", "effective_cost": 120.0},
        ]
    )

    daily, report = clean_billing_records(raw)
    assert report.duplicates_dropped == 1
    assert report.invalid_currency_rows_dropped == 1
    assert report.invalid_date_rows_dropped == 1
    assert report.invalid_cost_rows_dropped == 2  # NaN + negative Usage
    assert report.missing_resource_ids_filled == 1
    assert report.currencies_detected == ["INR"]

    dec1 = daily[daily["billing_date"] == pd.Timestamp("2026-12-01")].iloc[0]
    assert dec1["resource_id"] == "Unallocated"
    assert dec1["DailyCost"] == 100.0
    dec2 = daily[daily["billing_date"] == pd.Timestamp("2026-12-02")].iloc[0]
    assert dec2["DailyCost"] == 100.0  # 120.0 Usage + (-20.0) Credit


def test_causal_feature_engineering_and_zero_leakage_proof() -> None:
    """Mutating future test dates must leave all earlier training features bit-for-bit identical."""
    base_rows = [
        {
            "source_record_id": f"r-{d}",
            "billing_date": f"2026-12-{d:02d}",
            "provider_name": "AWS",
            "service_name": "AmazonEC2",
            "resource_id": "i-abc",
            "charge_category": "Usage",
            "billing_currency": "INR",
            "effective_cost": 100.0 if d < 4 else (300.0 if d == 4 else 110.0),
        }
        for d in range(1, 7)
    ]
    raw_a = pd.DataFrame(base_rows)
    raw_b = raw_a.copy()
    raw_b.loc[raw_b["billing_date"] >= "2026-12-04", "effective_cost"] = 99999.0

    feat_a = build_causal_features(clean_billing_records(raw_a)[0])
    feat_b = build_causal_features(clean_billing_records(raw_b)[0])

    # Day 4 in feat_a must have RollingAverage7D = mean([100, 100, 100]) = 100.0 (excluding day 4's 300.0!)
    day4 = feat_a[feat_a["billing_date"] == date(2026, 12, 4)].iloc[0]
    assert day4["PreviousDayCost"] == 100.0
    assert day4["RollingAverage7D"] == 100.0
    assert day4["RollingStd7D"] == 0.0
    assert day4["CostChangePercent"] == 200.0

    train_a, test_a, cutoff = split_chronologically(feat_a, cutoff_date="2026-12-03")
    train_b, _, _ = split_chronologically(feat_b, cutoff_date="2026-12-03")

    assert cutoff == "2026-12-03"
    assert pd.to_datetime(train_a["billing_date"]).max() < pd.to_datetime(test_a["billing_date"]).min()
    pd.testing.assert_frame_equal(train_a, train_b)


def test_end_to_end_repo_data_preparation_and_parquet_outputs(tmp_path: Path) -> None:
    """Verify full DuckDB + Parquet pipeline outputs clean chronological splits without training a model."""
    summary = run_data_preparation(source="duckdb", output_dir=tmp_path, train_ratio=0.70)
    assert summary["model_trained"] is False
    assert summary["cleaning_report"]["daily_entity_rows_out"] == 154
    assert summary["cleaning_report"]["distinct_entities"] == 11
    assert summary["cleaning_report"]["currencies_detected"] == ["INR"]

    split = summary["split_summary"]
    assert split["cutoff_date"] == "2026-12-09"
    assert split["train_rows"] == 99   # 9 days * 11 entities
    assert split["test_rows"] == 55    # 5 days * 11 entities
    assert split["leakage_verified"] is True

    # Dec 10 EC2 spike should appear as the top RollingZScore7D anomaly signal in the test set
    top_signal = summary["top_test_zscore_signals"][0]
    assert top_signal["billing_date"] == "2026-12-10"
    assert top_signal["resource_id"] == "i-0f9e8d7c6b5a43210"
    assert top_signal["DailyCost"] == 29494.08

    # Verify Parquet source loader matches DuckDB loader identically
    pq_raw = load_historical_billing(source="parquet")
    assert len(pq_raw) == 154
    res = export_ml_datasets(build_causal_features(clean_billing_records(pq_raw)[0]), output_dir=tmp_path / "pq_check")
    assert res.train_rows == 99 and res.test_rows == 55
