"""
FinOpsFlow: End-to-End Isolation Forest Training, Scoring & Evaluation Pipeline.

Loads prepared chronological Parquet splits, fits the Isolation Forest strictly
on historical training data, persists the trained model via `joblib`, predicts
normal/anomalous records with anomaly scores while preserving AWS/Azure metadata,
and exports scored Parquet + JSON evaluation reports.
"""

import argparse
import json
from pathlib import Path
import sys
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_ENGINE_DIR = REPO_ROOT / "data-engine"
ML_ANOMALY_DIR = Path(__file__).resolve().parent

for _p in (str(ML_ANOMALY_DIR), str(DATA_ENGINE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from ingestion.parquet_reader import read_parquet_file  # noqa: E402
from processing.parquet_writer import write_parquet_file  # noqa: E402

from evaluator import evaluate_model  # noqa: E402
from isolation_forest_detector import IsolationForestConfig, SpendAnomalyDetector  # noqa: E402
from model_config import (  # noqa: E402
    DEFAULT_CONTAMINATION,
    DEFAULT_EVALUATION_REPORT_PATH,
    DEFAULT_ML_DATA_DIR,
    DEFAULT_MODEL_PATH,
    DEFAULT_N_ESTIMATORS,
    DEFAULT_PREDICTIONS_PATH,
    DEFAULT_RANDOM_STATE,
    MODEL_FEATURE_COLUMNS,
    assert_chronological_no_leakage,
)


def run_training_and_evaluation(
    ml_data_dir: str | Path = DEFAULT_ML_DATA_DIR,
    model_path: str | Path = DEFAULT_MODEL_PATH,
    predictions_path: str | Path = DEFAULT_PREDICTIONS_PATH,
    report_path: str | Path = DEFAULT_EVALUATION_REPORT_PATH,
    contamination: float | str = DEFAULT_CONTAMINATION,
    n_estimators: int = DEFAULT_N_ESTIMATORS,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> dict[str, Any]:
    """Execute Isolation Forest training, model persistence, scoring, and evaluation."""
    data_dir = Path(ml_data_dir)
    train_pq = data_dir / "train_spend_features.parquet"
    test_pq = data_dir / "test_spend_features.parquet"

    if not train_pq.exists() or not test_pq.exists():
        raise FileNotFoundError(
            f"Prepared ML datasets not found in '{data_dir}'. Run ml-engine/data_prep/prepare_datasets.py first."
        )

    train_df = read_parquet_file(train_pq).dataframe
    test_df = read_parquet_file(test_pq).dataframe

    train_min, train_max, test_min, test_max = assert_chronological_no_leakage(train_df, test_df)

    config = IsolationForestConfig(
        feature_columns=MODEL_FEATURE_COLUMNS,
        contamination=contamination,
        n_estimators=n_estimators,
        random_state=random_state,
    )
    detector = SpendAnomalyDetector(config).fit(train_df, validate_against_df=test_df)

    saved_model_path = detector.save(model_path)
    reloaded_detector = SpendAnomalyDetector.load(saved_model_path)

    train_scored = reloaded_detector.predict(train_df)
    train_scored["dataset_split"] = "train"
    test_scored = reloaded_detector.predict(test_df)
    test_scored["dataset_split"] = "test"

    combined_scored = (
        pd.concat([train_scored, test_scored], ignore_index=True)
        .sort_values(["billing_date", "provider_name", "service_name", "resource_id"])
        .reset_index(drop=True)
    )

    parquet_result = write_parquet_file(
        combined_scored,
        predictions_path,
        compression="snappy",
        verify=True,
    )

    evaluation = evaluate_model(
        train_scored=train_scored,
        test_scored=test_scored,
        train_df=train_df,
        test_df=test_df,
        config=config,
    )

    summary: dict[str, Any] = {
        "status": "trained_and_evaluated",
        "algorithm": "IsolationForest",
        "scaler": "RobustScaler",
        "leakage_verified": True,
        "train_date_range": [train_min, train_max],
        "test_date_range": [test_min, test_max],
        "model_config": config.to_dict(),
        "artifacts": {
            "model_joblib_path": str(saved_model_path),
            "predictions_parquet_path": parquet_result.output_path,
            "predictions_rows_written": parquet_result.rows_written,
            "evaluation_report_path": str(Path(report_path)),
        },
        "evaluation": evaluation,
    }

    rep_file = Path(report_path)
    rep_file.parent.mkdir(parents=True, exist_ok=True)
    rep_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and evaluate Isolation Forest spend anomaly model")
    parser.add_argument("--ml-data-dir", default=str(DEFAULT_ML_DATA_DIR))
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--predictions-path", default=str(DEFAULT_PREDICTIONS_PATH))
    parser.add_argument("--report-path", default=str(DEFAULT_EVALUATION_REPORT_PATH))
    parser.add_argument("--contamination", type=float, default=DEFAULT_CONTAMINATION)
    parser.add_argument("--n-estimators", type=int, default=DEFAULT_N_ESTIMATORS)
    parser.add_argument("--random-state", type=int, default=DEFAULT_RANDOM_STATE)
    args = parser.parse_args()

    result = run_training_and_evaluation(
        ml_data_dir=args.ml_data_dir,
        model_path=args.model_path,
        predictions_path=args.predictions_path,
        report_path=args.report_path,
        contamination=args.contamination,
        n_estimators=args.n_estimators,
        random_state=args.random_state,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
