WITH reported_events AS (
    SELECT
        event_id,
        source_report_reference,
        failure_type,
        severity,
        CAST(start_time AS TIMESTAMP) AS event_start,
        CAST(end_time AS TIMESTAMP) AS event_end
    FROM read_csv_auto($events_path, header = true)
),
event_readings AS (
    SELECT
        event.event_id,
        event.source_report_reference,
        event.failure_type,
        event.severity,
        event.event_start,
        event.event_end,
        reading."timestamp",
        reading."Motor_current",
        reading."Oil_temperature",
        reading."TP2",
        reading."TP3",
        reading."Reservoirs",
        reading."DV_eletric"
    FROM reported_events AS event
    LEFT JOIN read_parquet($parquet_path) AS reading
        ON reading."timestamp" >= event.event_start
        AND reading."timestamp" <= event.event_end
)
SELECT
    event_id,
    source_report_reference,
    failure_type,
    severity,
    event_start,
    event_end,
    COUNT("timestamp") AS reading_count,
    MIN("timestamp") AS first_reading_at,
    MAX("timestamp") AS last_reading_at,
    ROUND(AVG("Motor_current"), 3) AS avg_motor_current_a,
    ROUND(AVG("Oil_temperature"), 3) AS avg_oil_temperature_c,
    ROUND(AVG("TP2"), 3) AS avg_compressor_pressure_bar,
    ROUND(AVG("TP3"), 3) AS avg_panel_pressure_bar,
    ROUND(AVG("Reservoirs"), 3) AS avg_reservoir_pressure_bar,
    ROUND(AVG("DV_eletric") * 100, 2) AS loaded_sample_pct
FROM event_readings
GROUP BY
    event_id,
    source_report_reference,
    failure_type,
    severity,
    event_start,
    event_end
ORDER BY event_start
