"""
FinOpsFlow: Backend Configuration & Path Resolution.

Ensures `data-engine/` is importable so FastAPI reuses the DuckDB connection
utilities (`database.duckdb_connection`) without duplicating database logic.
"""

import os
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_ENGINE_DIR = REPO_ROOT / "data-engine"

_data_engine_str = str(DATA_ENGINE_DIR)
if not sys.path or sys.path[0] != _data_engine_str:
    if _data_engine_str in sys.path:
        sys.path.remove(_data_engine_str)
    sys.path.insert(0, _data_engine_str)

DEFAULT_DUCKDB_PATH = Path(
    os.getenv("FINOPS_DUCKDB_PATH", str(REPO_ROOT / "data" / "finops.duckdb"))
)

ALLOWED_CORS_ORIGINS: list[str] = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
]
