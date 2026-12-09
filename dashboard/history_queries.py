from datetime import datetime, time, timedelta, timezone
from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard.db import query_frame

HOURLY_QUERY = (Path(__file__).resolve().parents[1] / "database/hourly_snapshots.sql").read_text()
MAX_DAYS = 31


def date_bounds(start, end):
    """Convert two inclusive calendar dates to UTC Unix-second bounds.

    Return midnight on the start date and midnight after the end date.
    Raise ValueError for reversed dates or a selection longer than 31 days.
    """
    if end < start or (end - start).days >= MAX_DAYS:
        raise ValueError("Choose an ordered date range of at most 31 days.")
    return (
        int(datetime.combine(start, time.min, timezone.utc).timestamp()),
        int(datetime.combine(end + timedelta(days=1), time.min, timezone.utc).timestamp()),
    )


@st.cache_data(ttl=300, max_entries=16, show_spinner=False)
def get_stations():
    """Return station IDs and names ordered for the picker, cached for five minutes."""
    return query_frame("SELECT station_id, name FROM public.stations ORDER BY name, station_id")


@st.cache_data(ttl=300, max_entries=256, show_spinner=False)
def get_station_bounds(station_id):
    """Return one row with the first and last epoch seconds for a station ID.

    Both values are SQL NULL when the station has no snapshots. The UI uses
    these endpoints to limit its date picker and anchor the period presets.
    """
    # Two bounded index probes avoid scanning the historical backfill.
    return query_frame("""
        SELECT
          (SELECT src_ts FROM public.snapshots WHERE station_id = %s
           ORDER BY src_ts ASC LIMIT 1) AS first_ts,
          (SELECT src_ts FROM public.snapshots WHERE station_id = %s
           ORDER BY src_ts DESC LIMIT 1) AS last_ts
    """, (int(station_id), int(station_id)))


@st.cache_data(ttl=60, max_entries=256, show_spinner=False)
def get_hourly(station_id, start, end):
    """Fetch observed hours for one station and two inclusive dates.

    Cache this selection for 60 seconds. Return UTC hour_start timestamps and
    numeric metrics and counts in chronological order for display and export.
    """
    start_ts, end_ts = date_bounds(start, end)
    df = query_frame(HOURLY_QUERY, {
        "station_id": int(station_id), "start_ts": start_ts, "end_ts": end_ts,
    })
    df["hour_start"] = pd.to_datetime(df["hour_start"], utc=True)
    for column in df.columns.drop("hour_start"):
        df[column] = pd.to_numeric(df[column], errors="coerce")
    return df


def hourly_grid(df, start, end):
    """Align the hourly result with every UTC hour in the selected date range.

    Return a chart DataFrame indexed by hour_start. Reindexing introduces
    missing values for unobserved hours and preserves recorded zeros. The
    observed-hours input stays available for the CSV and coverage count.
    """
    start_ts, end_ts = date_bounds(start, end)
    index = pd.date_range(pd.Timestamp(start_ts, unit="s", tz="UTC"),
                          pd.Timestamp(end_ts, unit="s", tz="UTC"),
                          freq="h", inclusive="left", name="hour_start")
    return df.set_index("hour_start").reindex(index)
