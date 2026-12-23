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

        cursor = connection.execute(DAILY_METRICS_QUERY)
        column_names = [column[0] for column in cursor.description]
        rows = cursor.fetchall()
    finally:
        connection.close()

    return [
        dict(zip(column_names, row, strict=True))
        for row in rows
    ]
