"""Local Streamlit dashboard for MetroPT daily compressor metrics."""

from __future__ import annotations

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from metropt_pipeline.dashboard_data import (
    load_daily_metrics,
    load_event_context_metrics,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "data" / "analytics" / "dbt.duckdb"
EVENT_CONTEXT_PATH = (
    PROJECT_ROOT / "data" / "analytics" / "reported_failure_event_context.parquet"
)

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

st.subheader("Reported air-leak windows and adjacent periods")
st.caption(
    "Each reported window is compared with immediately adjacent periods of equal duration. "
    "These periods are context, not verified healthy controls."
)

try:
    event_context = pd.DataFrame(load_event_context_metrics(EVENT_CONTEXT_PATH))
except FileNotFoundError as error:
    st.info(str(error))
else:
    event_context["event_start"] = pd.to_datetime(event_context["event_start"])
    event_context["event_end"] = pd.to_datetime(event_context["event_end"])
    event_context["period_start"] = pd.to_datetime(event_context["period_start"])
    event_context["period_end"] = pd.to_datetime(event_context["period_end"])
    event_context["event_label"] = event_context["event_start"].dt.strftime(
        "%Y-%m-%d",
    )
    event_context["analysis_interval"] = (
        event_context["period_start"].dt.strftime("%Y-%m-%d %H:%M")
        + " to "
        + event_context["period_end"].dt.strftime("%Y-%m-%d %H:%M")
    )
    event_context["period_label"] = event_context["comparison_period"].map(
        {
            "before": "Before",
            "reported_event": "Reported window",
            "after": "After",
        }
    )
    selected_events = event_context.loc[
        (event_context["event_end"].dt.date >= start_date)
        & (event_context["event_start"].dt.date <= end_date)
    ].copy()

    if selected_events.empty:
        st.info("No reported event windows fall in the selected date range.")
    else:
        period_order = ["Before", "Reported window", "After"]
        event_order = selected_events["event_label"].drop_duplicates().tolist()
        temperature_comparison = selected_events[
            ["event_label", "period_label", "avg_oil_temperature_c"]
        ]
        temperature_chart = (
            alt.Chart(temperature_comparison)
            .mark_bar()
            .encode(
                x=alt.X("event_label:N", title="Event start date", sort=event_order),
                xOffset=alt.XOffset("period_label:N", sort=period_order),
                y=alt.Y("avg_oil_temperature_c:Q", title="°C"),
                color=alt.Color(
                    "period_label:N",
                    title="Period",
                    sort=period_order,
                ),
                tooltip=[
                    alt.Tooltip("event_label:N", title="Event start date"),
                    alt.Tooltip("period_label:N", title="Period"),
                    alt.Tooltip(
                        "avg_oil_temperature_c:Q",
                        title="Average oil temperature (°C)",
                        format=".2f",
                    ),
                ],
            )
        )
        st.markdown("**Average oil temperature by comparison period**")
        st.altair_chart(temperature_chart)
        st.caption("Bars are shown side by side; each bar is one period's average.")

        display_columns = {
            "event_label": "Event start date",
            "period_label": "Period",
            "analysis_interval": "Analysis interval",
            "reading_count": "Readings",
            "avg_oil_temperature_c": "Average oil temperature (°C)",
            "avg_motor_current_a": "Average motor current (A)",
            "max_motor_current_a": "Maximum motor current (A)",
            "loaded_sample_pct": "Loaded sample share (%)",
            "max_observed_gap_seconds": "Largest sample gap (s)",
        }
        display_table = selected_events[list(display_columns)].rename(
            columns=display_columns,
        )
        styled_table = display_table.style.format(
            {
                "Average oil temperature (°C)": "{:.2f}",
                "Average motor current (A)": "{:.2f}",
                "Maximum motor current (A)": "{:.2f}",
                "Loaded sample share (%)": "{:.2f}",
                "Largest sample gap (s)": "{:.0f}",
            },
        )
        st.dataframe(
            styled_table,
            hide_index=True,
        )
        st.caption(
            "Analysis intervals show the defined window boundaries, not necessarily "
            "the first and last observed readings. Before includes its start but not "
            "its end; Reported window includes both ends; After excludes its start "
            "but includes its end. Times are shown without timezone conversion."
        )

        temperature_by_period = selected_events.pivot(
            index="event_id",
            columns="comparison_period",
            values="avg_oil_temperature_c",
        ).dropna(subset=["before", "reported_event", "after"])
        higher_temperature_count = (
            (temperature_by_period["reported_event"] > temperature_by_period["before"])
            & (temperature_by_period["reported_event"] > temperature_by_period["after"])
        ).sum()
        st.write(
            f"Average oil temperature was higher during the reported window than in "
            f"both adjacent periods for {higher_temperature_count} of "
            f"{len(temperature_by_period)} displayed events."
        )
        st.caption(
            "Counts include observed readings only. Gaps are attributed to the later "
            "reading; the post-event period for the June report includes the maintenance "
            "time listed by UCI."
        )
