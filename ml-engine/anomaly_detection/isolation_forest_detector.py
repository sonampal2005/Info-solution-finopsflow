"""
FinOpsFlow: Scikit-learn Isolation Forest Detector for Multi-Cloud Spend Anomalies.

Fits a `RobustScaler` + `IsolationForest` pipeline exclusively on historical
training features, predicts normal (`1`) vs. anomalous (`-1`) spend records,
computes anomaly severity scores, preserves AWS/Azure FOCUS dimensions, and
supports versioned `joblib` persistence for downstream inference.
"""

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import RobustScaler

from model_config import (
    DEFAULT_CONTAMINATION,
    DEFAULT_MAX_SAMPLES,
    DEFAULT_N_ESTIMATORS,
    DEFAULT_RANDOM_STATE,
    MODEL_FEATURE_COLUMNS,
    assert_chronological_no_leakage,
    validate_feature_matrix,
)


MODEL_ARTIFACT_VERSION = "1.0"


@dataclass(frozen=True)
class IsolationForestConfig:
    """Configuration for the Isolation Forest cloud spend anomaly detector."""

    feature_columns: tuple[str, ...] = MODEL_FEATURE_COLUMNS
    contamination: float | str = DEFAULT_CONTAMINATION
    n_estimators: int = DEFAULT_N_ESTIMATORS
    max_samples: str | int = DEFAULT_MAX_SAMPLES
    random_state: int = DEFAULT_RANDOM_STATE

    def validate(self) -> None:
        if not self.feature_columns:
            raise ValueError("feature_columns must contain at least one feature.")
        if isinstance(self.contamination, str):
            if self.contamination != "auto":
                raise ValueError(f"Unsupported string contamination '{self.contamination}'; expected 'auto'.")
        else:
            if not (0.0 < float(self.contamination) <= 0.5):
                raise ValueError(f"contamination must be in (0.0, 0.5], got {self.contamination}.")
        if self.n_estimators < 10:
            raise ValueError(f"n_estimators must be >= 10, got {self.n_estimators}.")

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["feature_columns"] = list(self.feature_columns)
        return payload


def _classify_severity(is_anomaly: bool, anomaly_score: float, zscore: float) -> str:
    """Assign human-readable alert tier to a scored spend record."""
    if not is_anomaly:
        return "normal"
    if anomaly_score >= 0.08 or abs(zscore) >= 10.0:
        return "critical"
    if anomaly_score >= 0.03 or abs(zscore) >= 3.0:
        return "high"
    return "medium"


class SpendAnomalyDetector:
    """Leakage-safe Isolation Forest wrapper preserving cloud provider and service context."""

    def __init__(self, config: IsolationForestConfig | None = None) -> None:
        self.config = config or IsolationForestConfig()
        self.config.validate()
        self.pipeline: Pipeline | None = None
        self.train_date_range: tuple[str, str] | None = None
        self.train_rows: int = 0
        self.trained_at_utc: str | None = None

    def fit(
        self,
        train_df: pd.DataFrame,
        validate_against_df: pd.DataFrame | None = None,
    ) -> "SpendAnomalyDetector":
        """
        Fit scaler and Isolation Forest strictly on historical `train_df`.

        If `validate_against_df` is provided, verifies `max(train_date) < min(test_date)`
        before fitting to prevent temporal data leakage.
        """
        if validate_against_df is not None:
            train_min, train_max, _, _ = assert_chronological_no_leakage(train_df, validate_against_df)
        else:
            if train_df.empty:
                raise ValueError("train_df must not be empty.")
            if "billing_date" in train_df.columns:
                dates = pd.to_datetime(train_df["billing_date"]).dt.date
                train_min, train_max = dates.min().isoformat(), dates.max().isoformat()
            else:
                train_min, train_max = "unknown", "unknown"

        x_train = validate_feature_matrix(train_df, self.config.feature_columns)

        pipeline = Pipeline(
            steps=[
                ("scaler", RobustScaler()),
                (
                    "isolation_forest",
                    IsolationForest(
                        n_estimators=self.config.n_estimators,
                        contamination=self.config.contamination,
                        max_samples=self.config.max_samples,
                        random_state=self.config.random_state,
                        n_jobs=1,
                    ),
                ),
            ]
        )
        pipeline.fit(x_train)

        self.pipeline = pipeline
        self.train_date_range = (train_min, train_max)
        self.train_rows = len(train_df)
        self.trained_at_utc = datetime.now(timezone.utc).isoformat()
        return self

    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Predict normal (`1`) vs. anomalous (`-1`) records and attach anomaly scores.

        Preserves all input columns (`provider_name`, `service_name`, `resource_id`,
        `billing_currency`, `billing_date`, and engineered features).
        """
        if self.pipeline is None:
            raise RuntimeError("SpendAnomalyDetector must be fitted or loaded before calling predict().")

        x_eval = validate_feature_matrix(df, self.config.feature_columns)

        labels = self.pipeline.predict(x_eval).astype("int64")
        decision_scores = self.pipeline.decision_function(x_eval).astype("float64")
        raw_samples = self.pipeline.score_samples(x_eval).astype("float64")
        anomaly_scores = -decision_scores

        scored = df.copy().reset_index(drop=True)
        scored["anomaly_label"] = labels
        scored["is_anomaly"] = labels == -1
        scored["decision_score"] = np.round(decision_scores, 6)
        scored["anomaly_score"] = np.round(anomaly_scores, 6)
        scored["raw_score_sample"] = np.round(raw_samples, 6)

        zscores = (
            pd.to_numeric(scored["RollingZScore7D"], errors="coerce").fillna(0.0).to_numpy()
            if "RollingZScore7D" in scored.columns
            else np.zeros(len(scored), dtype="float64")
        )
        scored["severity"] = [
            _classify_severity(bool(flag), float(score), float(z))
            for flag, score, z in zip(scored["is_anomaly"], scored["anomaly_score"], zscores)
        ]
        return scored

    def save(self, model_path: str | Path) -> Path:
        """Persist fitted pipeline and metadata using `joblib`."""
        if self.pipeline is None:
            raise RuntimeError("Cannot save an unfitted SpendAnomalyDetector.")

        out_path = Path(model_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        bundle = {
            "artifact_version": MODEL_ARTIFACT_VERSION,
            "config": self.config.to_dict(),
            "pipeline": self.pipeline,
            "train_date_range": self.train_date_range,
            "train_rows": self.train_rows,
            "trained_at_utc": self.trained_at_utc,
        }
        joblib.dump(bundle, out_path)
        return out_path

    @classmethod
    def load(cls, model_path: str | Path) -> "SpendAnomalyDetector":
        """Reload a persisted `SpendAnomalyDetector` artifact from disk."""
        in_path = Path(model_path)
        if not in_path.exists():
            raise FileNotFoundError(f"Saved anomaly model not found at '{in_path}'.")

        bundle = joblib.load(in_path)
        cfg_dict = dict(bundle["config"])
        cfg_dict["feature_columns"] = tuple(cfg_dict["feature_columns"])
        detector = cls(config=IsolationForestConfig(**cfg_dict))
        detector.pipeline = bundle["pipeline"]
        detector.train_date_range = tuple(bundle["train_date_range"]) if bundle.get("train_date_range") else None
        detector.train_rows = int(bundle.get("train_rows", 0))
        detector.trained_at_utc = bundle.get("trained_at_utc")
        return detector
