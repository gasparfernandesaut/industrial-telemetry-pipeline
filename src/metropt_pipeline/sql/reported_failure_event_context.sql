WITH events AS (
    SELECT
        event_id,
        source_report_reference,
        failure_type,
        severity,
        CAST(start_time AS TIMESTAMP) AS event_start,
        CAST(end_time AS TIMESTAMP) AS event_end,
        CAST(end_time AS TIMESTAMP) - CAST(start_time AS TIMESTAMP) AS duration
    FROM read_csv_auto($events_path, header = true)
),
periods AS (
    SELECT
        event_id,
        source_report_reference,
        failure_type,
        severity,
        event_start,
        event_end,
        'before' AS comparison_period,
        1 AS period_order,
        event_start - duration AS period_start,
        event_start AS period_end
    FROM events

    UNION ALL

    SELECT
        event_id,
        source_report_reference,
        failure_type,
        severity,
        event_start,
        event_end,
        'reported_event' AS comparison_period,
        2 AS period_order,
        event_start AS period_start,
        event_end AS period_end
    FROM events

    UNION ALL

    SELECT
        event_id,
        source_report_reference,
        failure_type,
        severity,
        event_start,
        event_end,
        'after' AS comparison_period,
        3 AS period_order,
        event_end AS period_start,
        event_end + duration AS period_end
    FROM events
),
ordered_readings AS (
    SELECT
        "timestamp",
        "Motor_current",
        "Oil_temperature",
        TP2,
        TP3,
        H1,
        DV_pressure,
        Reservoirs,
        DV_eletric,
        LPS,
        LAG("timestamp") OVER (ORDER BY "timestamp") AS previous_timestamp
    FROM read_parquet($parquet_path)
),
period_readings AS (
    SELECT
        periods.*,
        ordered_readings."timestamp" AS reading_timestamp,
        ordered_readings."Motor_current",
        ordered_readings."Oil_temperature",
        ordered_readings.TP2,
        ordered_readings.TP3,
        ordered_readings.H1,
        ordered_readings.DV_pressure,
        ordered_readings.Reservoirs,
        ordered_readings.DV_eletric,
        ordered_readings.LPS,
        ordered_readings.previous_timestamp
    FROM periods
    LEFT JOIN ordered_readings ON (
        (
            periods.comparison_period = 'before'
            AND ordered_readings."timestamp" >= periods.period_start
            AND ordered_readings."timestamp" < periods.period_end
        )
        OR (
            periods.comparison_period = 'reported_event'
            AND ordered_readings."timestamp" >= periods.period_start
            AND ordered_readings."timestamp" <= periods.period_end
        )
        OR (
            periods.comparison_period = 'after'
            AND ordered_readings."timestamp" > periods.period_start
            AND ordered_readings."timestamp" <= periods.period_end
        )
    )
)
SELECT
    event_id,
    source_report_reference,
    failure_type,
    severity,
    event_start,
    event_end,
    comparison_period,
    period_start,
    period_end,
    DATE_DIFF('microsecond', period_start, period_end) / 1000000.0
        AS period_duration_seconds,
    COUNT(reading_timestamp) AS reading_count,
    MIN(reading_timestamp) AS first_reading_at,
    MAX(reading_timestamp) AS last_reading_at,
    ROUND(AVG("Motor_current"), 3) AS avg_motor_current_a,
    ROUND(MAX("Motor_current"), 3) AS max_motor_current_a,
    ROUND(AVG("Oil_temperature"), 3) AS avg_oil_temperature_c,
    ROUND(AVG(TP2), 3) AS avg_compressor_pressure_bar,
    ROUND(AVG(TP3), 3) AS avg_panel_pressure_bar,
    ROUND(AVG(H1), 3) AS avg_h1_pressure_bar,
    ROUND(AVG(DV_pressure), 3) AS avg_dv_pressure_bar,
    ROUND(AVG(Reservoirs), 3) AS avg_reservoir_pressure_bar,
    ROUND(AVG(LPS) * 100, 2) AS low_pressure_sample_pct,
    ROUND(AVG(DV_eletric) * 100, 2) AS loaded_sample_pct,
    ROUND(
        MAX(
            DATE_DIFF('microsecond', previous_timestamp, reading_timestamp)
                / 1000000.0
        ) FILTER (WHERE previous_timestamp IS NOT NULL),
        1
    ) AS max_observed_gap_seconds
FROM period_readings
GROUP BY
    event_id,
    source_report_reference,
    failure_type,
    severity,
    event_start,
    event_end,
    comparison_period,
    period_order,
    period_start,
    period_end
ORDER BY event_start, period_order
