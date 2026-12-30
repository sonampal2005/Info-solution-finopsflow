"""FinOpsFlow ML Data Preparation & Feature Engineering Package."""

from pathlib import Path
import sys

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from data_loader import load_historical_billing  # noqa: E402
from dataset_splitter import export_ml_datasets, split_chronologically  # noqa: E402
from feature_engineer import (  # noqa: E402
    ML_FEATURE_COLUMNS,
    build_causal_features,
    clean_billing_records,
)
from prepare_datasets import run_data_preparation  # noqa: E402

__all__ = [
    "ML_FEATURE_COLUMNS",
    "build_causal_features",
    "clean_billing_records",
    "export_ml_datasets",
    "load_historical_billing",
    "run_data_preparation",
    "split_chronologically",
]
