from __future__ import annotations

from datetime import date
from pathlib import Path

import duckdb
import pytest

from metropt_pipeline.dashboard_data import load_daily_metrics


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
