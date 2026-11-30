"""Pathfinder: entry point and router.

Run with:  streamlit run app.py

This file runs before every page: it applies the theme once, registers the
pages and resets a page's flow when the user leaves it. To add a page, create
the file in views/, add an st.Page(...) line below and a card on Home.

There is no sidebar: Home is the hub (four cards) and every sub-page has
"Back to Home" and a breadcrumb, so a menu would only duplicate them.

Page files live in views/, deliberately not pages/: Streamlit auto-runs files
in a folder named pages/ on a cold start, bypassing this router (no theme,
raw page menu).

Navigation rules: nothing moves the user to another page except the four Home
cards and labelled buttons ("Back to Home", "Open Careers").
"""

import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from core.theme import section_title, setup_page, theme_toggle

load_dotenv(Path(__file__).parent / ".env")  # local settings; never overrides a real env var
setup_page()

# Developer pages (Design System, at /design_system) exist only on a developer's machine. Render
# sets RENDER=true on hosted services, so there the URL doesn't exist. PATHFINDER_DEV=1 / 0
# overrides either way.
_dev_flag = os.environ.get("PATHFINDER_DEV")
SHOW_DEV_PAGES = _dev_flag == "1" if _dev_flag in ("0", "1") else os.environ.get("RENDER") != "true"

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


pages = {
    "": [
        st.Page("views/home.py", title="Home", icon=":material/home:", default=True),
        st.Page("views/explore.py", title="Explore", icon=":material/explore:"),
        careers,
        st.Page(compare_moved, title="Careers has moved", url_path="compare", visibility="hidden"),
        st.Page("views/programs.py", title="Programmes", icon=":material/school:", url_path="programs"),
        st.Page("views/ask.py", title="Ask", icon=":material/chat_bubble:"),
    ],
}
if SHOW_DEV_PAGES:
    pages["Developer"] = [st.Page("views/design_system.py", title="Design System", icon=":material/palette:")]
nav = st.navigation(pages, position="hidden")  # no sidebar menu; Home is the hub

# Page changed (Home card, Back to Home or a typed URL): reset every page flow and the URL.
if st.session_state.get("_pf_page") != nav.url_path:
    if "_pf_page" in st.session_state:
        for k in [k for k in st.session_state if str(k).startswith(PAGE_STATE_PREFIXES)]:
            del st.session_state[k]
    st.query_params.clear()
    st.session_state["_pf_page"] = nav.url_path

# Light/dark toggle, top-right on every page. It stores the choice for every page path.
theme_toggle([pg.url_path for group in pages.values() for pg in group])

nav.run()
