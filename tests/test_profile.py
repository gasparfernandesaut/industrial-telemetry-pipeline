from pathlib import Path

import pytest

from metropt_pipeline.profile import profile_csv


def write_csv(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8", newline="")


def test_profile_reports_ranges_and_timestamp_intervals(tmp_path: Path) -> None:
    csv_path = tmp_path / "telemetry.csv"
    write_csv(
        csv_path,
        "index,timestamp,pressure,state\n"
        "0,2020-01-01 00:00:00,1.5,0\n"
        "10,2020-01-01 00:00:10,2.5,1\n"
        "20,2020-01-01 00:00:20,2.0,0\n",
    )

    profile = profile_csv(csv_path)

    assert profile["row_count"] == 3
    assert profile["column_count"] == 4
    assert profile["numeric_ranges"] == {
        "pressure": {"min": 1.5, "max": 2.5},
        "state": {"min": 0.0, "max": 1.0},
    }
    timestamps = profile["timestamps"]
    assert timestamps["most_common_intervals_seconds"] == [{"seconds": 10.0, "count": 2}]
    assert timestamps["largest_gap_seconds"] == 10.0


def test_profile_counts_missing_invalid_and_wrong_width_values(tmp_path: Path) -> None:
    csv_path = tmp_path / "telemetry.csv"
    write_csv(
        csv_path,
        "index,timestamp,pressure,state\n"
        "0,2020-01-01 00:00:00,1.5,0\n"
        "1,not-a-timestamp,,NaN\n"
        "2,2020-01-01 00:00:20,2.0\n",
    )

    profile = profile_csv(csv_path)

    assert profile["row_count"] == 3
    assert profile["row_width_mismatches"] == 1
    assert profile["missing_values"] == {"pressure": 1}
    assert profile["invalid_values"] == {
        "state": 1,
        "timestamp": 1,
    }


def test_profile_requires_a_timestamp_column(tmp_path: Path) -> None:
    csv_path = tmp_path / "telemetry.csv"
    write_csv(csv_path, "index,pressure\n0,1.5\n")

    with pytest.raises(ValueError, match="timestamp"):
        profile_csv(csv_path)


def test_profile_rejects_empty_file(tmp_path: Path) -> None:
    csv_path = tmp_path / "empty.csv"
    write_csv(csv_path, "")

    with pytest.raises(ValueError, match="empty"):
        profile_csv(csv_path)
