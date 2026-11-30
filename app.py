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

careers = st.Page("views/careers.py", title="Careers", icon=":material/work:", url_path="careers")


def compare_redirect() -> None:
    """Old /compare links (the page was renamed to Careers) forward to /careers, keeping ?field=."""
    st.switch_page(careers, query_params=st.query_params.to_dict())


nav = st.navigation(
    {
        "": [
            st.Page("views/home.py", title="Home", icon=":material/home:", default=True),
            st.Page("views/explore.py", title="Explore", icon=":material/explore:"),
            careers,
            st.Page(compare_redirect, title="Careers", url_path="compare", visibility="hidden"),
            st.Page("views/programs.py", title="Programmes", icon=":material/school:", url_path="programs"),
            st.Page("views/ask.py", title="Ask", icon=":material/chat_bubble:"),
        ],
        "Developer": [
            st.Page("views/design_system.py", title="Design System", icon=":material/palette:"),
        ],
    }
)
nav.run()
