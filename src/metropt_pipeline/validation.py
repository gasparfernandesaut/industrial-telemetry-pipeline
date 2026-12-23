"""Dataset-specific quality checks for the MetroPT-3 CSV."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path

EXPECTED_COLUMNS = (
    "",
    "timestamp",
    "TP2",
    "TP3",
    "H1",
    "DV_pressure",
    "Reservoirs",
    "Oil_temperature",
    "Motor_current",
    "COMP",
    "DV_eletric",
    "Towers",
    "MPG",
    "LPS",
    "Pressure_switch",
    "Oil_level",
    "Caudal_impulses",
)

ANALOG_COLUMNS = (
    "TP2",
    "TP3",
    "H1",
    "DV_pressure",
    "Reservoirs",
    "Oil_temperature",
    "Motor_current",
)

BINARY_COLUMNS = (
    "COMP",
    "DV_eletric",
    "Towers",
    "MPG",
    "LPS",
    "Pressure_switch",
    "Oil_level",
    "Caudal_impulses",
)


def validate_csv(csv_path: Path) -> dict[str, object]:
    """Validate the source schema and documented structural/data domains."""
    issues: Counter[str] = Counter()
    row_count = 0
    previous_index: int | None = None
    previous_timestamp: datetime | None = None

    with csv_path.open("r", newline="", encoding="utf-8-sig") as source:
        reader = csv.reader(source)
        actual_columns = next(reader, None)
        if actual_columns is None:
            return {
                "valid": False,
                "row_count": 0,
                "issues": {"empty_file": 1},
                "expected_columns": list(EXPECTED_COLUMNS),
                "actual_columns": [],
            }

        if tuple(actual_columns) != EXPECTED_COLUMNS:
            return {
                "valid": False,
                "row_count": 0,
                "issues": {"schema_mismatch": 1},
                "expected_columns": list(EXPECTED_COLUMNS),
                "actual_columns": actual_columns,
            }

        index_column = 0
        timestamp_column = actual_columns.index("timestamp")
        analog_positions = {actual_columns.index(name): name for name in ANALOG_COLUMNS}
        binary_positions = {actual_columns.index(name): name for name in BINARY_COLUMNS}

        for row in reader:
            row_count += 1
            if len(row) != len(actual_columns):
                issues["row_width_mismatch"] += 1
                continue

            values = [value.strip() for value in row]
            if any(not value for value in values):
                issues["missing_values"] += sum(not value for value in values)

            raw_index = values[index_column]
            if raw_index:
                try:
                    index = int(raw_index)
                except ValueError:
                    issues["invalid_index"] += 1
                else:
                    if previous_index is not None and index <= previous_index:
                        issues["index_not_strictly_increasing"] += 1
                    previous_index = index

            raw_timestamp = values[timestamp_column]
            if raw_timestamp:
                try:
                    timestamp = datetime.fromisoformat(raw_timestamp)
                    if timestamp.tzinfo is not None:
                        raise ValueError("timezone-aware timestamp")
                except ValueError:
                    issues["invalid_timestamps"] += 1
                else:
                    if (
                        previous_timestamp is not None
                        and timestamp <= previous_timestamp
                    ):
                        issues["timestamps_not_strictly_increasing"] += 1
                    previous_timestamp = timestamp

            for position, name in analog_positions.items():
                raw_value = values[position]
                if not raw_value:
                    continue
                try:
                    number = float(raw_value)
                    if not math.isfinite(number):
                        raise ValueError("non-finite numeric value")
                except ValueError:
                    issues[f"invalid_numeric:{name}"] += 1

            for position, name in binary_positions.items():
                raw_value = values[position]
                if not raw_value:
                    continue
                try:
                    number = float(raw_value)
                except ValueError:
                    issues[f"invalid_binary:{name}"] += 1
                    continue
                if not math.isfinite(number) or number not in (0.0, 1.0):
                    issues[f"invalid_binary:{name}"] += 1

    if row_count == 0:
        issues["empty_dataset"] += 1

    return {
        "valid": not issues,
        "row_count": row_count,
        "column_count": len(EXPECTED_COLUMNS),
        "issues": dict(sorted(issues.items())),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate the MetroPT-3 CSV.")
    parser.add_argument(
        "csv_path",
        nargs="?",
        type=Path,
        default=Path("data/raw/MetroPT3(AirCompressor).csv"),
        help="Path to the CSV (default: data/raw/MetroPT3(AirCompressor).csv).",
    )
    args = parser.parse_args()
    report = validate_csv(args.csv_path)
    print(json.dumps(report, indent=2))
    if not report["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
