"""
FinOpsFlow — Day 6 (Task 1): DuckDB Connection Manager.

Provides safe, context-managed connections to the persistent DuckDB database
(`data/finops.duckdb`) supporting both read-write and read-only modes while
ensuring connections always close cleanly on Windows to prevent file locks.
"""

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import duckdb


DEFAULT_DB_PATH = Path("data/finops.duckdb")


class DuckDBConnectionError(RuntimeError):
    """Raised when opening or verifying a DuckDB connection fails."""


@contextmanager
def get_duckdb_connection(
    db_path: str | Path = DEFAULT_DB_PATH,
    read_only: bool = False,
) -> Iterator[duckdb.DuckDBPyConnection]:
    """
    Context manager yielding an open DuckDB connection and closing it on exit.

    Using a `with` block guarantees `conn.close()` runs even if a query raises,
    preventing lingering Windows file locks on `data/finops.duckdb`.

    Args:
        db_path: Filesystem path to the persistent DuckDB database file.
        read_only: Open in read-only mode (requires the database file to exist).

    Raises:
        FileNotFoundError: If `read_only=True` and the database file does not exist.
        DuckDBConnectionError: If DuckDB fails to open the database file.
    """
    path = Path(db_path)

    if read_only and not path.exists():
        raise FileNotFoundError(
            f"Cannot open read-only DuckDB connection; database file not found: {path}"
        )

    if not read_only:
        path.parent.mkdir(parents=True, exist_ok=True)

    conn: duckdb.DuckDBPyConnection | None = None
    try:
        conn = duckdb.connect(database=str(path), read_only=read_only)
    except duckdb.Error as exc:
        raise DuckDBConnectionError(
            f"Failed to connect to DuckDB at '{path}' (read_only={read_only}): {exc}"
        ) from exc

    try:
        yield conn
    finally:
        if conn is not None:
            conn.close()


def verify_duckdb_connection(
    db_path: str | Path = DEFAULT_DB_PATH,
    read_only: bool = False,
) -> dict[str, Any]:
    """
    Verify DuckDB connectivity by running a lightweight health query.

    Returns a summary dictionary with DuckDB version, database path, and file status.
    """
    path = Path(db_path)
    with get_duckdb_connection(path, read_only=read_only) as conn:
        row = conn.execute("SELECT version() AS duckdb_version, 1 + 1 AS health_check").fetchone()

    if row is None:
        raise DuckDBConnectionError("DuckDB health query returned no result.")

    return {
        "status": "connected",
        "db_path": str(path),
        "read_only": read_only,
        "duckdb_version": str(row[0]),
        "health_check": int(row[1]),
        "db_file_exists": path.exists(),
    }


def main() -> None:
    print("Verifying DuckDB read-write connection (creates data/finops.duckdb if missing)...")
    rw_info = verify_duckdb_connection(DEFAULT_DB_PATH, read_only=False)
    print("Read-Write:", rw_info)

    print("Verifying DuckDB read-only connection...")
    ro_info = verify_duckdb_connection(DEFAULT_DB_PATH, read_only=True)
    print("Read-Only:", ro_info)


if __name__ == "__main__":
    main()
