"""Home page: the hub. Four cards lead to the four tools; every sub-page leads back here."""

import streamlit as st

from core.theme import choice_card, section_title

section_title(
    "Pathfinder",
    eyebrow="Higher studies or a job",
    icon_name="compass",
    subtitle="Work out whether to start working or keep studying, field by field, with the numbers side by side.",
)

# (key, title, body, icon, footer, page). The whole card is a button: a click switches
# page in-app, without reloading the browser.
CARDS = [
    ("explore", "Explore fields", "Skills, demand, pay and the road in, for each field.",
     "compass", "Explore", "views/explore.py"),
    ("careers", "Careers", "Roles, skills, pay and the road to them.",
     "briefcase", "Careers", "views/careers.py"),
    ("programs", "Find programmes", "Master's programmes with fees, deadlines and sources.",
     "graduation-cap", "Programmes", "views/programs.py"),
    ("ask", "Ask the advisor", "Questions answered from Pathfinder's data, tailored to your profile.",
     "message-circle", "Ask", "views/ask.py"),
]

for row in (CARDS[:2], CARDS[2:]):
    for col, (key, title, body, icon_name, footer, page) in zip(st.columns(2, gap="medium"), row):
        with col:
            if choice_card(f"home-{key}", title, body, icon_name=icon_name, footer=footer):
                st.switch_page(page)
