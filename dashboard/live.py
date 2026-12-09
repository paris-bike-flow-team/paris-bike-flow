import pandas as pd
import psycopg
import streamlit as st

from dashboard.freshness import calculate_freshness
from dashboard.live_map import create_live_map
from dashboard.live_queries import get_latest_stations


def reset_filters():
    """Restore the default filter values."""
    st.session_state["live_search"] = ""
    st.session_state["live_availability"] = "All stations"
    st.session_state["live_bike_type"] = "Any bike type"
    st.session_state["live_docks_only"] = False
    st.session_state.pop("live_selected_station", None)


def render_sidebar():
    """Render sidebar filter controls."""

    with st.sidebar:
        st.header("🚲 Live map")
        st.subheader("Filters")

        st.text_input(
            "Search station",
            placeholder="Station name or ID",
            key="live_search",
        )

        st.selectbox(
            "Bike availability",
            [
                "All stations",
                "5+ bikes",
                "1–4 bikes",
                "No bikes",
                "Unavailable or unknown",
            ],
            key="live_availability",
        )

        st.radio(
            "Bike type",
            [
                "Any bike type",
                "Mechanical bikes available",
                "Electric bikes available",
            ],
            key="live_bike_type",
        )

        st.checkbox(
            "Only stations with available docks",
            key="live_docks_only",
        )

        st.button(
            "Reset filters",
            on_click=reset_filters,
            use_container_width=True,
        )

        st.divider()

        st.caption(
            "Live observations collected every 60 seconds."
        )

def filter_stations(df):
    """Apply selected filters to live station data."""

    search = st.session_state["live_search"]
    availability = st.session_state["live_availability"]
    bike_type = st.session_state["live_bike_type"]
    docks_only = st.session_state["live_docks_only"]

    filtered = df.copy()

    if search.strip():
        search = search.strip()

        filtered = filtered[
            filtered["station_name"].str.contains(
                search, case=False, regex=False, na=False
            )
            | filtered["station_id"].astype(str).str.contains(
                search, regex=False, na=False
            )
        ]

    operational = (
        filtered["is_installed"].eq(1).fillna(False)
        & filtered["is_renting"].eq(1).fillna(False)
    )

    known = operational & filtered["bikes_available"].notna()

    if availability == "5+ bikes":
        filtered = filtered[
            known & (filtered["bikes_available"] >= 5)
        ]

    elif availability == "1–4 bikes":
        filtered = filtered[
            known & filtered["bikes_available"].between(1, 4)
        ]

    elif availability == "No bikes":
        filtered = filtered[
            known & (filtered["bikes_available"] == 0)
        ]

    elif availability == "Unavailable or unknown":
        filtered = filtered[~known]

    if bike_type != "Any bike type":
        rentable = (
            filtered["is_installed"].eq(1).fillna(False)
            & filtered["is_renting"].eq(1).fillna(False)
        )

        column = (
            "mechanical_bikes"
            if bike_type == "Mechanical bikes available"
            else "electric_bikes"
        )

        filtered = filtered[
            rentable & (filtered[column] > 0)
        ]

    if docks_only:
        filtered = filtered[
            filtered["is_installed"].eq(1).fillna(False)
            & filtered["is_returning"].eq(1).fillna(False)
            & (filtered["docks_available"] > 0)
        ]

    return filtered


def render_kpis(df):
    """Display citywide availability indicators."""

    col1, col2, col3, col4 = st.columns(4)

    with col1, st.container(border=True):
        st.metric(
            "🚲 Available bikes",
            f"{df['bikes_available'].sum():,.0f}",
        )

    with col2, st.container(border=True):
        st.metric(
            "⚡ Electric bikes",
            f"{df['electric_bikes'].sum():,.0f}",
        )

    with col3, st.container(border=True):
        st.metric(
            "🅿️ Available docks",
            f"{df['docks_available'].sum():,.0f}",
        )

    with col4, st.container(border=True):
        st.metric(
            "📍 Reporting stations",
            f"{len(df):,}",
        )

def render_freshness(df):
    """Display pipeline and source freshness separately."""

    status = df["freshness_status"].iloc[0]
    collection_age = df["pipeline_age_minutes"].max()
    source_age = df["source_age_minutes"].median()

    message = (
        f"Pipeline status: {status} · "
        f"Collection age: {collection_age:.2f} min"
    )

    if status == "Fresh":
        st.success(message)
    elif status == "Stale":
        st.error(message)
    else:
        st.warning(message)

    st.caption(
        f"Median source-reported age: {source_age:.2f} min. "
        "Recent collection does not guarantee recent source timestamps."
    )


