"""Unified entry point for local Docker and Cloud SQL deployments."""
import sys
from pathlib import Path

# Also supports `streamlit run dashboard/app.py` outside Docker.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from dashboard.history import render_history
from dashboard.live import render_live_dashboard

st.set_page_config(page_title="Paris Bike Flow", page_icon="🚲", layout="wide")
st.title("🚲 Paris Bike Flow")
st.caption("Vélib availability across Paris · live conditions and station history")
page = st.radio("Explore", ["Live map", "History"], horizontal=True, label_visibility="collapsed")
if page == "History":
    render_history()
else:
    try:
        render_live_dashboard()
    except Exception:
        st.error("Live data is temporarily unavailable. Check the database connection and refresh.")
