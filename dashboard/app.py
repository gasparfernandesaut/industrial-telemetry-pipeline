"""Local Streamlit dashboard for MetroPT daily compressor metrics."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from metropt_pipeline.dashboard_data import load_daily_metrics

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "data" / "analytics" / "dbt.duckdb"

st.set_page_config(page_title="MetroPT-3 Compressor Dashboard", layout="wide")
st.title("MetroPT-3 | Compressor telemetry")
st.caption("Daily summaries built from the validated Parquet data with dbt and DuckDB.")

try:
    daily_metrics = pd.DataFrame(load_daily_metrics(DATABASE_PATH))
except (FileNotFoundError, ValueError) as error:
    st.error(str(error))
    st.stop()

if daily_metrics.empty:
    st.error("The daily dbt model contains no readings to display.")
    st.stop()

daily_metrics["reading_date"] = pd.to_datetime(daily_metrics["reading_date"])
minimum_date = daily_metrics["reading_date"].min().date()
maximum_date = daily_metrics["reading_date"].max().date()

start_date, end_date = st.slider(
    "Date range",
    min_value=minimum_date,
    max_value=maximum_date,
    value=(minimum_date, maximum_date),
    format="YYYY-MM-DD",
)

selected_metrics = daily_metrics.loc[
    daily_metrics["reading_date"].dt.date.between(start_date, end_date)
].copy()

if selected_metrics.empty:
    st.info("No readings are available in the selected date range.")
    st.stop()

largest_gap_hours = selected_metrics["max_observed_gap_seconds"].max() / 3600
reading_total = int(selected_metrics["reading_count"].sum())

reading_column, day_column, gap_column = st.columns(3)
reading_column.metric("Readings in range", f"{reading_total:,}")
day_column.metric("Days with readings", len(selected_metrics))
gap_column.metric("Largest observed gap", f"{largest_gap_hours:.1f} h")

temperature_column, current_column = st.columns(2)
with temperature_column:
    st.subheader("Average daily oil temperature")
    temperature_chart = selected_metrics.set_index("reading_date")[
        ["avg_oil_temperature_c"]
    ].rename(columns={"avg_oil_temperature_c": "Oil temperature (°C)"})
    st.line_chart(temperature_chart, y_label="°C")

with current_column:
    st.subheader("Average daily motor current")
    current_chart = selected_metrics.set_index("reading_date")[
        ["avg_motor_current_a"]
    ].rename(columns={"avg_motor_current_a": "Motor current (A)"})
    st.line_chart(current_chart, y_label="A")

st.subheader("Loaded sample share")
load_chart = selected_metrics.set_index("reading_date")[
    ["loaded_sample_pct"]
].rename(columns={"loaded_sample_pct": "Loaded samples (%)"})
st.line_chart(load_chart, y_label="%")

st.caption(
    "Loaded sample share is the percentage of observed readings with the load signal active, "
    "not an estimate of elapsed operating time. The largest gap is attributed to the date "
    "of the later reading; timestamps are kept without timezone conversion."
)
