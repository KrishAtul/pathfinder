"""Pathfinder: entry point and router.

Run with:  streamlit run app.py

This file runs before every page: it applies the theme once and defines the
sidebar navigation. Page content lives in pages/. To add a page, create the
file there and add an st.Page(...) line below.
"""

import streamlit as st

from core.theme import setup_page

setup_page()

nav = st.navigation(
    {
        "": [
            st.Page("pages/home.py", title="Home", icon=":material/home:", default=True),
        ],
        "Developer": [
            st.Page("pages/design_system.py", title="Design System", icon=":material/palette:"),
        ],
    }
)
nav.run()
