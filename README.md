# Industrial Telemetry Pipeline

[![Tests](https://github.com/gasparfernandesaut/industrial-telemetry-pipeline/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/gasparfernandesaut/industrial-telemetry-pipeline/actions/workflows/tests.yml)

A portfolio data-engineering project built around the public MetroPT-3 railway compressor telemetry dataset. The goal is to create a reproducible pipeline that ingests industrial sensor data, validates it, and prepares it for analytical workloads.

## Why this project

Industrial automation experience transfers naturally to telemetry, equipment monitoring, and data quality. This project focuses on the engineering work behind those use cases rather than treating the dataset as only a machine-learning exercise.

## Data source

- **Dataset:** [MetroPT-3 Dataset](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset)
- **Publisher:** UCI Machine Learning Repository
- **Data:** approximately 1.5 million readings from sensors on a train compressor
- **License:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Citation:** Davari, N. et al. (2021), [MetroPT-3 Dataset](https://doi.org/10.24432/C5VW3R)

The UCI page describes the sampling frequency inconsistently (1 Hz in one section and 0.1 Hz in another). The pipeline will profile the observed timestamps rather than assume a frequency.

The source archive is approximately 208 MB. Raw data is downloaded locally and intentionally excluded from Git.

## Current status

- [x] Reproducible dataset download
- [x] Streaming schema and timestamp profiling
- [x] Data-quality checks, typed Parquet output, and automated tests
- [x] Hourly analytical SQL model with automated result tests
- [x] Reported failure-event enrichment and SQL analysis
- [x] CI tests on minimum and maximum supported Python versions
- [x] dbt staging, daily model, and data tests
- [x] Local dashboard for daily compressor metrics
- [ ] Optional AWS S3/Athena extension

## Quick start

Requires Python 3.11 through 3.14.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
metropt-download
pytest
```

The CSV is saved under `data/raw/MetroPT3(AirCompressor).csv`.

To print a streaming profile of the CSV:

```powershell
metropt-profile
```

The profiler reports row and column counts, missing or invalid values, numeric ranges, and timestamp intervals without loading the complete CSV into memory.

To validate the source and build the typed Parquet layer:

```powershell
metropt-validate
metropt-build
metropt-metrics
metropt-failure-events
metropt-event-context
```

The Parquet file is written to `data/processed/metropt.parquet`. The build stops if the source schema, required values, timestamps, index order, numeric values, or binary signal domains fail validation. Irregular timestamp gaps are allowed and preserved; no undocumented physical thresholds are imposed on sensor values.

`metropt-metrics` calculates hourly compressor metrics from the Parquet layer.

The SQL model is in `src/metropt_pipeline/sql/hourly_compressor_metrics.sql`; the result is written to `data/analytics/hourly_compressor_metrics.parquet`. It includes hourly sensor averages and peaks, counts and boundaries, the share of readings whose load signal is active, and observed timestamp interval statistics. The percentages describe the share of samples, not elapsed time, because the source sampling intervals are irregular. Read `reading_count` and the interval fields alongside percentages, especially in hours containing long outages.

`metropt-failure-events` joins telemetry readings to the failure windows reported by UCI and writes `data/analytics/reported_failure_event_metrics.parquet`. The source event table is recorded in `reference/reported_failure_events.csv`; the corresponding SQL is in `src/metropt_pipeline/sql/reported_failure_event_metrics.sql`. The join preserves reported events even if no readings fall inside a window.

## Initial data profile

The downloaded file contains 1,516,948 rows and 17 columns: an unnamed index column, a timestamp, and 15 sensor signals. No missing or non-numeric values or malformed-width rows were found in the initial scan. Timestamps are ordered, and the most common interval is 10 seconds, but intervals vary. The largest observed gap is about 48 hours, so downstream analysis must preserve gaps rather than assume continuous sampling.

The eight digital signals contain only `0` and `1` in the source file. The index increases by 10 for every row. The profile did not find missing fields, malformed-width rows, invalid numeric values, duplicate adjacent timestamps, or out-of-order timestamps.

## Hourly metrics

The SQL model produces 4,416 observed hourly buckets and preserves all 1,516,948 readings. The largest interval between adjacent readings is 172,918 seconds (about 48 hours); it is reported in the hour containing the later reading. Hours with no readings are not generated. Load and no-intake percentages are sample shares, not estimates of elapsed operating time.

The UCI page describes the telemetry as unlabeled and separately lists four reported air-leak windows. The event enrichment summarizes readings inside those reported windows; it does not claim that individual sensor rows are confirmed fault labels, and it is not a predictive-maintenance model. The source repeats report number `#1`, so the reference file retains distinct event IDs and preserves each source reference rather than silently deduplicating them. The source timestamps have no declared timezone; they are kept as naive timestamps without conversion.

The current run matched 29,954 readings across the four reported windows:

| Reported window | Readings | Average oil temperature (°C) | Loaded sample share |
| --- | ---: | ---: | ---: |
| 2020-04-18 | 8,657 | 74.131 | 98.95% |
| 2020-05-29 to 2020-05-30 | 2,360 | 75.871 | 99.19% |
| 2020-06-05 to 2020-06-07 | 17,315 | 75.517 | 100.00% |
| 2020-07-15 | 1,622 | 83.906 | 97.35% |

These are descriptive summaries of the published time windows only. They are not normal-vs-failure comparisons and do not establish that a signal caused or detected a failure.

### Comparing reported events with adjacent periods

Run `metropt-event-context` to compare each reported window with immediately adjacent periods of the same elapsed duration. The dashboard table shows each period's start and end in the `Analysis interval` column; these are window boundaries, not necessarily the first and last observed readings. The period before includes its start but excludes its end, the reported window includes both ends, and the period after excludes its start but includes its end. Source timestamps have no declared timezone and are shown without conversion.

The event comparison also summarizes all five analog pressure signals (TP2, TP3, H1, DV_pressure, and Reservoirs) in bar, plus the share of observed samples where the low-pressure switch (`LPS`) is active. The dashboard includes a selector to plot each pressure measure. Pressure values are period averages and may hide brief transients; `LPS` activates below 7 bar according to the [UCI dataset documentation](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset). Its percentage is a share of samples, not elapsed time.

| Reported window | Average oil temperature (°C), before → event → after | Average motor current (A), before → event → after | Loaded sample share (%), before → event → after |
| --- | --- | --- | --- |
| 2020-04-18 | 50.442 → 74.131 → 61.920 | 0.452 → 5.604 → 2.008 | 2.38 → 98.95 → 17.58 |
| 2020-05-29 to 2020-05-30 | 64.395 → 75.871 → 64.826 | 1.925 → 5.566 → 1.857 | 14.61 → 99.19 → 10.48 |
| 2020-06-05 to 2020-06-07 | 64.286 → 75.517 → 64.997 | 1.880 → 5.494 → 2.288 | 12.93 → 100.00 → 16.81 |
| 2020-07-15 | 75.751 → 83.906 → 70.816 | 4.800 → 5.510 → 3.001 | 52.94 → 97.35 → 19.03 |

In all four comparisons, the reported window has a higher mean oil temperature and mean motor current than both adjacent periods. The load signal is also active in a greater share of samples during each reported window. However, the maximum sampled motor current during each event is lower than the maximum in at least one adjacent period; the pattern is in the averages and operating-state signal, not an unusually high observed current peak.

These periods are useful context, not verified healthy controls. Sample coverage is uneven: for example, the day before the April report has 6,295 readings versus 8,657 during the report and includes a 14,092-second sampling gap. The comparison after the June report includes the maintenance time listed by UCI and has a 77,305-second gap. Percentages therefore describe observed samples, not elapsed time. The reported windows are not per-reading fault labels, so these differences do not show that a signal detected or caused an air leak.

The reproducible comparison is written to `data/analytics/reported_failure_event_context.parquet`; the SQL is in `src/metropt_pipeline/sql/reported_failure_event_context.sql`.

## Planned architecture

```text
UCI dataset
    -> local raw CSV
    -> schema and timestamp profiling
    -> schema and data-quality validation
    -> typed Parquet analytical layer
    -> hourly SQL metrics and quality tests
    -> reported-event enrichment
    -> equal-duration event-context comparisons
    -> optional AWS S3 and Athena
```

The first version runs locally and has no cloud costs. Cloud deployment will be an optional later milestone.

## Continuous integration

The [GitHub Actions workflow](.github/workflows/tests.yml) runs the Python tests and builds/tests the dbt models on pushes, pull requests, and manual dispatch, using Python 3.11 and 3.14 (the declared minimum and maximum). The dbt job uses a tiny generated Parquet fixture and does not download the raw dataset.

## dbt models

The dbt project is in `dbt/`. It reads the validated Parquet file through a DuckDB external source, creates a staging view, and builds daily compressor summaries with model descriptions and data tests.

After running `metropt-build` and `metropt-metrics`, execute:

```powershell
dbt build --project-dir dbt --profiles-dir dbt
dbt docs generate --project-dir dbt --profiles-dir dbt
```

By default, dbt reads `data/processed/metropt.parquet` and stores its local DuckDB database at `data/analytics/dbt.duckdb`. Set `METROPT_PARQUET_PATH` to use another input file. Daily load percentages are sample shares, and observed gaps are attributed to the date of the later reading; neither should be interpreted as elapsed operating time.

## Local dashboard

Install the optional dashboard dependency along with the development tools:

```powershell
python -m pip install -e ".[dev,dashboard]"
metropt-download
metropt-build
dbt build --project-dir dbt --profiles-dir dbt
metropt-event-context
streamlit run dashboard/app.py
```

The dashboard reads `data/analytics/dbt.duckdb` and displays daily oil temperature, motor current, loaded sample share, and the largest observed timestamp gap for a selectable date range. It also compares the reported air-leak windows with adjacent periods of equal duration. The comparison chart shows period averages side by side in before, reported-window, after order, not as a sum, with a selector for the pressure signal. These comparisons are descriptive context, not verified healthy controls or evidence of causation. The dashboard is local; percentages represent observed samples, not elapsed operating time, and gaps are attributed to the date of the later reading.
