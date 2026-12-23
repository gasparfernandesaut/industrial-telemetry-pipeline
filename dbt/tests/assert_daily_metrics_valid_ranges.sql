SELECT
    reading_date,
    loaded_sample_pct,
    max_observed_gap_seconds
FROM {{ ref('daily_compressor_metrics') }}
WHERE loaded_sample_pct IS NULL
   OR loaded_sample_pct < 0
   OR loaded_sample_pct > 100
   OR max_observed_gap_seconds < 0
