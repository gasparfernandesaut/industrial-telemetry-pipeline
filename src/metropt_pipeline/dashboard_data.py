"""Read daily dbt metrics for the local dashboard."""

from __future__ import annotations

from pathlib import Path

import duckdb

DAILY_METRICS_QUERY = """
SELECT
    reading_date,
    reading_count,
    avg_oil_temperature_c,
    avg_motor_current_a,
    max_motor_current_a,
    loaded_sample_pct,
    max_observed_gap_seconds
FROM analytics.daily_compressor_metrics
ORDER BY reading_date
"""

EVENT_CONTEXT_QUERY = """
SELECT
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
FROM read_parquet(?)
ORDER BY
    event_start,
    CASE comparison_period
        WHEN 'before' THEN 1
        WHEN 'reported_event' THEN 2
        ELSE 3
    END
"""


def _rows_as_dicts(
    cursor: duckdb.DuckDBPyConnection,
) -> list[dict[str, object]]:
    if cursor.description is None:
        raise RuntimeError("The dashboard query did not return columns.")

    column_names = [column[0] for column in cursor.description]
    return [
        dict(zip(column_names, row, strict=True))
        for row in cursor.fetchall()
    ]


def load_daily_metrics(database_path: Path) -> list[dict[str, object]]:
    """Load daily metrics from a dbt DuckDB database."""
    if not database_path.is_file():
        raise FileNotFoundError(
            f"dbt database not found at {database_path}. "
            "Run `dbt build --project-dir dbt --profiles-dir dbt` first."
        )

    connection = duckdb.connect(str(database_path), read_only=True)
    try:
        model_exists = connection.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_schema = 'analytics'
              AND table_name = 'daily_compressor_metrics'
            """
        ).fetchone()
        if model_exists is None or model_exists[0] == 0:
            raise ValueError(
                "The daily dbt model is missing from the database. "
                "Run `dbt build --project-dir dbt --profiles-dir dbt` first."
            )

        rows = _rows_as_dicts(connection.execute(DAILY_METRICS_QUERY))
    finally:
        connection.close()

    return rows


def load_event_context_metrics(context_path: Path) -> list[dict[str, object]]:
    """Load reported-event comparisons from their generated Parquet output."""
    if not context_path.is_file():
        raise FileNotFoundError(
            f"Event context data not found at {context_path}. "
            "Run `metropt-event-context` first."
        )

    connection = duckdb.connect(database=":memory:")
    try:
        rows = _rows_as_dicts(
            connection.execute(
                EVENT_CONTEXT_QUERY,
                [str(context_path.resolve())],
            )
        )
    finally:
        connection.close()

    return rows
