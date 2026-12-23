from datetime import datetime
from pathlib import Path

import duckdb
import pytest

from metropt_pipeline.build import DatasetValidationError, build_parquet
from metropt_pipeline.validation import EXPECTED_COLUMNS, validate_csv


def write_fixture(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as destination:
        destination.write(",".join(EXPECTED_COLUMNS) + "\n")
        for row in rows:
            destination.write(",".join(row) + "\n")


def valid_row(index: int, timestamp: str, pressure: str = "1.25") -> list[str]:
    return [
        str(index),
        timestamp,
        pressure,
        "9.3",
        "9.2",
        "0.0",
        "9.3",
        "53.6",
        "4.0",
        "1",
        "0",
        "1",
        "1",
        "0",
        "1",
        "1",
        "0",
    ]


def test_validation_accepts_expected_schema_and_binary_domains(tmp_path: Path) -> None:
    csv_path = tmp_path / "source.csv"
    write_fixture(
        csv_path,
        [
            valid_row(0, "2020-01-01 00:00:00"),
            valid_row(10, "2020-01-01 00:00:10", pressure="2.5"),
        ],
    )

    report = validate_csv(csv_path)

    assert report["valid"] is True
    assert report["row_count"] == 2
    assert report["issues"] == {}


def test_validation_rejects_non_binary_values_and_unordered_timestamps(
    tmp_path: Path,
) -> None:
    csv_path = tmp_path / "invalid.csv"
    invalid_binary_row = valid_row(10, "2020-01-01 00:00:10")
    invalid_binary_row[9] = "2"
    write_fixture(
        csv_path,
        [
            valid_row(0, "2020-01-01 00:00:00"),
            invalid_binary_row,
            valid_row(20, "2020-01-01 00:00:05"),
        ],
    )

    report = validate_csv(csv_path)

    assert report["valid"] is False
    assert report["issues"] == {
        "invalid_binary:COMP": 1,
        "timestamps_not_strictly_increasing": 1,
    }


def test_build_writes_typed_parquet_and_preserves_rows(tmp_path: Path) -> None:
    csv_path = tmp_path / "source.csv"
    parquet_path = tmp_path / "processed" / "telemetry.parquet"
    write_fixture(
        csv_path,
        [
            valid_row(0, "2020-01-01 00:00:00"),
            valid_row(10, "2020-01-01 00:00:10", pressure="2.5"),
        ],
    )

    result = build_parquet(csv_path, parquet_path)

    assert result["row_count"] == 2
    assert result["format"] == "parquet"
    connection = duckdb.connect(database=":memory:")
    try:
        rows = connection.execute(
            "SELECT source_index, timestamp, TP2, COMP "
            "FROM read_parquet(?) ORDER BY source_index",
            [str(parquet_path)],
        ).fetchall()
        schema = connection.execute(
            "DESCRIBE SELECT * FROM read_parquet(?)",
            [str(parquet_path)],
        ).fetchall()
    finally:
        connection.close()

    assert rows == [
        (0, datetime(2020, 1, 1, 0, 0), 1.25, 1),
        (10, datetime(2020, 1, 1, 0, 0, 10), 2.5, 1),
    ]
    assert schema[0][0:2] == ("source_index", "BIGINT")
    assert schema[1][0:2] == ("timestamp", "TIMESTAMP")
    assert schema[2][0:2] == ("TP2", "DOUBLE")
    assert schema[9][0:2] == ("COMP", "TINYINT")


def test_build_does_not_create_parquet_for_invalid_source(tmp_path: Path) -> None:
    csv_path = tmp_path / "invalid.csv"
    parquet_path = tmp_path / "processed" / "telemetry.parquet"
    invalid_row = valid_row(0, "2020-01-01 00:00:00")
    invalid_row[9] = "3"
    write_fixture(csv_path, [invalid_row])

    with pytest.raises(DatasetValidationError):
        build_parquet(csv_path, parquet_path)

    assert not parquet_path.exists()
