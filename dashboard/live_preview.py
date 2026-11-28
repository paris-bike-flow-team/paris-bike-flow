"""Provide a standalone preview of live Vélib' station availability.

This module presents a simplified live dashboard independently of the
unified application in dashboard/app.py.

It reuses the shared query, freshness and geographic visualization
modules to display station availability from PostgreSQL.

The live preview refreshes every 60 seconds while its Streamlit
session is active.

Related architecture decisions:
    ADR-007: Indexed PostgreSQL table.
    ADR-008: Unified PostgreSQL storage.
    ADR-010: Streamlit visualization.
"""

import streamlit as st

from dashboard.freshness import calculate_freshness
from dashboard.live_map import create_live_map
from dashboard.live_queries import get_latest_stations

st.set_page_config(
    page_title="Paris Bike Flow",
    page_icon="🚲",
    layout="wide",
)

st.title("🚲 Paris Bike Flow")
st.caption("Latest collected Vélib station availability")


@st.fragment(run_every="60s")
def render_live_dashboard():
    """Render the standalone live station availability preview.

    Retrieves the latest global snapshot, calculates freshness,
    displays summary metrics and renders the interactive station map.

    Empty query results are handled with a warning instead of
    attempting to render unavailable station data.

    Each fragment rerun retrieves the latest available database
    observations without triggering a new source API request.
    """
    df = calculate_freshness(get_latest_stations())

    if df.empty:
        st.warning("No station observations available.")
        return

    # Summarize availability across stations in the latest snapshot.
    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Stations",
        f"{len(df):,}",
    )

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

    # All returned observations share the global snapshot timestamp,
    # so their pipeline freshness classification should be identical.
    status = df["freshness_status"].iloc[0]

    if status == "Fresh":
        st.success("Pipeline status: Fresh")
    elif status == "Delayed":
        st.warning("Pipeline status: Delayed")
    elif status == "Stale":
        st.error("Pipeline status: Stale")
    else:
        st.warning("Pipeline status: Unknown")

    # Source-reported timestamps may differ between stations.
    # The median summarizes their age independently of collection age.
    source_age = df["source_age_minutes"].median()

    st.caption(
        f"Median source-reported age: {source_age:.2f} min. "
        "Recent collection does not guarantee recent source timestamps."
    )

    st.subheader("Station availability")

    st.markdown(
        "🟢 5+ bikes | 🟠 1–4 bikes | "
        "🔴 No bikes | ⚪ Unavailable or unknown"
    )

    st.pydeck_chart(create_live_map(df))

    st.caption(
        "Dashboard refreshes automatically every 60 seconds."
    )


render_live_dashboard()