"""Profile the MetroPT-3 CSV using a single streaming pass."""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path


def profile_csv(csv_path: Path) -> dict[str, object]:
    """Return schema, quality, numeric-range, and timestamp statistics."""
    row_count = 0
    width_mismatches = 0
    missing_values: Counter[str] = Counter()
    invalid_values: Counter[str] = Counter()
    numeric_min: dict[str, float] = {}
    numeric_max: dict[str, float] = {}
    intervals: Counter[float] = Counter()
    repeated_adjacent_timestamps = 0
    non_monotonic_timestamps = 0
    non_monotonic_indices = 0
    previous_timestamp: datetime | None = None
    previous_index: int | None = None
    first_timestamp: datetime | None = None
    last_timestamp: datetime | None = None
    largest_gap: tuple[float, datetime, datetime] | None = None

    with csv_path.open("r", newline="", encoding="utf-8-sig") as source:
        reader = csv.reader(source)
        headers = next(reader, None)
        if headers is None:
            raise ValueError(f"CSV file is empty: {csv_path}")

        if "timestamp" not in headers:
            raise ValueError("CSV must contain a 'timestamp' column.")
        timestamp_column = headers.index("timestamp")
        index_column = 0 if headers[0] == "" else (
            headers.index("index") if "index" in headers else None
        )
        display_names = [name if name else "<unnamed_index>" for name in headers]

        for row in reader:
            row_count += 1
            if len(row) != len(headers):
                width_mismatches += 1
                continue

            for position, raw_value in enumerate(row):
                name = display_names[position]
                value = raw_value.strip()
                if not value:
                    missing_values[name] += 1
                    continue

                if position == timestamp_column:
                    try:
                        timestamp = datetime.fromisoformat(value)
                    except ValueError:
                        invalid_values[name] += 1
                        continue

                    if first_timestamp is None:
                        first_timestamp = timestamp
                    if previous_timestamp is not None:
                        delta = (timestamp - previous_timestamp).total_seconds()
                        intervals[delta] += 1
                        if delta == 0:
                            repeated_adjacent_timestamps += 1
                        elif delta < 0:
                            non_monotonic_timestamps += 1
                        if delta > 0 and (largest_gap is None or delta > largest_gap[0]):
                            largest_gap = (delta, previous_timestamp, timestamp)
                    previous_timestamp = timestamp
                    last_timestamp = timestamp
                    continue

                if position == index_column:
                    try:
                        index_value = int(value)
                    except ValueError:
                        invalid_values[name] += 1
                        continue
                    if previous_index is not None and index_value < previous_index:
                        non_monotonic_indices += 1
                    previous_index = index_value
                    continue

                try:
                    numeric_value = float(value)
                    if not math.isfinite(numeric_value):
                        raise ValueError("non-finite numeric value")
                except ValueError:
                    invalid_values[name] += 1
                    continue

                numeric_min[name] = min(numeric_min.get(name, numeric_value), numeric_value)
                numeric_max[name] = max(numeric_max.get(name, numeric_value), numeric_value)

    common_intervals = [
        {"seconds": seconds, "count": count}
        for seconds, count in intervals.most_common(10)
    ]
    timestamp_profile: dict[str, object] = {
        "first": first_timestamp.isoformat(sep=" ") if first_timestamp else None,
        "last": last_timestamp.isoformat(sep=" ") if last_timestamp else None,
        "most_common_intervals_seconds": common_intervals,
        "repeated_adjacent_timestamps": repeated_adjacent_timestamps,
        "non_monotonic_timestamps": non_monotonic_timestamps,
        "largest_gap_seconds": largest_gap[0] if largest_gap else None,
        "largest_gap_from": largest_gap[1].isoformat(sep=" ") if largest_gap else None,
        "largest_gap_to": largest_gap[2].isoformat(sep=" ") if largest_gap else None,
    }

    return {
        "file": csv_path.name,
        "row_count": row_count,
        "column_count": len(headers),
        "columns": display_names,
        "row_width_mismatches": width_mismatches,
        "missing_values": dict(sorted(missing_values.items())),
        "invalid_values": dict(sorted(invalid_values.items())),
        "non_monotonic_indices": non_monotonic_indices,
        "numeric_ranges": {
            name: {"min": numeric_min[name], "max": numeric_max[name]}
            for name in numeric_min
        },
        "timestamps": timestamp_profile,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Profile the MetroPT-3 CSV.")
    parser.add_argument(
        "csv_path",
        nargs="?",
        type=Path,
        default=Path("data/raw/MetroPT3(AirCompressor).csv"),
        help="Path to the CSV (default: data/raw/MetroPT3(AirCompressor).csv).",
    )
    args = parser.parse_args()
    print(json.dumps(profile_csv(args.csv_path), indent=2))


if __name__ == "__main__":
    main()
