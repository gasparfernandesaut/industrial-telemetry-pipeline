from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest


def test_dashboard_renders_daily_and_event_metrics() -> None:
    streamlit_testing = pytest.importorskip("streamlit.testing.v1")
    app_path = Path(__file__).resolve().parents[1] / "dashboard" / "app.py"

    daily_metrics = [
        {
            "reading_date": "2020-02-01",
            "reading_count": 10,
            "avg_oil_temperature_c": 50.0,
            "avg_motor_current_a": 1.0,
            "max_motor_current_a": 3.0,
            "loaded_sample_pct": 40.0,
            "max_observed_gap_seconds": 10.0,
        },
        {
            "reading_date": "2020-02-02",
            "reading_count": 12,
            "avg_oil_temperature_c": 55.0,
            "avg_motor_current_a": 2.0,
            "max_motor_current_a": 4.0,
            "loaded_sample_pct": 60.0,
            "max_observed_gap_seconds": 20.0,
        },
    ]
    periods = [
        ("before", "2020-01-31 23:00:00", "2020-02-01 00:00:00", 50.0),
        ("reported_event", "2020-02-01 00:00:00", "2020-02-01 01:00:00", 70.0),
        ("after", "2020-02-01 01:00:00", "2020-02-01 02:00:00", 60.0),
    ]
    event_metrics = [
        {
            "event_id": "event-1",
            "source_report_reference": "Report #1",
            "event_start": "2020-02-01 00:00:00",
            "event_end": "2020-02-01 01:00:00",
            "comparison_period": comparison_period,
            "period_start": period_start,
            "period_end": period_end,
            "reading_count": 10,
            "avg_oil_temperature_c": avg_oil_temperature,
            "avg_motor_current_a": 2.5,
            "max_motor_current_a": 4.0,
            "avg_compressor_pressure_bar": 8.0,
            "avg_panel_pressure_bar": 8.0,
            "avg_h1_pressure_bar": 1.0,
            "avg_dv_pressure_bar": 1.0,
            "avg_reservoir_pressure_bar": 8.0,
            "low_pressure_sample_pct": 1.0,
            "loaded_sample_pct": 50.0,
            "max_observed_gap_seconds": 10.0,
        }
        for comparison_period, period_start, period_end, avg_oil_temperature in periods
    ]

    with (
        patch(
            "metropt_pipeline.dashboard_data.load_daily_metrics",
            return_value=daily_metrics,
        ),
        patch(
            "metropt_pipeline.dashboard_data.load_event_context_metrics",
            return_value=event_metrics,
        ),
    ):
        app = streamlit_testing.AppTest.from_file(
            str(app_path),
            default_timeout=20,
        ).run()

    assert not app.exception
    assert not app.error
    assert [element.value for element in app.title] == [
        "MetroPT-3 | Compressor telemetry"
    ]
    assert len(app.metric) == 3
    assert len(app.selectbox) == 1
    assert len(app.dataframe) == 2
