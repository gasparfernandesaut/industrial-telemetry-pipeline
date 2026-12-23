# Industrial Telemetry Pipeline

[![Tests](https://github.com/gasparfernandesaut/industrial-telemetry-pipeline/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/gasparfernandesaut/industrial-telemetry-pipeline/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

An end-to-end data engineering portfolio project built with the public
[MetroPT-3 railway compressor dataset](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset).
It turns raw industrial telemetry into validated Parquet, tested SQL analytics,
and an interactive local dashboard.

The project emphasizes reproducible ingestion, explicit data-quality rules,
observable sampling gaps, and careful interpretation of reported failure
windows. It is an analytics pipeline, not a fault-prediction model.

![Dashboard overview with the date-range selector and daily oil temperature, motor current, and loaded-sample charts.](principal.png)

*Dashboard overview: select a date range to explore daily telemetry.*

## Contents

- [What this project demonstrates](#what-this-project-demonstrates)
- [Results at a glance](#results-at-a-glance)
- [Analysis and findings](#analysis-and-findings)
  - [Dataset profile and hourly metrics](#dataset-profile-and-hourly-metrics)
  - [Reported air-leak windows](#reported-air-leak-windows)
  - [Pressure signals and low-pressure switch](#pressure-signals-and-low-pressure-switch)
  - [How to read the comparison](#how-to-read-the-comparison)
- [Pipeline architecture](#pipeline-architecture)
- [Quick start](#quick-start)
  - [Requirements](#requirements)
  - [Build the data products](#build-the-data-products)
  - [Run the dashboard](#run-the-dashboard)
- [dbt and continuous integration](#dbt-and-continuous-integration)
- [Repository structure](#repository-structure)
- [Data source and citation](#data-source-and-citation)
- [Study guide in Portuguese](#study-guide-in-portuguese)

## What this project demonstrates

- Downloading and profiling a large CSV without loading it all into memory.
- Validating schema, timestamps, numeric fields, and binary sensor domains.
- Producing typed Parquet data and analytical outputs with DuckDB.
- Building documented dbt models with data-quality tests.
- Comparing published air-leak windows with adjacent periods of equal duration.
- Presenting results and their limitations in a local Streamlit dashboard.
- Testing the pipeline, dashboard, and dbt models in GitHub Actions.

## Results at a glance

| Area | Result |
| --- | --- |
| Source data | 1,516,948 readings across 17 columns |
| Initial data-quality scan | No missing values, invalid numeric values, malformed-width rows, duplicate adjacent timestamps, or out-of-order timestamps found |
| Most common observed interval | 10 seconds; intervals are irregular |
| Largest observed gap | 172,918 seconds, about 48 hours; gaps are retained, not interpolated |
| Hourly analytics | 4,416 observed hour buckets covering all 1,516,948 readings |
| Reported air-leak windows | 4 source-reported windows containing 29,954 observed readings in total |

These are results from the current MetroPT-3 source file and the four windows
recorded in `reference/reported_failure_events.csv`. The pipeline can regenerate
them from the source rather than relying on committed raw data.

## Analysis and findings

### Dataset profile and hourly metrics

The source CSV has 17 columns: an unnamed source index, a timestamp, and 15
sensor signals. The initial scan found that the source index increases by 10
for every row, timestamps are ordered, and the eight digital signals contain
only `0` and `1`. The most common interval between readings is 10 seconds, but
the largest observed gap is 172,918 seconds (48 hours, 1 minute, 58 seconds).

The hourly SQL output contains 4,416 buckets and accounts for every source
reading. Hours with no readings are not fabricated. A gap is reported in the
hour containing the later reading; long gaps therefore remain visible instead
of being treated as continuous operation. Load percentages are shares of
observed readings, not estimates of elapsed operating time.

### Reported air-leak windows

The UCI dataset lists four air-leak report windows. The event table associates
readings with those published time ranges; it does not label individual rows as
confirmed failures. In the current run, 29,954 readings fell inside the four
windows:

| Reported window (source time) | Readings | Mean oil temperature (°C) | Mean motor current (A) | Loaded sample share |
| --- | ---: | ---: | ---: | ---: |
| 2020-04-18 00:00 to 23:59 | 8,657 | 74.131 | 5.604 | 98.95% |
| 2020-05-29 23:30 to 2020-05-30 06:00 | 2,360 | 75.871 | 5.566 | 99.19% |
| 2020-06-05 10:00 to 2020-06-07 14:30 | 17,315 | 75.517 | 5.494 | 100.00% |
| 2020-07-15 14:30 to 19:00 | 1,622 | 83.906 | 5.510 | 97.35% |

Times are reproduced as supplied by UCI; the source does not declare a
timezone. The event-context analysis compares each reported window with the
immediately adjacent periods of the same elapsed duration. The values below
are means for each period, in `before -> reported window -> after` order:

| Reported window | Mean oil temperature (°C) | Mean motor current (A) | Loaded sample share |
| --- | --- | --- | --- |
| 2020-04-18 | 50.442 -> 74.131 -> 61.920 | 0.452 -> 5.604 -> 2.008 | 2.38% -> 98.95% -> 17.58% |
| 2020-05-29 to 2020-05-30 | 64.395 -> 75.871 -> 64.826 | 1.925 -> 5.566 -> 1.857 | 14.61% -> 99.19% -> 10.48% |
| 2020-06-05 to 2020-06-07 | 64.286 -> 75.517 -> 64.997 | 1.880 -> 5.494 -> 2.288 | 12.93% -> 100.00% -> 16.81% |
| 2020-07-15 | 75.751 -> 83.906 -> 70.816 | 4.800 -> 5.510 -> 3.001 | 52.94% -> 97.35% -> 19.03% |

Across all four comparisons, the reported window has a higher mean oil
temperature, mean motor current, and loaded sample share than both adjacent
periods. This does not mean the events have unusually high sampled current
peaks: each event's maximum sampled motor current is lower than the maximum in
at least one adjacent period.

### Pressure signals and low-pressure switch

The event-context output includes averages for all five pressure signals and
the share of samples where `LPS` is active. The following values describe the
reported windows only:

| Reported window | TP2 (bar) | TP3 (bar) | H1 (bar) | DV_pressure (bar) | Reservoirs (bar) | LPS active sample share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2020-04-18 | 8.518 | 8.812 | 0.079 | 1.879 | 8.813 | 0.00% |
| 2020-05-29 to 2020-05-30 | 8.175 | 8.402 | 0.071 | 1.925 | 8.404 | 0.00% |
| 2020-06-05 to 2020-06-07 | 7.892 | 8.018 | -0.007 | 2.016 | 8.020 | 1.14% |
| 2020-07-15 | 8.265 | 8.207 | 0.247 | -0.009 | 8.205 | 32.68% |

In these four event-context comparisons, mean TP2 is higher during the
reported window than in both adjacent periods in 4 of 4 cases; mean H1 is lower
in 4 of 4. These are descriptive patterns in period averages, not evidence that
either signal detects or causes an air leak. Averages can hide short-lived
changes. The UCI documentation describes `LPS` as active below 7 bar; its
percentage here is a share of observed samples, not a share of elapsed time.

![Dashboard pressure analysis with the signal selector, TP2 comparison chart, and pressure measurements table.](pressoes.png)

*Example pressure view with TP2 selected. Scroll the table to inspect all periods.*

### How to read the comparison

- `Before` and `After` have the same elapsed duration as the corresponding
  reported window. They are nearby context, not verified healthy control
  periods.
- `Before` includes its start and excludes its end. The reported window
  includes both endpoints. `After` excludes its start and includes its end.
- The displayed analysis interval gives the defined window boundaries, not
  necessarily the timestamps of the first and last readings found in it.
- Irregular sampling means equal-duration periods can contain different
  numbers of readings. Averages are calculated across observed readings and
  are not time-weighted.
- Coverage differs between periods. The April `before` period has 6,295
  readings and a 14,092-second maximum gap; the June `after` period has 11,133
  readings and a 77,305-second maximum gap. The latter also includes
  maintenance time listed by UCI.
- UCI repeats report number `#1`; the reference file preserves both reports
  as separate events with distinct event IDs.
- Source timestamps have no declared timezone. They are kept as naive
  timestamps without timezone conversion.

The event windows and their source references are maintained in
[`reference/reported_failure_events.csv`](reference/reported_failure_events.csv).
The reproducible SQL is in
[`reported_failure_event_metrics.sql`](src/metropt_pipeline/sql/reported_failure_event_metrics.sql)
and
[`reported_failure_event_context.sql`](src/metropt_pipeline/sql/reported_failure_event_context.sql).

## Pipeline architecture

```mermaid
flowchart LR
    UCI[UCI MetroPT-3 archive] --> DL[Download and extract]
    DL --> CSV[Local raw CSV]
    CSV --> PROF[Streaming profile]
    CSV --> VAL[Schema and data validation]
    VAL --> PARQ[Typed Parquet]
    PARQ --> HOURLY[Hourly DuckDB SQL]
    PARQ --> EVENTS[Reported-window metrics]
    PARQ --> CONTEXT[Equal-duration event context]
    PARQ --> DBT[dbt staging and daily metrics]
    DBT --> DASH[Local Streamlit dashboard]
    CONTEXT --> DASH
```

Raw data and generated outputs are local and excluded from Git. The pipeline
does not silently fill missing readings, interpolate gaps, or apply
undocumented physical thresholds to sensor values.

## Quick start

### Requirements

- Python 3.11, 3.12, 3.13, or 3.14.
- Internet access for the initial dataset download.
- Approximately 208 MB for the source archive, plus space for local outputs.

Create and activate a virtual environment. For Windows PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If Python 3.14 is not installed, replace `-3.14` with another supported
version. On macOS or Linux, create and activate the environment with:

```bash
python3.14 -m venv .venv
source .venv/bin/activate
```

Install the project, tests, dbt, and dashboard dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[dev,dashboard]"
```

Run the automated tests:

```bash
python -m pytest
```

The tests use small fixtures and do not require downloading the full dataset.

### Build the data products

Download and profile the source, then validate it and create the typed Parquet
layer:

```bash
metropt-download
metropt-profile
metropt-validate
metropt-build
```

The source CSV is saved to
`data/raw/MetroPT3(AirCompressor).csv`. The validated Parquet file is saved to
`data/processed/metropt.parquet`. Validation checks the expected columns,
required values, numeric fields, timestamps, source index order, and binary
signal domains. Irregular timestamp gaps are allowed and preserved.

Build the analytical outputs:

```bash
metropt-metrics
metropt-failure-events
metropt-event-context
dbt build --project-dir dbt --profiles-dir dbt
```

These commands produce separate hourly, reported-window, event-context, and
daily dbt data products. `metropt-metrics` and the dbt daily model are distinct
analytics; neither is an input to the other.

| Command | Output | Purpose |
| --- | --- | --- |
| `metropt-profile` | JSON in the terminal | Profile row counts, values, and observed timestamp intervals |
| `metropt-validate` | JSON in the terminal | Check the source data contract |
| `metropt-build` | `data/processed/metropt.parquet` | Write the validated, typed reading layer |
| `metropt-metrics` | `data/analytics/hourly_compressor_metrics.parquet` | Calculate hourly sensor and sampling-gap metrics |
| `metropt-failure-events` | `data/analytics/reported_failure_event_metrics.parquet` | Summarize readings inside the UCI-reported windows |
| `metropt-event-context` | `data/analytics/reported_failure_event_context.parquet` | Compare each event with adjacent equal-duration periods |
| `dbt build` | `data/analytics/dbt.duckdb` | Build and test the staging view and daily metrics model |

All commands accept `--help`. The dbt source defaults to
`data/processed/metropt.parquet`; set `METROPT_PARQUET_PATH` to use another
Parquet file.

### Run the dashboard

After building the Parquet layer, dbt model, and event-context output, start
the local dashboard:

```bash
streamlit run dashboard/app.py
```

It reads the daily dbt model and event-context Parquet file. The dashboard
shows daily oil temperature, motor current, loaded sample share, and the
largest observed sampling gap. Its event section shows oil-temperature
comparisons, the analysis intervals and operating metrics, plus a selectable
chart and table for the five pressure signals.

The dashboard runs locally; it is not a hosted service. In its event tables,
`Readings` is the number of observations in a defined period. The analysis
interval labels are the period boundaries, not necessarily the timestamps of
the first and last observations.

## dbt and continuous integration

The dbt project in [`dbt/`](dbt/) reads the validated Parquet file through a
DuckDB external source. It builds a staging view and daily compressor metrics
with schema descriptions and data tests.

To generate the dbt documentation site locally:

```bash
dbt docs generate --project-dir dbt --profiles-dir dbt
```

The [GitHub Actions workflow](.github/workflows/tests.yml) runs the Python
tests, a Streamlit `AppTest` smoke test, and the dbt build/tests on pushes,
pull requests, and manual dispatch. It tests Python 3.11 and 3.14 and uses a
small generated Parquet fixture for dbt, so CI does not download the full
source dataset.

## Repository structure

```text
dashboard/                  Local Streamlit application
dbt/                        Staging and daily dbt models and data tests
reference/                  UCI-reported event windows
scripts/                    Small helpers, including the dbt CI fixture
src/metropt_pipeline/        Python pipeline, dashboard data access, and SQL
tests/                      Python tests using local fixtures
data/                       Downloaded and generated local files (git-ignored)
```

## Data source and citation

- **Dataset:** [MetroPT-3 Dataset](https://archive.ics.uci.edu/dataset/791/metropt+3+dataset)
- **Publisher:** UCI Machine Learning Repository
- **Citation:** Davari, N. et al. (2021), [MetroPT-3 Dataset](https://doi.org/10.24432/C5VW3R)
- **Dataset license:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Project code license:** [MIT](LICENSE)

The UCI documentation describes the sampling frequency inconsistently (1 Hz
in one section and 0.1 Hz in another). This project therefore profiles the
timestamps actually present in the file instead of assuming a fixed frequency.
The source archive is approximately 208 MB; raw data is downloaded locally
and is intentionally not committed to this repository. The MIT license applies to this repository's code; the dataset remains under
CC BY 4.0 and must be attributed according to its terms.

## Study guide in Portuguese

For a step-by-step explanation of the pipeline and its analysis in Portuguese,
see the [beginner's study guide](docs/guia-de-estudo.md).
