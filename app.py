"""Pathfinder: entry point and router.

Run with:  streamlit run app.py

This file runs before every page: it applies the theme once, defines the
sidebar navigation and resets a page's flow when the user leaves it. To add a
page, create the file in views/ and add an st.Page(...) line below.

Page files live in views/, deliberately not pages/: Streamlit auto-runs files
in a folder named pages/ on a cold start, bypassing this router (no theme,
raw sidebar).

Navigation rules: nothing moves the user to another page except the sidebar,
the four Home cards and labelled buttons ("Back to Home", "Open Careers").
"""

import streamlit as st

from core.theme import section_title, setup_page

setup_page()

# Session-state keys owned by each page's flow. They are cleared whenever the
# user switches page, so every page starts fresh and nothing leaks between pages.
# Ask's chat and profile are deliberately kept.
PAGE_STATE_PREFIXES = ("explore_", "careers_", "prog_", "cmp-")

careers = st.Page("views/careers.py", title="Careers", icon=":material/work:", url_path="careers")


def compare_moved() -> None:
    """Old /compare links: say where the page went; move only on an explicit click."""
    section_title("Careers has moved", eyebrow="Page renamed", icon_name="briefcase",
                  subtitle="The Compare page is now called Careers.")
    if st.button("Open Careers", type="primary", key="open_careers"):
        st.switch_page(careers)


nav = st.navigation(
    {
        "": [
            st.Page("views/home.py", title="Home", icon=":material/home:", default=True),
            st.Page("views/explore.py", title="Explore", icon=":material/explore:"),
            careers,
            st.Page(compare_moved, title="Careers has moved", url_path="compare", visibility="hidden"),
            st.Page("views/programs.py", title="Programmes", icon=":material/school:", url_path="programs"),
            st.Page("views/ask.py", title="Ask", icon=":material/chat_bubble:"),
        ],
        "Developer": [
            st.Page("views/design_system.py", title="Design System", icon=":material/palette:"),
        ],
    }
)

# Page changed (sidebar, Home card or Back to Home): reset every page flow and the URL.
if st.session_state.get("_pf_page") != nav.url_path:
    if "_pf_page" in st.session_state:
        for k in [k for k in st.session_state if str(k).startswith(PAGE_STATE_PREFIXES)]:
            del st.session_state[k]
    st.query_params.clear()
    st.session_state["_pf_page"] = nav.url_path

nav.run()
