import streamlit as st

from dashboard.freshness import calculate_freshness
from dashboard.live_map import create_live_map
from dashboard.live_queries import get_latest_stations

def _render_live_dashboard():
    df = calculate_freshness(get_latest_stations())

    if df.empty:
        st.warning("No station observations available.")
        return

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

    st.subheader("Station availability")

    st.markdown(
        "🟢 5+ bikes | 🟠 1–4 bikes | "
        "🔴 No bikes | ⚪ Unavailable or unknown"
    )

    st.pydeck_chart(create_live_map(df))

    st.caption(
        "Dashboard refreshes automatically every 60 seconds."
    )


@st.fragment(run_every="60s")
def render_live_dashboard():
    # Fragment reruns execute independently of the top-level app.
    try:
        _render_live_dashboard()
    except Exception:
        st.error("Live data is temporarily unavailable. Check the database connection and refresh.")
