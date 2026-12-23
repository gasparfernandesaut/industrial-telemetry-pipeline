WITH ordered_readings AS (
    SELECT
        "timestamp",
        "Motor_current",
        "Oil_temperature",
        "TP2",
        "TP3",
        "Reservoirs",
        "DV_eletric",
        "COMP",
        LAG("timestamp") OVER (ORDER BY "timestamp") AS previous_timestamp
    FROM read_parquet($parquet_path)
),
readings_with_metrics AS (
    SELECT
        DATE_TRUNC('hour', "timestamp") AS hour_start,
        "timestamp",
        "Motor_current",
        "Oil_temperature",
        "TP2",
        "TP3",
        "Reservoirs",
        "DV_eletric",
        "COMP",
        CASE
            WHEN previous_timestamp IS NULL THEN NULL
            ELSE DATE_DIFF('microsecond', previous_timestamp, "timestamp") / 1000000.0
        END AS observed_interval_seconds
    FROM ordered_readings
)
SELECT
    hour_start,
    COUNT(*) AS reading_count,
    MIN("timestamp") AS first_reading_at,
    MAX("timestamp") AS last_reading_at,
    ROUND(AVG("Motor_current"), 3) AS avg_motor_current_a,
    ROUND(MAX("Motor_current"), 3) AS max_motor_current_a,
    ROUND(AVG("Oil_temperature"), 3) AS avg_oil_temperature_c,
    ROUND(AVG("TP2"), 3) AS avg_compressor_pressure_bar,
    ROUND(AVG("TP3"), 3) AS avg_panel_pressure_bar,
    ROUND(AVG("Reservoirs"), 3) AS avg_reservoir_pressure_bar,
    ROUND(AVG("DV_eletric") * 100, 2) AS loaded_sample_pct,
    ROUND(AVG("COMP") * 100, 2) AS no_intake_sample_pct,
    ROUND(AVG(observed_interval_seconds), 3) AS avg_observed_interval_seconds,
    MAX(observed_interval_seconds) AS max_observed_interval_seconds
FROM readings_with_metrics
GROUP BY hour_start
ORDER BY hour_start
