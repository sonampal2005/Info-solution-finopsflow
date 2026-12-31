"""FinOpsFlow Isolation Forest Anomaly Detection Package."""

from pathlib import Path
import sys

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from evaluator import evaluate_model  # noqa: E402
from isolation_forest_detector import IsolationForestConfig, SpendAnomalyDetector  # noqa: E402
from model_config import (  # noqa: E402
    DEFAULT_CONTAMINATION,
    DEFAULT_EVALUATION_REPORT_PATH,
    DEFAULT_MODEL_PATH,
    DEFAULT_N_ESTIMATORS,
    DEFAULT_PREDICTIONS_PATH,
    DEFAULT_RANDOM_STATE,
    MODEL_FEATURE_COLUMNS,
)
from train_and_evaluate import run_training_and_evaluation  # noqa: E402

__all__ = [
    "DEFAULT_CONTAMINATION",
    "DEFAULT_EVALUATION_REPORT_PATH",
    "DEFAULT_MODEL_PATH",
    "DEFAULT_N_ESTIMATORS",
    "DEFAULT_PREDICTIONS_PATH",
    "DEFAULT_RANDOM_STATE",
    "IsolationForestConfig",
    "MODEL_FEATURE_COLUMNS",
    "SpendAnomalyDetector",
    "evaluate_model",
    "run_training_and_evaluation",
]
