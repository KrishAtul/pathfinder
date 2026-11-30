"""Home page."""

import streamlit as st

from core.theme import section_title

section_title(
    "Pathfinder",
    eyebrow="Higher studies or a job",
    icon_name="compass",
    subtitle="Helping students choose between higher studies and jobs.",
)
st.caption("Project scaffold is in place. Features coming soon.")
