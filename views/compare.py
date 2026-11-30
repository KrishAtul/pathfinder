"""Compare: a job now vs. higher studies first, side by side, for one field."""

import plotly.graph_objects as go
import streamlit as st

from core import queries as q
from core.theme import (
    COLORS, FONTS, card, note, plotly_chart, section_title, source_badge_html, badges, stat, steps,
)

section_title(
    "Job or higher studies?",
    eyebrow="Compare",
    icon_name="route",
    subtitle="Two routes into the same field. Pick a field and read across.",
)

# -- Field picker (one row, defaults to ?field=) ----------------------------
fields = q.fields()
names = dict(zip(fields["slug"], fields["name"]))
default = st.query_params.get("field")
default = default if default in names else fields["slug"].iloc[0]
slug = st.segmented_control(
    "Field", options=list(names), format_func=names.get, default=default,
    label_visibility="collapsed", key="compare_field",
)
slug = slug or default  # segmented_control returns None if the user deselects
st.query_params["field"] = slug

job, studies = q.path_for(slug, "job"), q.path_for(slug, "higher_studies")
if not job or not studies:
    st.info("Both paths aren't available for this field yet.")
    st.stop()

field_programs = q.programs().query("field_slug == @slug")

# -- At a glance -----------------------------------------------------------
section_title("At a glance", eyebrow="Numbers", divider=True)
left, right = st.columns(2, gap="large")
for col, p, head, icon_name in ((left, job, "Start working", "briefcase"),
                                (right, studies, "Study further", "graduation-cap")):
    with col:
        card(p["title"], p["summary"], icon_name=icon_name, eyebrow=head)
        a, b = st.columns(2, gap="small")
        with a:
            stat("To senior level", f"{p['years_to_senior']} yrs", caption="typical", icon_name="clock")
        with b:
            stat("Pay range", q.format_lpa_range(p["salary_min_lpa"], p["salary_max_lpa"]),
                 caption="per year, India" if p["salary_min_lpa"] == p["salary_min_lpa"] else "depends on country",
                 icon_name="wallet")

# -- Pay -------------------------------------------------------------------
section_title("Pay range", eyebrow="Pay", subtitle="Early-career to senior, lakh rupees per year.", divider=True)
rows = [(p["title"], p["salary_min_lpa"], p["salary_max_lpa"]) for p in (studies, job)
        if p["salary_min_lpa"] == p["salary_min_lpa"]]  # skip NaN (pay varies by country)
if rows:
    fig = go.Figure()
    for i, (title, lo, hi) in enumerate(rows):
        color = COLORS["ink"] if title == job["title"] else COLORS["muted"]
        fig.add_bar(y=[title], x=[hi - lo], base=[lo], orientation="h", width=0.28,
                    marker=dict(color=color, line=dict(width=0)), showlegend=False,
                    hovertemplate=f"{title}: ₹{lo:g}–{hi:g} L<extra></extra>")
        for x, anchor, shift in ((lo, "right", -8), (hi, "left", 8)):
            fig.add_annotation(x=x, y=title, text=f"₹{x:g} L", showarrow=False, xanchor=anchor, xshift=shift,
                               font=dict(family=FONTS["mono"], size=12, color=COLORS["ink_2"]))
    hi_all = max(r[2] for r in rows)
    fig.update_xaxes(range=[0, hi_all * 1.15], showticklabels=False, showline=False)
    fig.update_yaxes(showline=False, ticksuffix="  ",
                     tickfont=dict(family=FONTS["body"], size=13, color=COLORS["ink_2"]))
    fig.update_layout(hovermode="closest")
    plotly_chart(fig, height=40 + 56 * len(rows), end_labels=False)
if len(rows) < 2:
    note(f"{studies['title']}: pay depends on the country you work in, so no INR range is shown.")

# -- Roadmap ---------------------------------------------------------------
section_title("The road", eyebrow="Path", subtitle="The usual steps from first role to senior.", divider=True)
left, right = st.columns(2, gap="large")
with left:
    steps(job["stages"], title="Start working", icon_name="briefcase")
with right:
    steps(studies["stages"], title="Study further", icon_name="graduation-cap")

# -- Requirements ----------------------------------------------------------
section_title("What it takes", eyebrow="Entry", divider=True)
left, right = st.columns(2, gap="large")
with left:
    card("To get hired", job["entry_requirements"], icon_name="briefcase")
with right:
    n = len(field_programs)
    card("To get admitted", studies["entry_requirements"], icon_name="graduation-cap",
         footer=f"{n} programmes in {field_programs['country'].nunique()} countries",
         href=f"programs?field={slug}")

badges(source_badge_html(job["source_verified"] and studies["source_verified"]))
note("Paths, years and pay are estimates for early planning. Programme fees and deadlines are on the Programmes page.")
