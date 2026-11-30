"""Pathfinder: entry point and router.

Run with:  streamlit run app.py

This file runs before every page: it applies the theme once and defines the
sidebar navigation. To add a page, create the file in views/ and add an
st.Page(...) line below.

Page files live in views/, deliberately not pages/: Streamlit auto-runs files
in a folder named pages/ on a cold start, bypassing this router (no theme,
raw sidebar).
"""

import streamlit as st

from core.theme import setup_page

setup_page()

nav = st.navigation(
    {
        "": [
            st.Page("views/home.py", title="Home", icon=":material/home:", default=True),
            st.Page("views/explore.py", title="Explore", icon=":material/explore:"),
            st.Page("views/compare.py", title="Compare", icon=":material/compare_arrows:"),
            st.Page("views/programs.py", title="Programmes", icon=":material/school:", url_path="programs"),
            st.Page("views/ask.py", title="Ask", icon=":material/chat_bubble:"),
        ],
        "Developer": [
            st.Page("views/design_system.py", title="Design System", icon=":material/palette:"),
        ],
    }
)
nav.run()
