"""
FinOpsFlow: Model Configuration and Validation Guards for Spend Anomaly Detection.

Centralizes feature selection, Isolation Forest hyperparameters, artifact paths,
and strict chronological leakage assertions.
"""

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ML_DATA_DIR = REPO_ROOT / "data" / "standardized" / "ml"
DEFAULT_MODEL_PATH = DEFAULT_ML_DATA_DIR / "models" / "isolation_forest_spend.joblib"
DEFAULT_PREDICTIONS_PATH = DEFAULT_ML_DATA_DIR / "anomaly_predictions.parquet"
DEFAULT_EVALUATION_REPORT_PATH = DEFAULT_ML_DATA_DIR / "anomaly_evaluation_report.json"

# Relative deviation + spend magnitude features keep the detector immune to
# post-spike 7-day rolling window carryover across heterogeneous AWS/Azure services.
MODEL_FEATURE_COLUMNS: tuple[str, ...] = (
    "DailyCost",
    "CostChangePercent",
    "RollingZScore7D",
)

IDENTITY_COLUMNS: tuple[str, ...] = (
    "billing_date",
    "provider_name",
    "service_name",
    "resource_id",
    "billing_currency",
)

DEFAULT_CONTAMINATION: float = 0.02
DEFAULT_N_ESTIMATORS: int = 200
DEFAULT_MAX_SAMPLES: str | int = "auto"
DEFAULT_RANDOM_STATE: int = 42


def validate_feature_matrix(df: pd.DataFrame, feature_columns: Iterable[str]) -> pd.DataFrame:
    """Ensure required ML features exist, are numeric, and contain no NaN or Inf values."""
    if df.empty:
        raise ValueError("Input feature DataFrame is empty.")

    cols = list(feature_columns)
    missing = [col for col in cols if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required model feature column(s): {missing}")

    matrix = df[cols].apply(pd.to_numeric, errors="coerce")
    if matrix.isna().any().any():
        bad_cols = matrix.columns[matrix.isna().any()].tolist()
        raise ValueError(f"Non-numeric or NaN values found in feature column(s): {bad_cols}")

    arr = matrix.to_numpy(dtype="float64")
    if not np.isfinite(arr).all():
        raise ValueError("Infinite values detected in model feature matrix.")

    return matrix.astype("float64")


def assert_chronological_no_leakage(train_df: pd.DataFrame, test_df: pd.DataFrame) -> tuple[str, str, str, str]:
    """
    Verify strictly chronological train/test separation (`max(train_date) < min(test_date)`).

    Prevents future spending behavior from leaking into model fitting or scaling.
    """
    if train_df.empty or test_df.empty:
        raise ValueError("Both train_df and test_df must be non-empty for leakage verification.")
    if "billing_date" not in train_df.columns or "billing_date" not in test_df.columns:
        raise ValueError("Both train_df and test_df must contain 'billing_date'.")

    train_dates = pd.to_datetime(train_df["billing_date"]).dt.date
    test_dates = pd.to_datetime(test_df["billing_date"]).dt.date

    train_min, train_max = train_dates.min(), train_dates.max()
    test_min, test_max = test_dates.min(), test_dates.max()

    if train_max >= test_min:
        raise ValueError(
            f"Temporal data leakage detected: max train date ({train_max}) >= min test date ({test_min})."
        )

    return train_min.isoformat(), train_max.isoformat(), test_min.isoformat(), test_max.isoformat()
