from datetime import timedelta

import pandas as pd
import streamlit as st

from dashboard.history_queries import (
    date_bounds, get_hourly, get_station_bounds, get_stations, hourly_grid,
)


def render_history():
    st.subheader("Station history")
    st.caption("Explore hourly bike and dock availability. All dates and hours are UTC.")
    if st.button("Refresh history"):
        get_stations.clear()
        get_station_bounds.clear()
        get_hourly.clear()
    try:
        stations = get_stations()
        if stations.empty:
            st.info("No stations available yet. Load station metadata to get started.")
            return
        labels = {int(r.station_id): f"{r.name} · {r.station_id}" for r in stations.itertuples()}
        station_id = st.selectbox("Station", options=list(labels), format_func=labels.get)
        bounds = get_station_bounds(station_id).iloc[0]
        if pd.isna(bounds["first_ts"]) or pd.isna(bounds["last_ts"]):
            st.info("This station has no observations yet. Choose another station.")
            return
        first = pd.Timestamp(int(bounds["first_ts"]), unit="s", tz="UTC").date()
        last = pd.Timestamp(int(bounds["last_ts"]), unit="s", tz="UTC").date()
        st.caption(f"Available observations: {first} to {last}")
        selected = st.date_input("Date range (up to 31 days)",
                                 value=(max(first, last - timedelta(days=6)), last),
                                 min_value=first, max_value=last, key=f"history_dates_{station_id}")
        if len(selected) != 2:
            st.info("Select a start and an end date.")
            return
        start, end = selected
        try:
            date_bounds(start, end)
        except ValueError as exc:
            st.warning(str(exc))
            return
        with st.spinner("Loading hourly availability…"):
            df = get_hourly(station_id, start, end)
        if df.empty:
            st.info("No observations in this date range. Try another range.")
            return
        grid = hourly_grid(df, start, end)
        count = int(df.observation_count.sum())
        samples = df.bike_sample_count.sum()
        weighted = (df.avg_bikes * df.bike_sample_count).sum() / samples if samples else None
        a, b, c = st.columns(3)
        a.metric("Observations", f"{count:,}")
        b.metric("Average bikes per observation", f"{weighted:.1f}" if weighted is not None else "—")
        c.metric("Hours with observations", f"{len(df)} / {len(grid)}")
        st.subheader("Hourly availability")
        st.line_chart(grid[["avg_bikes", "avg_docks"]].rename(columns={
            "avg_bikes": "Average bikes", "avg_docks": "Average docks"}), color=["#087f8c", "#f59e0b"])
        left, right = st.columns(2)
        with left:
            st.caption("Bike availability: minimum and maximum")
            st.line_chart(grid[["min_bikes", "max_bikes"]])
        with right:
            st.caption("Average bikes by type")
            st.line_chart(grid[["avg_mechanical", "avg_ebike"]])
        st.caption("Samples per hour")
        st.bar_chart(grid[["observation_count"]])
        st.caption("Missing readings are excluded from averages. Missing hours remain empty, not zero. "
                   "The shared dataset combines historical and live observations without source labels.")
        with st.expander("Hourly data and CSV export"):
            st.dataframe(df, hide_index=True, use_container_width=True)
            st.download_button("Download hourly CSV", df.to_csv(index=False).encode(),
                               file_name=f"station-{station_id}-{start}-{end}.csv", mime="text/csv")
    except Exception:
        st.error("History is temporarily unavailable. Check the database connection and try Refresh history.")
