"""Home page: what Pathfinder does, and the three ways in."""

import streamlit as st

from core.theme import card, section_title

section_title(
    "Pathfinder",
    eyebrow="Higher studies or a job",
    icon_name="compass",
    subtitle="Work out whether to start working or keep studying, field by field, with the numbers side by side.",
)

a, b, c = st.columns(3, gap="medium")
with a:
    card("Explore fields", "Skills, demand, pay and the road in, for each field.",
         icon_name="compass", href="explore", footer="Explore")
with b:
    card("Compare paths", "A job now or a master's first, side by side.",
         icon_name="route", href="compare", footer="Compare")
with c:
    card("Find programmes", "Master's programmes with fees, deadlines and sources.",
         icon_name="graduation-cap", href="programs", footer="Programmes")
