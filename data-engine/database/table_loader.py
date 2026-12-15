"""
FinOpsFlow — Day 6 (Task 2): DuckDB Parquet Table Loader & Schema Inspector.

Loads processed AWS and Azure Parquet datasets into persistent DuckDB tables
(`aws_billing`, `azure_billing`) without modifying the source Parquet files,
verifies row counts against Parquet metadata, and inspects DuckDB schemas.
"""

from dataclasses import asdict, dataclass
from pathlib import Path
import re
from typing import Any

from database.duckdb_connection import DEFAULT_DB_PATH, get_duckdb_connection
from ingestion.parquet_reader import inspect_parquet_metadata


VALID_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

DEFAULT_PARQUET_TABLES: dict[str, dict[str, str]] = {
    "aws_billing": {
        "parquet_path": "data/processed/aws_billing.parquet",
        "cost_column": "lineItem/UnblendedCost",
    },
    "azure_billing": {
        "parquet_path": "data/processed/azure_billing.parquet",
        "cost_column": "CostInBillingCurrency",
    },
}


@dataclass(frozen=True)
class TableLoadResult:
    """Verification summary produced after loading a Parquet file into DuckDB."""

    table_name: str
    parquet_path: str
    parquet_rows: int
    duckdb_rows: int
    counts_match: bool
    total_cost: float
    schema: list[dict[str, str]]

    def to_dict(self) -> dict[str, Any]:
        """Serialize load summary to a plain dictionary."""
        return asdict(self)


def _validate_identifier(identifier: str) -> str:
    """Ensure SQL table names contain only safe identifier characters."""
    if not VALID_IDENTIFIER_RE.match(identifier):
        raise ValueError(f"Unsafe SQL identifier: '{identifier}'")
    return identifier


def load_parquet_table(
    table_name: str,
    parquet_path: str | Path,
    cost_column: str,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> TableLoadResult:
    """
    Load a processed Parquet file into a persistent DuckDB table and verify counts.

    Args:
        table_name: Target DuckDB table name (e.g., 'aws_billing').
        parquet_path: Path to the source Parquet file.
        cost_column: Cost column name used to verify financial totals.
        db_path: Path to the persistent DuckDB database file.

    Raises:
        FileNotFoundError: If parquet_path does not exist.
        ValueError: If table_name is invalid or DuckDB count mismatches Parquet metadata.
    """
    safe_table = _validate_identifier(table_name)
    src_path = Path(parquet_path)
    if not src_path.exists() or not src_path.is_file():
        raise FileNotFoundError(f"Processed Parquet file not found: {src_path}")

    pq_meta = inspect_parquet_metadata(src_path)

    with get_duckdb_connection(db_path, read_only=False) as conn:
        conn.execute(
            f'CREATE OR REPLACE TABLE "{safe_table}" AS SELECT * FROM read_parquet(?)',
            [str(src_path.resolve())],
        )

        safe_cost_col = cost_column.replace('"', '""')
        stats_row = conn.execute(
            f'SELECT COUNT(*), COALESCE(SUM("{safe_cost_col}"), 0.0) FROM "{safe_table}"'
        ).fetchone()
        assert stats_row is not None
        duckdb_rows = int(stats_row[0])
        total_cost = round(float(stats_row[1]), 2)

        schema_rows = conn.execute(f'DESCRIBE "{safe_table}"').fetchall()

    counts_match = duckdb_rows == pq_meta.num_rows
    if not counts_match:
        raise ValueError(
            f"Row count mismatch for '{safe_table}': "
            f"Parquet={pq_meta.num_rows}, DuckDB={duckdb_rows}"
        )

    schema = [
        {
            "column_name": str(row[0]),
            "column_type": str(row[1]),
            "null": str(row[2]),
        }
        for row in schema_rows
    ]

    return TableLoadResult(
        table_name=safe_table,
        parquet_path=str(src_path),
        parquet_rows=pq_meta.num_rows,
        duckdb_rows=duckdb_rows,
        counts_match=counts_match,
        total_cost=total_cost,
        schema=schema,
    )


def load_all_processed_tables(
    db_path: str | Path = DEFAULT_DB_PATH,
) -> list[TableLoadResult]:
    """Load all default processed provider Parquet files into DuckDB."""
    return [
        load_parquet_table(
            table_name=table_name,
            parquet_path=cfg["parquet_path"],
            cost_column=cfg["cost_column"],
            db_path=db_path,
        )
        for table_name, cfg in DEFAULT_PARQUET_TABLES.items()
    ]


def main() -> None:
    results = load_all_processed_tables()
    for res in results:
        print("=" * 80)
        print(
            f"Table: {res.table_name} | Parquet rows: {res.parquet_rows} | "
            f"DuckDB rows: {res.duckdb_rows} | Match: {res.counts_match} | "
            f"Total Cost: {res.total_cost:,.2f}"
        )
        print("Schema:")
        for col in res.schema:
            print(f"  - {col['column_name']:28s} {col['column_type']} (null={col['null']})")


if __name__ == "__main__":
    main()
