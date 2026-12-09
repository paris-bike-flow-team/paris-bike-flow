from datetime import timedelta

import pandas as pd
import streamlit as st

from dashboard.history_queries import (
    date_bounds, get_hourly, get_station_bounds, get_stations, hourly_grid,
)


def render_history():
    """Render the station and period controls, availability charts and hourly CSV.

    Streamlit reruns the selection on interaction. Empty inputs or results
    produce explanatory messages; database failures show a generic error.
    """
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
        # Anchor presets to this station's last reading, including archived periods.
        st.caption(f"Available observations: {first} to {last}")
        period = st.radio("Period", ["Latest day", "Last 7 days", "Last 30 days", "Custom"],
                          index=1, horizontal=True, help="Relative to the latest reading at this station.")
        if period == "Custom":
            selected = st.date_input(
                "Date range (UTC, up to 31 days)",
                value=(max(first, last - timedelta(days=6)), last),
                min_value=first, max_value=last, key=f"history_dates_{station_id}",
            )
            if len(selected) != 2:
                st.info("Select a start and an end date.")
                return
            start, end = selected
        else:
            days = {"Latest day": 1, "Last 7 days": 7, "Last 30 days": 30}[period]
            start, end = max(first, last - timedelta(days=days - 1)), last
        st.caption(f"Showing {start} through {end} (UTC)")
        # Validate both inclusive UI dates before the data query.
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
        # Weight each hourly mean by its valid bike readings for the period card.
        weighted = (df.avg_bikes * df.bike_sample_count).sum() / samples if samples else None
        minimum = df.min_bikes.min()
        maximum = df.max_bikes.max()
        avg_card, min_card, max_card = st.columns(3)
        avg_card.metric("Average bikes", f"{weighted:.1f}" if weighted is not None else "—",
                        help="Average across observations with a bike reading.")
        min_card.metric("Minimum bikes", f"{minimum:.0f}" if pd.notna(minimum) else "—")
        max_card.metric("Maximum bikes", f"{maximum:.0f}" if pd.notna(maximum) else "—")
        st.caption(f"{count:,} observations · {len(df)} of {len(grid)} hours have readings")

        # Keep UTC wall-clock values in chart labels across browser time zones.
        grid.index = grid.index.tz_convert("UTC").tz_localize(None)
        st.subheader("Hourly bike availability")
        st.line_chart(grid[["avg_bikes"]].rename(columns={"avg_bikes": "Average bikes"}),
                      x_label="Hour (UTC)", y_label="Bikes", color="#087f8c", height=300)

        types, docks = st.columns(2)
        with types:
            st.subheader("Mechanical vs electric bikes")
            st.caption("For each UTC hour of day, compare the mean of its available hourly averages.")
            # Each observed hourly mean has equal weight within its UTC clock hour.
            by_hour = grid[["avg_mechanical", "avg_ebike"]].groupby(grid.index.hour).mean()
            by_hour.index = by_hour.index.map(lambda hour: f"{hour:02d}:00")
            st.bar_chart(by_hour.rename(columns={"avg_mechanical": "Mechanical", "avg_ebike": "Electric"}),
                         stack=False, x_label="Hour of day (UTC)", y_label="Average bikes",
                         color=["#7954a1", "#087f8c"], height=260)
        with docks:
            st.subheader("Available docks over time")
            st.caption("Average number of free docking spaces in each hour.")
            st.area_chart(grid[["avg_docks"]].rename(columns={"avg_docks": "Average docks"}),
                          x_label="Hour (UTC)", y_label="Free docks", color="#b26813", height=260)
        st.caption("Missing readings are excluded from averages. Missing hours remain empty, not zero. "
                   "The shared dataset combines historical and live observations without source labels.")
        with st.expander("Hourly data and CSV export"):
            # Export the observed SQL rows. The display grid also contains missing hours.
            st.dataframe(df, hide_index=True, use_container_width=True)
            st.download_button("Download hourly CSV", df.to_csv(index=False).encode(),
                               file_name=f"station-{station_id}-{start}-{end}.csv", mime="text/csv")
    except Exception:
        st.error("History is temporarily unavailable. Check the database connection and try Refresh history.")
