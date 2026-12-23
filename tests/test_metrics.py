from datetime import datetime
from pathlib import Path

import duckdb
import pytest

from metropt_pipeline.metrics import build_hourly_metrics


def create_test_parquet(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect(database=":memory:")
    try:
        connection.execute(
            """
            COPY (
                SELECT *
                FROM (
                    VALUES
                        (TIMESTAMP '2020-01-01 10:00:00', 4.0, 50.0, 1.0, 8.0, 8.0, 1, 0),
                        (TIMESTAMP '2020-01-01 10:00:10', 6.0, 54.0, 3.0, 10.0, 10.0, 0, 1),
                        (TIMESTAMP '2020-01-01 11:00:10', 2.0, 60.0, 5.0, 7.0, 6.0, 1, 1)
                ) AS readings(
                    timestamp,
                    Motor_current,
                    Oil_temperature,
                    TP2,
                    TP3,
                    Reservoirs,
                    DV_eletric,
                    COMP
                )
            ) TO ?
            """,
            [str(path)],
        )
    finally:
        connection.close()


def test_hourly_metrics_aggregate_sensor_states_and_gaps(tmp_path: Path) -> None:
    source_path = tmp_path / "source.parquet"
    output_path = tmp_path / "analytics" / "hourly.parquet"
    create_test_parquet(source_path)

    result = build_hourly_metrics(source_path, output_path)

    assert result["hour_count"] == 2
    connection = duckdb.connect(database=":memory:")
    try:
        rows = connection.execute(
            """
            SELECT
                hour_start,
                reading_count,
                avg_motor_current_a,
                avg_oil_temperature_c,
                avg_compressor_pressure_bar,
                avg_panel_pressure_bar,
                avg_reservoir_pressure_bar,
                loaded_sample_pct,
                no_intake_sample_pct,
                avg_observed_interval_seconds,
                max_observed_interval_seconds
            FROM read_parquet(?)
            ORDER BY hour_start
            """,
            [str(output_path)],
        ).fetchall()
    finally:
        connection.close()

    assert rows == [
        (
            datetime(2020, 1, 1, 10),
            2,
            5.0,
            52.0,
            2.0,
            9.0,
            9.0,
            50.0,
            50.0,
            10.0,
            10.0,
        ),
        (
            datetime(2020, 1, 1, 11),
            1,
            2.0,
            60.0,
            5.0,
            7.0,
            6.0,
            100.0,
            100.0,
            3600.0,
            3600.0,
        ),
    ]


def test_hourly_metrics_does_not_overwrite_source(tmp_path: Path) -> None:
    source_path = tmp_path / "source.parquet"
    create_test_parquet(source_path)

    with pytest.raises(ValueError, match="overwrite"):
        build_hourly_metrics(source_path, source_path)


def test_hourly_metrics_reports_missing_input(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="does not exist"):
        build_hourly_metrics(tmp_path / "missing.parquet", tmp_path / "out.parquet")
