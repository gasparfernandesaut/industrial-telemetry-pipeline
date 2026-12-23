WITH ordered_readings AS (
    SELECT
        *,
        LAG("timestamp") OVER (ORDER BY "timestamp") AS previous_timestamp
    FROM {{ ref('stg_metropt_readings') }}
),
readings_with_gaps AS (
    SELECT
        CAST(DATE_TRUNC('day', "timestamp") AS DATE) AS reading_date,
        "timestamp",
        "Motor_current",
        "Oil_temperature",
        "TP2",
        "TP3",
        "Reservoirs",
        "DV_eletric",
        CASE
            WHEN previous_timestamp IS NULL THEN NULL
            ELSE DATE_DIFF('microsecond', previous_timestamp, "timestamp") / 1000000.0
        END AS observed_gap_seconds
    FROM ordered_readings
)
SELECT
    reading_date,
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
    MAX(observed_gap_seconds) AS max_observed_gap_seconds
FROM readings_with_gaps
GROUP BY reading_date
ORDER BY reading_date
