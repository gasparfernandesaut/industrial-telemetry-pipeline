from datetime import datetime
from pathlib import Path

import duckdb
import pytest

from metropt_pipeline.failure_events import build_failure_event_metrics


EVENT_COLUMNS = (
    "event_id,source_report_reference,failure_type,severity,start_time,end_time\n"
)


def create_readings(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect(database=":memory:")
    try:
        connection.execute(
            """
            COPY (
                SELECT *
                FROM (
                    VALUES
                        (TIMESTAMP '2020-01-01 10:00:00', 4.0, 50.0, 1.0, 8.0, 8.0, 1),
                        (TIMESTAMP '2020-01-01 10:00:10', 6.0, 54.0, 3.0, 10.0, 10.0, 0),
                        (TIMESTAMP '2020-01-01 11:00:10', 2.0, 60.0, 5.0, 7.0, 6.0, 1)
                ) AS readings(
                    timestamp,
                    Motor_current,
                    Oil_temperature,
                    TP2,
                    TP3,
                    Reservoirs,
                    DV_eletric
                )
            ) TO ?
            """,
            [str(path)],
        )
    finally:
        connection.close()


def create_events(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        EVENT_COLUMNS
        + "event-with-data,Report #1,Air leak,High stress,"
        "2020-01-01 10:00:05,2020-01-01 10:00:10\n"
        + "event-without-data,Report #2,Air leak,High stress,"
        "2020-01-02 00:00:00,2020-01-02 01:00:00\n",
        encoding="utf-8",
    )


def test_event_metrics_join_readings_and_preserve_unmatched_events(
    tmp_path: Path,
) -> None:
    parquet_path = tmp_path / "source.parquet"
    events_path = tmp_path / "events.csv"
    output_path = tmp_path / "analytics" / "events.parquet"
    create_readings(parquet_path)
    create_events(events_path)

    result = build_failure_event_metrics(parquet_path, events_path, output_path)

    assert result["row_count"] == 2
    connection = duckdb.connect(database=":memory:")
    try:
        rows = connection.execute(
            """
            SELECT event_id, reading_count, first_reading_at, last_reading_at,
                   avg_motor_current_a, loaded_sample_pct
            FROM read_parquet(?)
            ORDER BY event_start
            """,
            [str(output_path)],
        ).fetchall()
    finally:
        connection.close()

    assert rows == [
        (
            "event-with-data",
            1,
            datetime(2020, 1, 1, 10, 0, 10),
            datetime(2020, 1, 1, 10, 0, 10),
            6.0,
            0.0,
        ),
        ("event-without-data", 0, None, None, None, None),
    ]


def test_event_metrics_reports_missing_input(tmp_path: Path) -> None:
    events_path = tmp_path / "events.csv"
    events_path.write_text(EVENT_COLUMNS, encoding="utf-8")

    with pytest.raises(FileNotFoundError, match="does not exist"):
        build_failure_event_metrics(
            tmp_path / "missing.parquet",
            events_path,
            tmp_path / "out.parquet",
        )
