"""
FinOpsFlow — Day 3 (Task 2): Reusable Parquet Billing Reader.

Uses PyArrow (`pyarrow.parquet`) to inspect Parquet footer metadata/schema
and load Parquet billing files into a StructuredDataset with validation.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import pyarrow as pa
import pyarrow.parquet as pq

from ingestion.csv_reader import StructuredDataset


class InvalidParquetError(ValueError):
    """Raised when a file is not a valid Parquet file or contains no data."""


@dataclass(frozen=True)
class ParquetMetadataInfo:
    """Lightweight metadata extracted from a Parquet file footer."""

    file_name: str
    num_rows: int
    num_columns: int
    num_row_groups: int
    created_by: str
    arrow_schema: dict[str, str]


def _open_parquet_file(file_path: str | Path) -> tuple[Path, pq.ParquetFile]:
    """Validate file existence and open a PyArrow ParquetFile handle."""
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Parquet file not found: {path}")

    try:
        pf = pq.ParquetFile(path)
    except (pa.ArrowInvalid, pa.ArrowIOError, OSError) as exc:
        raise InvalidParquetError(f"Invalid or corrupted Parquet file '{path}': {exc}") from exc

    return path, pf


def inspect_parquet_metadata(file_path: str | Path) -> ParquetMetadataInfo:
    """
    Read only the Parquet footer metadata and Arrow schema without loading row data.

    Args:
        file_path: Path to the target Parquet file.

    Raises:
        FileNotFoundError: If file_path does not exist.
        InvalidParquetError: If the file is not a valid Parquet file.
    """
    path, pf = _open_parquet_file(file_path)
    meta = pf.metadata
    schema = pf.schema_arrow

    return ParquetMetadataInfo(
        file_name=path.name,
        num_rows=meta.num_rows,
        num_columns=meta.num_columns,
        num_row_groups=meta.num_row_groups,
        created_by=meta.created_by or "unknown",
        arrow_schema={field.name: str(field.type) for field in schema},
    )


def read_parquet_file(
    file_path: str | Path,
    columns: list[str] | None = None,
) -> StructuredDataset:
    """
    Read a Parquet billing file into a StructuredDataset.

    Args:
        file_path: Path to the target Parquet file.
        columns: Optional subset of column names to read (column projection).

    Raises:
        FileNotFoundError: If file_path does not exist.
        InvalidParquetError: If the file is corrupt, empty, or requested columns fail.
    """
    path, pf = _open_parquet_file(file_path)

    if pf.metadata.num_columns == 0:
        raise InvalidParquetError(f"Parquet file contains no columns: {path}")

    if pf.metadata.num_rows == 0:
        raise InvalidParquetError(f"Parquet file contains 0 data rows: {path}")

    try:
        table = pf.read(columns=columns)
    except (pa.ArrowInvalid, KeyError, ValueError, OSError) as exc:
        raise InvalidParquetError(f"Failed reading Parquet data from '{path}': {exc}") from exc

    df = table.to_pandas()

    return StructuredDataset(
        file_name=path.name,
        file_path=path.resolve(),
        file_format="parquet",
        dataframe=df,
        total_records=len(df),
        total_columns=len(df.columns),
        column_names=df.columns.tolist(),
        dtypes={col: str(dtype) for col, dtype in df.dtypes.items()},
    )


def iter_parquet_batches(
    file_path: str | Path,
    batch_size: int = 50_000,
    columns: list[str] | None = None,
) -> Iterator[pa.RecordBatch]:
    """
    Stream a large Parquet billing file as Apache Arrow RecordBatch objects.

    Avoids loading the entire dataset into memory and supports column projection.

    Args:
        file_path: Path to the target Parquet file.
        batch_size: Maximum number of rows per RecordBatch.
        columns: Optional subset of column names to stream.

    Raises:
        ValueError: If batch_size <= 0.
        FileNotFoundError: If file_path does not exist.
        InvalidParquetError: If the file is empty, corrupt, or fails batch iteration.
    """
    if batch_size <= 0:
        raise ValueError(f"batch_size must be positive, got {batch_size}")

    path, pf = _open_parquet_file(file_path)

    if pf.metadata.num_columns == 0:
        raise InvalidParquetError(f"Parquet file contains no columns: {path}")

    if pf.metadata.num_rows == 0:
        raise InvalidParquetError(f"Parquet file contains 0 data rows: {path}")

    try:
        for batch in pf.iter_batches(batch_size=batch_size, columns=columns):
            yield batch
    except (pa.ArrowInvalid, KeyError, ValueError, OSError) as exc:
        raise InvalidParquetError(f"Failed streaming Parquet batches from '{path}': {exc}") from exc