def format_count(value):
    """Format a station count without hiding missing values."""
    return "Unknown" if pd.isna(value) else f"{value:,.0f}"


def render_station_details(df):
    """Display details for a selected station."""

    st.subheader("Station details")

    station_ids = df["station_id"].tolist()

    station_names = dict(
        zip(df["station_id"], df["station_name"], strict=True)
    )

    selected_id = st.selectbox(
        "Select a station",
        options=station_ids,
        format_func=lambda station_id: (
            f"{station_names[station_id]} ({station_id})"
        ),
        key="live_selected_station",
    )

    station = df.loc[
        df["station_id"] == selected_id
    ].iloc[0]

    with st.container(border=True):
        st.markdown(f"**{station['station_name']}**")
        st.caption(f"Station ID: {selected_id}")

        st.metric(
            "Available bikes",
            format_count(station["bikes_available"]),
        )

        col1, col2 = st.columns(2)

        col1.metric(
            "Mechanical",
            format_count(station["mechanical_bikes"]),
        )

        col2.metric(
            "Electric",
            format_count(station["electric_bikes"]),
        )

        col3, col4 = st.columns(2)

        col3.metric(
            "Free docks",
            format_count(station["docks_available"]),
        )

        col4.metric(
            "Capacity",
            format_count(station["capacity"]),
        )

        installed = station["is_installed"]
        renting = station["is_renting"]
        returning = station["is_returning"]

        rental_open = (
            pd.notna(installed)
            and pd.notna(renting)
            and installed == 1
            and renting == 1
        )

        return_open = (
            pd.notna(installed)
            and pd.notna(returning)
            and installed == 1
            and returning == 1
        )

        if rental_open:
            st.success("Rentals enabled")
        else:
            st.warning("Rentals unavailable or unknown")

        if return_open:
            st.success("Returns enabled")
        else:
            st.warning("Returns unavailable or unknown")


def render_station_table(df):
    """Display sortable station comparison results."""

    st.subheader("Station comparison")

    results = df[
        [
            "station_id",
            "station_name",
            "bikes_available",
            "mechanical_bikes",
            "electric_bikes",
            "docks_available",
            "capacity",
        ]
    ].rename(
        columns={
            "station_id": "Station ID",
            "station_name": "Station",
            "bikes_available": "Available bikes",
            "mechanical_bikes": "Mechanical",
            "electric_bikes": "Electric",
            "docks_available": "Free docks",
            "capacity": "Capacity",
        }
    )

    st.dataframe(
        results,
        hide_index=True,
        use_container_width=True,
        height=300,
    )


@st.fragment(run_every="60s")
def _render_live_dashboard():
    """Refresh live observations and dashboard content."""

    try:
        df = calculate_freshness(get_latest_stations())
    except psycopg.Error:
        st.error(
            "Live data is temporarily unavailable. "
            "Check the database connection and refresh."
        )
        return

    if df.empty:
        st.warning("No station observations available.")
        return

    render_kpis(df)
    render_freshness(df)

    filtered = filter_stations(df)

    st.divider()

    st.caption(
        f"Showing {len(filtered):,} of {len(df):,} stations"
    )

    if filtered.empty:
        st.info("No stations match your search and filters.")
        return

    map_col, details_col = st.columns([3, 2])

    with map_col:
        st.subheader("Live station map")

        st.markdown(
            "🟢 5+ bikes | 🟠 1–4 bikes | "
            "🔴 No bikes | ⚪ Unavailable"
        )

        st.pydeck_chart(
            create_live_map(filtered),
            height=500,
            key=(
                f"live_map_{st.session_state['live_search']}_"
                f"{st.session_state['live_availability']}_"
                f"{st.session_state['live_bike_type']}_"
                f"{st.session_state['live_docks_only']}"
            ),
        )

    with details_col:
        render_station_details(filtered)

    st.divider()

    render_station_table(filtered)

    st.caption(
        "Dashboard refreshes automatically every 60 seconds."
    )


def render_live_dashboard():
    """Render sidebar controls and the auto-refreshing dashboard."""
    render_sidebar()
    _render_live_dashboard()

