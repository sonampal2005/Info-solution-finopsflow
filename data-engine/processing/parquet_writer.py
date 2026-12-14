"""
FinOpsFlow — Day 5 (Task 4): PyArrow Parquet Writer & Verifier.

Converts cleaned, type-normalized billing DataFrames into compressed Parquet
files using PyArrow, preserving column schemas and verifying round-trip reads
with the Day 3 Parquet reader.
"""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ingestion.parquet_reader import inspect_parquet_metadata, read_parquet_file


SUPPORTED_COMPRESSIONS = {"snappy", "zstd", "gzip", "none"}


@dataclass(frozen=True)
class ParquetWriteResult:
    """Metadata and verification status produced after writing a Parquet file."""

    output_path: str
    compression: str
    rows_written: int
    columns_written: int
    file_size_bytes: int
    arrow_schema: dict[str, str]
    verified: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize write summary to a plain dictionary."""
        return asdict(self)


def write_parquet_file(
    df: pd.DataFrame,
    output_path: str | Path,
    compression: str = "snappy",
    verify: bool = True,
) -> ParquetWriteResult:
    """
    Write a cleaned DataFrame to compressed Parquet using PyArrow and verify it.

    Args:
        df: Cleaned and type-normalized billing DataFrame.
        output_path: Destination `.parquet` path.
        compression: Parquet compression codec ('snappy', 'zstd', 'gzip', or 'none').
        verify: If True, inspect metadata and read back via Day 3 reader to verify integrity.

    Returns:
        ParquetWriteResult containing row/column counts, file size, and Arrow schema.
    """
    if df.empty:
        raise ValueError("Cannot write empty DataFrame to Parquet.")

    comp = compression.lower()
    if comp not in SUPPORTED_COMPRESSIONS:
        supported = ", ".join(sorted(SUPPORTED_COMPRESSIONS))
        raise ValueError(f"Unsupported compression '{compression}'. Choose from: {supported}")

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    arrow_table = pa.Table.from_pandas(df, preserve_index=False)
    pq_compression = None if comp == "none" else comp
    pq.write_table(arrow_table, path, compression=pq_compression)

    meta = inspect_parquet_metadata(path)
    verified = False
    if verify:
        roundtrip = read_parquet_file(path)
        if roundtrip.total_records != len(df) or roundtrip.total_columns != len(df.columns):
            raise IOError(
                f"Parquet verification mismatch for '{path}': "
                f"expected ({len(df)}, {len(df.columns)}), "
                f"got ({roundtrip.total_records}, {roundtrip.total_columns})"
            )
        verified = True

    return ParquetWriteResult(
        output_path=str(path),
        compression=comp,
        rows_written=meta.num_rows,
        columns_written=meta.num_columns,
        file_size_bytes=path.stat().st_size,
        arrow_schema=meta.arrow_schema,
        verified=verified,
    )
