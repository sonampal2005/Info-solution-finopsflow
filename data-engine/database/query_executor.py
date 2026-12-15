"""
FinOpsFlow — Day 6 (Task 5): Reusable DuckDB Query Executor & Inspection Utilities.

Provides clean, timed execution of parameterized and named SQL queries from
`analytics_queries.sql`, table/schema inspection, DataFrame & dict retrieval,
and clear error handling for missing tables, invalid SQL, or missing files.
"""

from dataclasses import dataclass
from pathlib import Path
import re
import time
from typing import Any, Sequence

import duckdb
import pandas as pd

from database.duckdb_connection import DEFAULT_DB_PATH, get_duckdb_connection
from database.table_loader import _validate_identifier


DEFAULT_QUERIES_PATH = Path("data-engine/database/analytics_queries.sql")


class QueryExecutionError(RuntimeError):
    """Raised when SQL parsing, binding, or execution fails in DuckDB."""


class NamedQueryNotFoundError(KeyError):
    """Raised when a requested named query does not exist in the SQL file."""


class TableNotFoundError(LookupError):
    """Raised when a requested DuckDB table does not exist."""


@dataclass(frozen=True)
class QueryResult:
    """Container holding SQL query results as a DataFrame plus execution timing."""

    query_name: str
    row_count: int
    execution_time_ms: float
    columns: list[str]
    dataframe: pd.DataFrame

    def to_records(self) -> list[dict[str, Any]]:
        """Convert query results to a list of row dictionaries (API/JSON ready)."""
        return self.dataframe.to_dict(orient="records")

    def to_summary_dict(self) -> dict[str, Any]:
        """Return lightweight execution metadata without row payloads."""
        return {
            "query_name": self.query_name,
            "row_count": self.row_count,
            "execution_time_ms": self.execution_time_ms,
            "columns": self.columns,
        }


def load_named_queries(sql_file: str | Path = DEFAULT_QUERIES_PATH) -> dict[str, str]:
    """
    Parse `-- name: <query_name>` blocks from a SQL file into a name->SQL mapping.

    Raises:
        FileNotFoundError: If sql_file does not exist.
    """
    path = Path(sql_file)
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"SQL query file not found: {path}")

    content = path.read_text(encoding="utf-8")
    blocks = re.split(r"^--\s*name:\s*", content, flags=re.MULTILINE)[1:]

    queries: dict[str, str] = {}
    for block in blocks:
        name, sql_body = block.split("\n", 1)
        clean_name = name.strip()
        clean_sql = sql_body.strip()
        if clean_name and clean_sql:
            queries[clean_name] = clean_sql
    return queries


def execute_query(
    sql: str,
    params: Sequence[Any] | None = None,
    db_path: str | Path = DEFAULT_DB_PATH,
    read_only: bool = True,
    query_name: str = "ad_hoc",
) -> QueryResult:
    """
    Execute a SQL query (optionally parameterized) and return a timed QueryResult.

    Raises:
        TableNotFoundError: If a referenced table does not exist.
        QueryExecutionError: If SQL syntax, binding, or file reading fails.
    """
    if not sql or not sql.strip():
        raise QueryExecutionError("Cannot execute an empty SQL string.")

    try:
        with get_duckdb_connection(db_path, read_only=read_only) as conn:
            start = time.perf_counter()
            cursor = conn.execute(sql, list(params) if params is not None else [])
            df = cursor.fetchdf()
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    except duckdb.CatalogException as exc:
        msg = str(exc)
        if "Table with name" in msg and "does not exist" in msg:
            raise TableNotFoundError(f"Missing DuckDB table in query '{query_name}': {msg}") from exc
        raise QueryExecutionError(f"Catalog error in query '{query_name}': {msg}") from exc
    except duckdb.IOException as exc:
        raise QueryExecutionError(
            f"File/IO error in query '{query_name}' (check Parquet path): {exc}"
        ) from exc
    except duckdb.Error as exc:
        raise QueryExecutionError(f"DuckDB query '{query_name}' failed: {exc}") from exc

    return QueryResult(
        query_name=query_name,
        row_count=len(df),
        execution_time_ms=elapsed_ms,
        columns=df.columns.tolist(),
        dataframe=df,
    )


def execute_named_query(
    query_name: str,
    params: Sequence[Any] | None = None,
    sql_file: str | Path = DEFAULT_QUERIES_PATH,
    db_path: str | Path = DEFAULT_DB_PATH,
    read_only: bool = True,
) -> QueryResult:
    """Load a named query from `analytics_queries.sql` and execute it."""
    queries = load_named_queries(sql_file)
    if query_name not in queries:
        available = ", ".join(sorted(queries))
        raise NamedQueryNotFoundError(
            f"Named query '{query_name}' not found. Available queries: {available}"
        )
    return execute_query(
        sql=queries[query_name],
        params=params,
        db_path=db_path,
        read_only=read_only,
        query_name=query_name,
    )


def list_tables(
    db_path: str | Path = DEFAULT_DB_PATH,
    read_only: bool = True,
) -> list[str]:
    """Return sorted table names present in the DuckDB database."""
    res = execute_query("SHOW TABLES", db_path=db_path, read_only=read_only, query_name="show_tables")
    if res.dataframe.empty:
        return []
    return sorted(res.dataframe.iloc[:, 0].astype(str).tolist())


def inspect_table_schema(
    table_name: str,
    db_path: str | Path = DEFAULT_DB_PATH,
    read_only: bool = True,
) -> list[dict[str, str]]:
    """
    Inspect column names, types, and nullability for a DuckDB table.

    Raises:
        TableNotFoundError: If table_name does not exist in the database.
    """
    safe_table = _validate_identifier(table_name)
    existing = list_tables(db_path=db_path, read_only=read_only)
    if safe_table not in existing:
        raise TableNotFoundError(
            f"Table '{safe_table}' not found in '{db_path}'. Available: {existing}"
        )

    res = execute_query(
        f'DESCRIBE "{safe_table}"',
        db_path=db_path,
        read_only=read_only,
        query_name=f"describe_{safe_table}",
    )
    return [
        {
            "column_name": str(row["column_name"]),
            "column_type": str(row["column_type"]),
            "null": str(row["null"]),
        }
        for row in res.to_records()
    ]


def main() -> None:
    tables = list_tables()
    print("Tables in DuckDB:", tables)

    aws_schema = inspect_table_schema("aws_billing")
    print(f"aws_billing columns ({len(aws_schema)}):", [(c["column_name"], c["column_type"]) for c in aws_schema[:4]])

    print("\n--- Executing All Named Queries ---")
    for name in load_named_queries():
        res = execute_named_query(name)
        print(f"  {res.query_name:30s} -> rows={res.row_count:2d}, time={res.execution_time_ms:6.2f} ms")

    param_res = execute_query(
        'SELECT "ProductCode", ROUND(SUM("lineItem/UnblendedCost"), 2) AS total_cost '
        'FROM aws_billing WHERE "ProductCode" = ? GROUP BY "ProductCode"',
        params=["AmazonEC2"],
        query_name="aws_ec2_spend",
    )
    print("\nParameterized query result (records):", param_res.to_records())


if __name__ == "__main__":
    main()
