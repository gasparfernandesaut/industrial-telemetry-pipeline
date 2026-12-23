"""Build hourly compressor metrics from the validated Parquet layer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from importlib.resources import files

from metropt_pipeline.sql_runner import run_sql_to_parquet

DEFAULT_INPUT = Path("data/processed/metropt.parquet")
DEFAULT_OUTPUT = Path("data/analytics/hourly_compressor_metrics.parquet")
SQL_RESOURCE = ("sql", "hourly_compressor_metrics.sql")


def build_hourly_metrics(
    parquet_path: Path,
    output_path: Path,
) -> dict[str, object]:
    """Run the hourly SQL model and atomically write its Parquet result."""
    resolved_input = parquet_path.resolve()
    if not resolved_input.is_file():
        raise FileNotFoundError(f"Parquet input does not exist: {resolved_input}")

    sql_path = files("metropt_pipeline").joinpath(*SQL_RESOURCE)
    query = sql_path.read_text(encoding="utf-8")
    result = run_sql_to_parquet(
        query=query,
        parameters={"parquet_path": str(resolved_input)},
        input_paths=(resolved_input,),
        output_path=output_path,
    )
    result["hour_count"] = result.pop("row_count")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build hourly compressor metrics from Parquet."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    result = build_hourly_metrics(args.input, args.output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
