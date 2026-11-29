
"""Unified Streamlit entry point for Paris Bike Flow.

Provides a single application for exploring live Vélib' station availability
and historical trends.

Supports both local Docker and Cloud SQL deployments. Database connectivity,
queries and visualization logic are delegated to dedicated dashboard modules.

Related architecture decisions:
    ADR-008: Unified PostgreSQL storage.
    ADR-009: Cloud deployment.
    ADR-010: Streamlit visualization.
"""

import sys
from pathlib import Path

# Add the repository root to the Python import path so dashboard modules
# can also be imported when Streamlit is launched directly outside Docker.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from dashboard.history import render_history
from dashboard.live import render_live_dashboard

# Shared application configuration and branding.
st.set_page_config(page_title="Paris Bike Flow", page_icon="🚲", layout="wide")
st.title("🚲 Paris Bike Flow")
st.caption("Vélib availability across Paris · live conditions and station history")

# Render only the selected dashboard view, keeping live and historical
# visualization responsibilities in their respective modules.
page = st.radio(
    "Explore",
    ["Live map", "History"],
    horizontal=True,
    label_visibility="collapsed",
)

if page == "History":
    render_history()
else:
    render_live_dashboard()
