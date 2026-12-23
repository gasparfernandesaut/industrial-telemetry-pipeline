from __future__ import annotations

from datetime import date
from pathlib import Path

import duckdb
import pytest

from metropt_pipeline.dashboard_data import (
    load_daily_metrics,
    load_event_context_metrics,
)


def _create_daily_metrics_database(database_path: Path) -> None:
    connection = duckdb.connect(str(database_path))
    try:
        connection.execute("CREATE SCHEMA analytics")
        connection.execute(
            """
            CREATE TABLE analytics.daily_compressor_metrics (
                reading_date DATE,
                reading_count BIGINT,
                avg_oil_temperature_c DOUBLE,
                avg_motor_current_a DOUBLE,
                max_motor_current_a DOUBLE,
                loaded_sample_pct DOUBLE,
                max_observed_gap_seconds DOUBLE
            )
            """
        )
        connection.execute(
            """
            INSERT INTO analytics.daily_compressor_metrics VALUES
                ('2020-02-02', 20, 56.0, 1.5, 6.0, 50.0, 20.0),
                ('2020-02-01', 10, 55.0, 1.0, 5.0, 40.0, 10.0)
            """
        )
    finally:
        connection.close()


def test_load_daily_metrics_returns_rows_in_date_order(tmp_path: Path) -> None:
    database_path = tmp_path / "dbt.duckdb"
    _create_daily_metrics_database(database_path)

    rows = load_daily_metrics(database_path)

    assert [row["reading_date"] for row in rows] == [
        date(2020, 2, 1),
        date(2020, 2, 2),
    ]
    assert [row["reading_count"] for row in rows] == [10, 20]


def test_load_daily_metrics_explains_when_model_is_missing(tmp_path: Path) -> None:
    database_path = tmp_path / "dbt.duckdb"
    duckdb.connect(str(database_path)).close()

    with pytest.raises(ValueError, match="daily dbt model is missing"):
        load_daily_metrics(database_path)


def test_load_daily_metrics_requires_an_existing_database(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="dbt database not found"):
        load_daily_metrics(tmp_path / "missing.duckdb")


def _create_event_context_parquet(output_path: Path) -> None:
    connection = duckdb.connect(database=":memory:")
    try:
        connection.execute(
            """
            COPY (
                SELECT *
                FROM (
                    VALUES
                        (
                            'air-leak-2020-04-18', 'Report #1',
                            TIMESTAMP '2020-04-18 00:00:00',
                            TIMESTAMP '2020-04-18 23:59:00',
                            'after', TIMESTAMP '2020-04-18 23:59:00',
                            TIMESTAMP '2020-04-19 23:58:00',
                            12, 61.9, 2.0, 6.3,
                            1.507, 9.040, 7.478, 0.144, 9.041, 0.84,
                            17.58, 1342.0
                        ),
                        (
                            'air-leak-2020-04-18', 'Report #1',
                            TIMESTAMP '2020-04-18 00:00:00',
                            TIMESTAMP '2020-04-18 23:59:00',
                            'reported_event', TIMESTAMP '2020-04-18 00:00:00',
                            TIMESTAMP '2020-04-18 23:59:00',
                            10, 74.1, 5.6, 5.9,
                            8.518, 8.812, 0.079, 1.879, 8.813, 0.0,
                            98.95, 352.0
                        ),
                        (
                            'air-leak-2020-04-18', 'Report #1',
                            TIMESTAMP '2020-04-18 00:00:00',
                            TIMESTAMP '2020-04-18 23:59:00',
                            'before', TIMESTAMP '2020-04-17 00:01:00',
                            TIMESTAMP '2020-04-18 00:00:00',
                            8, 50.4, 0.45, 6.36,
                            0.194, 8.467, 8.247, -0.022, 8.467, 0.25,
                            2.38, 14092.0
                        )
                ) AS event_context(
                    event_id,
                    source_report_reference,
                    event_start,
                    event_end,
                    comparison_period,
                    period_start,
                    period_end,
                    reading_count,
                    avg_oil_temperature_c,
                    avg_motor_current_a,
                    max_motor_current_a,
                    avg_compressor_pressure_bar,
                    avg_panel_pressure_bar,
                    avg_h1_pressure_bar,
                    avg_dv_pressure_bar,
                    avg_reservoir_pressure_bar,
                    low_pressure_sample_pct,
                    loaded_sample_pct,
                    max_observed_gap_seconds
                )
            ) TO ? (FORMAT PARQUET)
            """,
            [str(output_path)],
        )
    finally:
        connection.close()


def test_load_event_context_metrics_returns_comparison_periods_in_order(
    tmp_path: Path,
) -> None:
    context_path = tmp_path / "event_context.parquet"
    _create_event_context_parquet(context_path)

    rows = load_event_context_metrics(context_path)

    assert [row["comparison_period"] for row in rows] == [
        "before",
        "reported_event",
        "after",
    ]
    assert [row["reading_count"] for row in rows] == [8, 10, 12]
    expected_metrics = {
        "avg_compressor_pressure_bar": [0.194, 8.518, 1.507],
        "avg_panel_pressure_bar": [8.467, 8.812, 9.040],
        "avg_h1_pressure_bar": [8.247, 0.079, 7.478],
        "avg_dv_pressure_bar": [-0.022, 1.879, 0.144],
        "avg_reservoir_pressure_bar": [8.467, 8.813, 9.041],
        "low_pressure_sample_pct": [0.25, 0.0, 0.84],
    }
    for metric, expected_values in expected_metrics.items():
        assert [float(row[metric]) for row in rows] == expected_values


def test_load_event_context_metrics_requires_generated_output(
    tmp_path: Path,
) -> None:
    with pytest.raises(FileNotFoundError, match="Run `metropt-event-context`"):
        load_event_context_metrics(tmp_path / "missing.parquet")
