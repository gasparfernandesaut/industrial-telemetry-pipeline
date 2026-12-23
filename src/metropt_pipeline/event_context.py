"""Compare reported failure windows with adjacent periods of equal duration."""

from __future__ import annotations

import argparse
import json
from importlib.resources import files
from pathlib import Path

from metropt_pipeline.sql_runner import run_sql_to_parquet

DEFAULT_PARQUET = Path("data/processed/metropt.parquet")
DEFAULT_EVENTS = Path("reference/reported_failure_events.csv")
DEFAULT_OUTPUT = Path("data/analytics/reported_failure_event_context.parquet")
SQL_RESOURCE = ("sql", "reported_failure_event_context.sql")


def build_event_context_metrics(
    parquet_path: Path,
    events_path: Path,
    output_path: Path,
) -> dict[str, object]:
    """Write event and equal-duration adjacent-period comparisons to Parquet."""
    sql_path = files("metropt_pipeline").joinpath(*SQL_RESOURCE)
    query = sql_path.read_text(encoding="utf-8")
    return run_sql_to_parquet(
        query=query,
        parameters={
            "parquet_path": str(parquet_path.resolve()),
            "events_path": str(events_path.resolve()),
        },
        input_paths=(parquet_path, events_path),
        output_path=output_path,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Compare telemetry during UCI-reported failure windows with "
            "adjacent periods of equal duration."
        )
    )
    parser.add_argument("--parquet", type=Path, default=DEFAULT_PARQUET)
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    result = build_event_context_metrics(args.parquet, args.events, args.output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
