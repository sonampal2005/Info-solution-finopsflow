"""
FinOpsFlow: End-to-End ML Anomaly Data Preparation Pipeline.

Prepares clean, leakage-free historical cloud spend features and chronological
train/test Parquet datasets for downstream Isolation Forest training.
Does NOT train any ML model during data preparation.
"""

import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
ML_DATA_PREP_DIR = Path(__file__).resolve().parent
if str(ML_DATA_PREP_DIR) not in sys.path:
    sys.path.insert(0, str(ML_DATA_PREP_DIR))

from data_loader import load_historical_billing  # noqa: E402
from dataset_splitter import DEFAULT_ML_DATA_DIR, export_ml_datasets  # noqa: E402
from feature_engineer import (  # noqa: E402
    ENTITY_KEY_COLUMNS,
    ML_FEATURE_COLUMNS,
    build_causal_features,
    clean_billing_records,
)


def run_data_preparation(
    source: str = "duckdb",
    output_dir: str | Path = DEFAULT_ML_DATA_DIR,
    train_ratio: float = 0.70,
    cutoff_date: str | None = None,
) -> dict[str, object]:
    """Execute historical billing loading, cleaning, causal feature creation, and Parquet split."""
    raw_df = load_historical_billing(source=source)
    daily_df, cleaning_report = clean_billing_records(raw_df)
    features_df = build_causal_features(daily_df)

    split_res = export_ml_datasets(
        features_df=features_df,
        output_dir=output_dir,
        train_ratio=train_ratio,
        cutoff_date=cutoff_date,
    )

    out_dir = Path(output_dir)
    metadata_path = out_dir / "dataset_metadata.json"

    top_z_test = (
        split_res.test_df.sort_values("RollingZScore7D", ascending=False)
        .head(3)[["billing_date", "provider_name", "service_name", "resource_id", "DailyCost", "RollingAverage7D", "CostChangePercent", "RollingZScore7D"]]
        .assign(billing_date=lambda d: d["billing_date"].astype(str))
        .to_dict(orient="records")
    )

    summary: dict[str, object] = {
        "status": "prepared_ready_for_training",
        "model_trained": False,
        "source": source,
        "entity_columns": list(ENTITY_KEY_COLUMNS),
        "feature_columns": list(ML_FEATURE_COLUMNS),
        "cleaning_report": cleaning_report.to_dict(),
        "split_summary": split_res.to_metadata_dict(),
        "top_test_zscore_signals": top_z_test,
        "metadata_json_path": str(metadata_path),
    }
    metadata_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare ML anomaly detection Parquet datasets")
    parser.add_argument("--source", choices=["duckdb", "parquet"], default="duckdb")
    parser.add_argument("--output-dir", default=str(DEFAULT_ML_DATA_DIR))
    parser.add_argument("--train-ratio", type=float, default=0.70)
    parser.add_argument("--cutoff-date", default=None)
    args = parser.parse_args()

    result = run_data_preparation(
        source=args.source,
        output_dir=args.output_dir,
        train_ratio=args.train_ratio,
        cutoff_date=args.cutoff_date,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
