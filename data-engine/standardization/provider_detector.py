"""
FinOpsFlow — Day 12 (Task 1): Provider Detector for FOCUS Standardization.

Identifies cloud billing providers ('AWS' or 'Azure') from DataFrames or
processed CSV/Parquet files by reusing Day 3's signature detection rules
(`ingestion.ingestion_service.detect_provider`) without duplicating column maps.
"""

from pathlib import Path
import sys

import pandas as pd

DATA_ENGINE_DIR = Path(__file__).resolve().parents[1]
_data_engine_str = str(DATA_ENGINE_DIR)
if not sys.path or sys.path[0] != _data_engine_str:
    if _data_engine_str in sys.path:
        sys.path.remove(_data_engine_str)
    sys.path.insert(0, _data_engine_str)

from ingestion.file_detector import detect_file_format
from ingestion.ingestion_service import detect_provider, ingest_billing_file
from ingestion.parquet_reader import inspect_parquet_metadata
from validation.schema_validator import UnsupportedProviderError


SUPPORTED_PROVIDERS: dict[str, str] = {
    "aws": "AWS",
    "azure": "Azure",
}


def normalize_provider_name(provider_name: str) -> str:
    """Normalize provider aliases (e.g., 'aws' -> 'AWS') or raise UnsupportedProviderError."""
    key = provider_name.strip().lower()
    if key not in SUPPORTED_PROVIDERS:
        supported = ", ".join(sorted(SUPPORTED_PROVIDERS.values()))
        raise UnsupportedProviderError(
            f"Unsupported provider '{provider_name}'. Supported providers: {supported}"
        )
    return SUPPORTED_PROVIDERS[key]


def detect_provider_from_columns(
    column_names: list[str],
    explicit_provider: str | None = None,
) -> str:
    """
    Resolve provider from an explicit override or by inspecting column signatures.

    Raises:
        UnsupportedProviderError: If provider cannot be identified or is unsupported.
    """
    if explicit_provider is not None:
        return normalize_provider_name(explicit_provider)

    detected = detect_provider(column_names)
    if detected == "Unknown":
        raise UnsupportedProviderError(
            f"Unable to identify cloud provider from columns: {column_names}"
        )
    return normalize_provider_name(detected)


def detect_provider_from_dataframe(
    df: pd.DataFrame,
    explicit_provider: str | None = None,
) -> str:
    """Identify provider from a Pandas DataFrame's columns."""
    return detect_provider_from_columns(df.columns.tolist(), explicit_provider=explicit_provider)


def detect_provider_from_file(
    file_path: str | Path,
    explicit_provider: str | None = None,
) -> str:
    """
    Identify provider from a Parquet footer schema or CSV header without unnecessary full reads.
    """
    if explicit_provider is not None:
        return normalize_provider_name(explicit_provider)

    path = Path(file_path)
    fmt = detect_file_format(path, check_exists=True)
    if fmt == "parquet":
        meta = inspect_parquet_metadata(path)
        return detect_provider_from_columns(list(meta.arrow_schema.keys()))

    res = ingest_billing_file(path, raise_on_error=True)
    assert res.dataset is not None
    return detect_provider_from_columns(res.dataset.column_names)
