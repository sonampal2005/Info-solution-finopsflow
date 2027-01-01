"""
FinOpsFlow: Backend Configuration & Path Resolution.

Loads environment variables (including webhook URLs, secrets, and alert thresholds)
and ensures `data-engine/` and `ml-engine/` modules are importable.
"""

import os
from pathlib import Path
import sys

from dotenv import load_dotenv


REPO_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(REPO_ROOT / ".env")

DATA_ENGINE_DIR = REPO_ROOT / "data-engine"
ML_ANOMALY_DIR = REPO_ROOT / "ml-engine" / "anomaly_detection"
ML_DATA_PREP_DIR = REPO_ROOT / "ml-engine" / "data_prep"

for _extra_dir in (ML_DATA_PREP_DIR, ML_ANOMALY_DIR, DATA_ENGINE_DIR):
    _dir_str = str(_extra_dir)
    if _dir_str in sys.path:
        sys.path.remove(_dir_str)
    sys.path.insert(0, _dir_str)

DEFAULT_DUCKDB_PATH = Path(
    os.getenv("FINOPS_DUCKDB_PATH", str(REPO_ROOT / "data" / "finops.duckdb"))
)

DEFAULT_ANOMALY_MODEL_PATH = Path(
    os.getenv(
        "FINOPS_ANOMALY_MODEL_PATH",
        str(REPO_ROOT / "data" / "standardized" / "ml" / "models" / "isolation_forest_spend.joblib"),
    )
)

DEFAULT_ML_DATA_DIR = Path(
    os.getenv("FINOPS_ML_DATA_DIR", str(REPO_ROOT / "data" / "standardized" / "ml"))
)

# Alerting & Webhook settings (loaded strictly from environment variables)
def get_webhook_settings() -> dict[str, object]:
    """Read current webhook and alert threshold settings from environment variables."""
    severities_raw = os.getenv("FINOPS_ALERT_SEVERITIES", "critical,high")
    severities = tuple(s.strip().lower() for s in severities_raw.split(",") if s.strip())
    return {
        "webhook_url": os.getenv("FINOPS_WEBHOOK_URL", "").strip() or None,
        "webhook_secret": os.getenv("FINOPS_WEBHOOK_SECRET", "").strip() or None,
        "webhook_timeout_seconds": float(os.getenv("FINOPS_WEBHOOK_TIMEOUT_SECONDS", "5.0")),
        "alert_min_score": float(os.getenv("FINOPS_ALERT_MIN_SCORE", "0.03")),
        "alert_min_daily_cost": float(os.getenv("FINOPS_ALERT_MIN_DAILY_COST", "5000.0")),
        "alert_severities": severities or ("critical", "high"),
    }


ALLOWED_CORS_ORIGINS: list[str] = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
]
