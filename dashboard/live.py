import psycopg
import streamlit as st

from dashboard.freshness import calculate_freshness
from dashboard.live_map import create_live_map
from dashboard.live_queries import get_latest_stations


def filter_stations(df):
    """Filter stations by search and availability."""
    st.subheader("Find a station")

    col1, col2 = st.columns(2)

    with col1:
        search = st.text_input(
            "Search station",
            placeholder="Enter station name or ID",
        )

    with col2:
        availability = st.selectbox(
            "Bike availability",
            [
                "All stations",
                "5+ bikes",
                "1–4 bikes",
                "No bikes",
                "Unavailable or unknown",
            ],
        )

    col3, col4 = st.columns(2)

    with col3:
        bike_type = st.selectbox(
            "Bike type",
            [
                "Any bike type",
                "Mechanical bikes available",
                "Electric bikes available",
            ],
        )

    with col4:
        docks_only = st.checkbox(
            "Only stations with available docks"
        )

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


def _render_live_dashboard():
    df = calculate_freshness(get_latest_stations())

    if df.empty:
        st.warning("No station observations available.")
        return

    # Citywide metrics remain independent of filters.
    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Stations", f"{len(df):,}")

    col2.metric(
        "Available bikes",
        f"{df['bikes_available'].sum():,.0f}",
    )

    col3.metric(
        "Available docks",
        f"{df['docks_available'].sum():,.0f}",
    )

    col4.metric(
        "Collection age",
        f"{df['pipeline_age_minutes'].max():.2f} min",
    )

    status = df["freshness_status"].iloc[0]

    if status == "Fresh":
        st.success("Pipeline status: Fresh")
    elif status == "Delayed":
        st.warning("Pipeline status: Delayed")
    elif status == "Stale":
        st.error("Pipeline status: Stale")
    else:
        st.warning("Pipeline status: Unknown")

    source_age = df["source_age_minutes"].median()

    st.caption(
        f"Median source-reported age: {source_age:.2f} min. "
        "Recent collection does not guarantee recent source timestamps."
    )

    st.divider()

    # Search and filters.
    filtered = filter_stations(df)

    st.caption(
        f"Showing {len(filtered):,} of {len(df):,} stations"
    )

    if filtered.empty:
        st.info("No stations match your search and filters.")
        return

    # Interactive map.
    st.subheader("Station availability")

    st.markdown(
        "🟢 5+ bikes | 🟠 1–4 bikes | "
        "🔴 No bikes | ⚪ Unavailable or unknown"
    )

    st.pydeck_chart(create_live_map(filtered))

    # Filtered station results.
    st.subheader("Station results")

    results = filtered[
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
            "docks_available": "Available docks",
            "capacity": "Capacity",
        }
    )

    st.dataframe(
        results,
        hide_index=True,
        use_container_width=True,
    )

    st.caption(
        "Dashboard refreshes automatically every 60 seconds."
    )


@st.fragment(run_every="60s")
def render_live_dashboard():
    try:
        _render_live_dashboard()
    except psycopg.Error:
        st.error(
            "Live data is temporarily unavailable. "
            "Check the database connection and refresh."
        )