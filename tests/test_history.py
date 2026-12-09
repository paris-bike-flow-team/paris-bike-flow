from datetime import date
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from dashboard.history_queries import date_bounds, hourly_grid
from dashboard.db import get_database_config


def test_date_bounds_are_utc_and_end_exclusive():
    """A single day ends at the next UTC midnight; reversed and 32-day spans fail."""
    assert date_bounds(date(2026, 1, 1), date(2026, 1, 1)) == (1767225600, 1767312000)
    with pytest.raises(ValueError):
        date_bounds(date(2026, 1, 2), date(2026, 1, 1))
    with pytest.raises(ValueError):
        date_bounds(date(2026, 1, 1), date(2026, 2, 1))


def test_missing_hours_are_not_zero():
    """A single zero reading survives expansion to 24 hours; the next hour is missing."""
    frame = pd.DataFrame({"hour_start": pd.to_datetime(["2026-01-01T10:00Z"]), "avg_bikes": [0]})
    grid = hourly_grid(frame, date(2026, 1, 1), date(2026, 1, 1))
    assert len(grid) == 24
    assert grid.iloc[10].avg_bikes == 0
    assert pd.isna(grid.iloc[11].avg_bikes)


def test_cloud_config_uses_cloud_credentials(monkeypatch):
    """Select the cloud endpoint from test environment values without a database call."""
    monkeypatch.setenv("POSTGRES_TARGET", "cloud")
    for key, value in {"HOST": "proxy", "PORT": "5433", "DB": "velib", "USER": "reader", "PASSWORD": "test-only"}.items():
        monkeypatch.setenv(f"CLOUD_POSTGRES_{key}", value)
    config = get_database_config()
    assert config["host"] == "proxy"
    assert config["port"] == 5433
    assert config["dbname"] == "velib"


def test_history_ui_empty_and_connection_failure():
    """Mock an empty catalog and a failure; the UI explains both and hides error details."""
    script = "from dashboard.history import render_history\nrender_history()"
    with patch("dashboard.history.get_stations", return_value=pd.DataFrame()):
        app = AppTest.from_string(script).run()
        assert not app.exception
        assert "No stations" in app.info[0].value
    with patch("dashboard.history.get_stations", side_effect=RuntimeError("secret-password")):
        app = AppTest.from_string(script).run()
        assert not app.exception
        assert "temporarily unavailable" in app.error[0].value
        assert "secret-password" not in app.error[0].value


def test_history_ui_metrics_and_station_filter():
    """Use two hours with unequal sample counts to check the cards and user controls."""
    stations = pd.DataFrame({"station_id": [1, 2], "name": ["A", "B"]})
    bounds = pd.DataFrame({"first_ts": [1764604800], "last_ts": [1767265200]})
    hourly = pd.DataFrame({
        "hour_start": pd.to_datetime(["2026-01-01T10:00Z", "2026-01-01T11:00Z"]),
        "avg_bikes": [10., 20.], "min_bikes": [8, 20], "max_bikes": [12, 20],
        "avg_docks": [20., 10.], "avg_mechanical": [7., 15.], "avg_ebike": [3., 5.],
        "observation_count": [3, 1], "bike_sample_count": [2, 1], "dock_sample_count": [3, 1],
    })
    with patch("dashboard.history.get_stations", return_value=stations), \
         patch("dashboard.history.get_station_bounds", return_value=bounds), \
         patch("dashboard.history.get_hourly", return_value=hourly) as query:
        app = AppTest.from_string("from dashboard.history import render_history\nrender_history()").run()
        assert not app.exception
        assert not app.error
        assert {m.label: m.value for m in app.metric} == {
            "Average bikes": "13.3", "Minimum bikes": "8", "Maximum bikes": "20",
        }
        assert {h.value for h in app.subheader} >= {"Hourly bike availability", "Mechanical vs electric bikes", "Available docks over time"}
        assert app.get("download_button")[0].label == "Download hourly CSV"
        app.selectbox[0].select(2).run()
        assert not app.exception
        assert query.call_args.args[0] == 2
        app.radio[0].set_value("Latest day").run()
        assert query.call_args.args[1:] == (date(2026, 1, 1), date(2026, 1, 1))
        app.radio[0].set_value("Custom").run()
        app.date_input[0].set_value((date(2025, 12, 31), date(2026, 1, 1))).run()
        assert query.call_args.args[1:] == (date(2025, 12, 31), date(2026, 1, 1))


def test_unified_app_switches_to_history():
    """With empty data on both pages, switching views renders the History empty state."""
    with patch("dashboard.live.get_latest_stations", return_value=pd.DataFrame(columns=[
        "snapshot_at", "last_reported_at"])), \
         patch("dashboard.history.get_stations", return_value=pd.DataFrame()):
        app = AppTest.from_file(Path(__file__).resolve().parents[1] / "dashboard/app.py").run()
        assert not app.exception
        assert "No station observations" in app.warning[0].value
        app.radio[0].set_value("History").run()
        assert not app.exception
        assert "No stations" in app.info[0].value
