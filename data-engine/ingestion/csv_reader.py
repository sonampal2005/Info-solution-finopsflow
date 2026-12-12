"""
FinOpsFlow — Day 3 (Task 1): Reusable CSV Billing Reader.

Provides structured CSV loading with clear validation and error handling
for raw cloud billing exports (AWS CUR, Azure Billing, etc.).
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Mapping

import pandas as pd


class InvalidCSVError(ValueError):
    """Raised when a CSV file is empty, malformed, or unreadable as valid CSV."""


@dataclass(frozen=True)
class StructuredDataset:
    """Container holding an ingested DataFrame alongside basic structural metadata."""

    file_name: str
    file_path: Path
    file_format: str
    dataframe: pd.DataFrame
    total_records: int
    total_columns: int
    column_names: list[str]
    dtypes: dict[str, str]


def _validate_csv_path(file_path: str | Path) -> Path:
    """Resolve and verify that the target CSV file exists."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"CSV file not found: {path}")
    return path


def read_csv_file(
    file_path: str | Path,
    dtype_overrides: Mapping[str, str] | None = None,
    encoding: str = "utf-8",
) -> StructuredDataset:
    """
    Read a CSV billing file and return a StructuredDataset.

    Args:
        file_path: Path to the target CSV file.
        dtype_overrides: Optional column-to-dtype mapping (e.g. keeping IDs as strings).
        encoding: File text encoding (defaults to 'utf-8').

    Raises:
        FileNotFoundError: If file_path does not exist or is not a file.
        InvalidCSVError: If the file is empty, has no data rows, or fails CSV parsing.
    """
    path = _validate_csv_path(file_path)

    try:
        df = pd.read_csv(
            path,
            dtype=dict(dtype_overrides) if dtype_overrides else None,
            encoding=encoding,
        )
    except pd.errors.EmptyDataError as exc:
        raise InvalidCSVError(f"CSV file is empty (no columns/headers): {path}") from exc
    except (pd.errors.ParserError, UnicodeDecodeError, OSError) as exc:
        raise InvalidCSVError(f"Invalid or unreadable CSV file '{path}': {exc}") from exc

    if df.columns.empty:
        raise InvalidCSVError(f"CSV file contains no columns: {path}")

    if df.empty:
        raise InvalidCSVError(f"CSV file contains headers but 0 data rows: {path}")

    return StructuredDataset(
        file_name=path.name,
        file_path=path.resolve(),
        file_format="csv",
        dataframe=df,
        total_records=len(df),
        total_columns=len(df.columns),
        column_names=df.columns.tolist(),
        dtypes={col: str(dtype) for col, dtype in df.dtypes.items()},
    )


def iter_csv_chunks(
    file_path: str | Path,
    chunk_size: int = 50_000,
    dtype_overrides: Mapping[str, str] | None = None,
    encoding: str = "utf-8",
) -> Iterator[pd.DataFrame]:
    """
    Stream a large CSV billing file in fixed-size DataFrame chunks.

    Only `chunk_size` rows are held in memory at once instead of loading the entire file.

    Args:
        file_path: Path to the target CSV file.
        chunk_size: Maximum number of rows per yielded DataFrame chunk.
        dtype_overrides: Optional column-to-dtype mapping.
        encoding: File text encoding (defaults to 'utf-8').

    Raises:
        ValueError: If chunk_size <= 0.
        FileNotFoundError: If file_path does not exist.
        InvalidCSVError: If the CSV is empty or fails parsing.
    """
    if chunk_size <= 0:
        raise ValueError(f"chunk_size must be positive, got {chunk_size}")

    path = _validate_csv_path(file_path)

    try:
        reader = pd.read_csv(
            path,
            chunksize=chunk_size,
            dtype=dict(dtype_overrides) if dtype_overrides else None,
            encoding=encoding,
        )
        yielded_any = False
        for chunk in reader:
            if not chunk.empty:
                yielded_any = True
                yield chunk
    except pd.errors.EmptyDataError as exc:
        raise InvalidCSVError(f"CSV file is empty (no columns/headers): {path}") from exc
    except (pd.errors.ParserError, UnicodeDecodeError, OSError) as exc:
        raise InvalidCSVError(f"Invalid or unreadable CSV file '{path}': {exc}") from exc

    if not yielded_any:
        raise InvalidCSVError(f"CSV file contains headers but 0 data rows: {path}")
