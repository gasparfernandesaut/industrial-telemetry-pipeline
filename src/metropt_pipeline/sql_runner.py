"""Shared execution helper for SQL models that produce Parquet outputs."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import duckdb


def run_sql_to_parquet(
    query: str,
    parameters: dict[str, str],
    input_paths: tuple[Path, ...],
    output_path: Path,
) -> dict[str, object]:
    """Execute a SQL query and atomically write its result as compressed Parquet."""
    resolved_inputs = tuple(path.resolve() for path in input_paths)
    for input_path in resolved_inputs:
        if not input_path.is_file():
            raise FileNotFoundError(f"SQL input does not exist: {input_path}")

    resolved_output = output_path.resolve()
    if resolved_output in resolved_inputs:
        raise ValueError("SQL output must not overwrite an input file.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_output = output_path.with_name(
        f".{output_path.name}.{uuid4().hex}.tmp.parquet"
    )
    connection = duckdb.connect(database=":memory:")

    try:
        result = connection.sql(query, params=parameters)
        row_count = result.count("*").fetchone()[0]
        result.write_parquet(str(temporary_output), compression="zstd")
        temporary_output.replace(output_path)
    finally:
        connection.close()
        temporary_output.unlink(missing_ok=True)

    return {
        "output": str(output_path),
        "row_count": row_count,
        "size_bytes": output_path.stat().st_size,
        "format": "parquet",
        "compression": "zstd",
    }
