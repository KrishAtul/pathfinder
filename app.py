"""Pathfinder: entry point for the Streamlit app.

Run with:  streamlit run app.py
"""

import streamlit as st

from core.theme import apply_theme

st.set_page_config(page_title="Pathfinder", page_icon="🧭", layout="wide")
apply_theme()

st.title("🧭 Pathfinder")
st.caption("Helping students choose between higher studies and jobs.")
st.info("Project scaffold is in place. Features coming soon.")
