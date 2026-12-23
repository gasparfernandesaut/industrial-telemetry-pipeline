"""Validate MetroPT-3 and write a typed Parquet analytical layer."""


from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from uuid import uuid4

import duckdb

from metropt_pipeline.validation import ANALOG_COLUMNS, BINARY_COLUMNS, validate_csv

DEFAULT_INPUT = Path("data/raw/MetroPT3(AirCompressor).csv")
DEFAULT_OUTPUT = Path("data/processed/metropt.parquet")


class DatasetValidationError(ValueError):
    """Raised when source data fails its quality checks."""

    def __init__(self, report: dict[str, object]) -> None:
        self.report = report
        super().__init__("The dataset failed validation.")


def _quote_identifier(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def build_parquet(csv_path: Path, output_path: Path) -> dict[str, object]:
    """Validate the source and atomically write a typed Parquet file."""
    validation_report = validate_csv(csv_path)
    if not validation_report["valid"]:
        raise DatasetValidationError(validation_report)

    resolved_input = csv_path.resolve()
    resolved_output = output_path.resolve()
    if resolved_input == resolved_output:
        raise ValueError("The Parquet output path must not overwrite the source CSV.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_output = output_path.with_name(
        f".{output_path.name}.{uuid4().hex}.tmp.parquet"
    )
    connection = duckdb.connect(database=":memory:")

    try:
        escaped_input = str(resolved_input).replace("'", "''")
        connection.execute(
            "CREATE TEMP VIEW source AS "
            f"SELECT * FROM read_csv_auto('{escaped_input}', header = true)"
        )
        source_columns = [
            row[0] for row in connection.execute("DESCRIBE source").fetchall()
        ]

        selections = [
            f"CAST({_quote_identifier(source_columns[0])} AS BIGINT) AS source_index",
            'CAST("timestamp" AS TIMESTAMP) AS "timestamp"',
        ]
        selections.extend(
            f"CAST({_quote_identifier(name)} AS DOUBLE) AS {_quote_identifier(name)}"
            for name in ANALOG_COLUMNS
        )
        selections.extend(
            f"CAST({_quote_identifier(name)} AS TINYINT) AS {_quote_identifier(name)}"
            for name in BINARY_COLUMNS
        )

        query = (
            "SELECT "
            + ", ".join(selections)
            + " FROM source ORDER BY source_index"
        )
        connection.sql(query).write_parquet(
            str(temporary_output),
            compression="zstd",
        )
        temporary_output.replace(output_path)
    finally:
        connection.close()
        temporary_output.unlink(missing_ok=True)

    return {
        "output": str(output_path),
        "row_count": validation_report["row_count"],
        "size_bytes": output_path.stat().st_size,
        "format": "parquet",
        "compression": "zstd",
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Validate MetroPT-3 and build its Parquet analytical layer."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    try:
        result = build_parquet(args.input, args.output)
    except DatasetValidationError as error:
        print(json.dumps(error.report, indent=2), file=sys.stderr)
        raise SystemExit(1) from error

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
