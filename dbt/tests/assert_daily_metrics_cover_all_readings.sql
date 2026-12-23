WITH source_count AS (
    SELECT COUNT(*) AS row_count
    FROM {{ ref('stg_metropt_readings') }}
),
daily_count AS (
    SELECT SUM(reading_count) AS row_count
    FROM {{ ref('daily_compressor_metrics') }}
)
SELECT
    source_count.row_count AS source_row_count,
    daily_count.row_count AS daily_row_count
FROM source_count
CROSS JOIN daily_count
WHERE source_count.row_count <> daily_count.row_count
   OR daily_count.row_count IS NULL
