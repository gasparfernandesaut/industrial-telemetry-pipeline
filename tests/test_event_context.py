from __future__ import annotations

from datetime import datetime
from pathlib import Path

import duckdb
import pytest

from metropt_pipeline.event_context import build_event_context_metrics


EVENT_COLUMNS = (
    "event_id,source_report_reference,failure_type,severity,start_time,end_time\n"
)


def create_readings(path: Path) -> None:
    connection = duckdb.connect(database=":memory:")
    try:
        connection.execute(
            """
            COPY (
                SELECT *
                FROM (
                    VALUES
                        (
                            TIMESTAMP '2020-01-01 09:59:30',
                            1.0, 40.0, 1.0, 8.0, 8.0, 9.0, 9.0, 1, 0, 0
                        ),
                        (
                            TIMESTAMP '2020-01-01 09:59:40',
                            2.0, 41.0, 1.0, 8.0, 8.0, 1.0, 0.0, 0, 0, 0
                        ),
                        (
                            TIMESTAMP '2020-01-01 09:59:50',
                            3.0, 42.0, 1.0, 8.0, 8.0, 3.0, 2.0, 1, 1, 1
                        ),
                        (
                            TIMESTAMP '2020-01-01 10:00:00',
                            4.0, 50.0, 2.0, 8.0, 8.0, 2.0, 1.0, 1, 1, 1
                        ),
                        (
                            TIMESTAMP '2020-01-01 10:00:10',
                            5.0, 52.0, 2.0, 8.0, 8.0, 4.0, 3.0, 0, 1, 1
                        ),
                        (
                            TIMESTAMP '2020-01-01 10:00:20',
                            6.0, 54.0, 2.0, 8.0, 8.0, 6.0, 5.0, 1, 0, 0
                        ),
                        (
                            TIMESTAMP '2020-01-01 10:00:30',
                            7.0, 53.0, 1.0, 8.0, 8.0, 8.0, 2.0, 0, 0, 0
                        ),
                        (
                            TIMESTAMP '2020-01-01 10:00:40',
                            8.0, 52.0, 1.0, 8.0, 8.0, 10.0, 4.0, 0, 0, 0
                        ),
                        (
                            TIMESTAMP '2020-01-01 10:00:50',
                            9.0, 51.0, 1.0, 8.0, 8.0, 12.0, 6.0, 1, 0, 0
                        )
                ) AS readings(
                    timestamp,
                    Motor_current,
                    Oil_temperature,
                    TP2,
                    TP3,
                    Reservoirs,
                    H1,
                    DV_pressure,
                    LPS,
                    DV_eletric
                )
            ) TO ? (FORMAT PARQUET)
            """,
            [str(path)],
        )
    finally:
        connection.close()


def create_events(path: Path) -> None:
    path.write_text(
        EVENT_COLUMNS
        + "test-event,Report #1,Air leak,High stress,"
        "2020-01-01 10:00:00,2020-01-01 10:00:20\n",
        encoding="utf-8",
    )


def test_event_context_compares_equal_duration_adjacent_periods(
    tmp_path: Path,
) -> None:
    parquet_path = tmp_path / "source.parquet"
    events_path = tmp_path / "events.csv"
    output_path = tmp_path / "analytics" / "event_context.parquet"
    create_readings(parquet_path)
    create_events(events_path)

    result = build_event_context_metrics(parquet_path, events_path, output_path)

    assert result["row_count"] == 3
    connection = duckdb.connect(database=":memory:")
    try:
        rows = connection.execute(
            """
            SELECT
                comparison_period,
                period_duration_seconds,
                reading_count,
                avg_oil_temperature_c,
                loaded_sample_pct,
                max_observed_gap_seconds,
                avg_compressor_pressure_bar,
                avg_panel_pressure_bar,
                avg_h1_pressure_bar,
                avg_dv_pressure_bar,
                avg_reservoir_pressure_bar,
                low_pressure_sample_pct
            FROM read_parquet(?)
            ORDER BY period_start
            """,
            [str(output_path)],
        ).fetchall()
    finally:
        connection.close()

    assert rows == [
        ("before", 20.0, 2, 41.5, 50.0, 10.0, 1.0, 8.0, 2.0, 1.0, 8.0, 50.0),
        (
            "reported_event",
            20.0,
            3,
            52.0,
            66.67,
            10.0,
            2.0,
            8.0,
            4.0,
            3.0,
            8.0,
            66.67,
        ),
        ("after", 20.0, 2, 52.5, 0.0, 10.0, 1.0, 8.0, 9.0, 3.0, 8.0, 0.0),
    ]


def test_event_context_reports_missing_input(tmp_path: Path) -> None:
    events_path = tmp_path / "events.csv"
    create_events(events_path)

    with pytest.raises(FileNotFoundError, match="does not exist"):
        build_event_context_metrics(
            tmp_path / "missing.parquet",
            events_path,
            tmp_path / "out.parquet",
        )
