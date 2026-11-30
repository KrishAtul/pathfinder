"""Explore: a grid of career fields; ?field=<slug> opens one field's detail view."""

import plotly.graph_objects as go
import streamlit as st

from core import queries as q
from core.theme import (
    back_link, badge_html, badges, card, chips, note, plotly_chart, section_title,
    source_badge_html, stat, steps,
)

FIELD_ICONS = {"ai-ml": "brain", "cybersecurity": "shield-check", "full-stack": "code-xml"}
TREND_LABEL = {"rising": "Rising", "stable": "Stable", "declining": "Declining"}


def grid() -> None:
    """All fields as cards. One idea: pick a field."""
    section_title(
        "Explore fields",
        eyebrow="Explore",
        icon_name="compass",
        subtitle="Pick a field to see the skills it needs, where demand is heading, what it pays and how to get there.",
    )
    fields = q.fields()
    programs = q.programs()
    cols = st.columns(3, gap="medium")
    for i, f in enumerate(fields.to_dict("records")):
        n_prog = int((programs["field_slug"] == f["slug"]).sum())
        with cols[i % 3]:
            card(
                f["name"],
                f["summary"],
                icon_name=FIELD_ICONS.get(f["slug"], "layers"),
                eyebrow=f"{TREND_LABEL[f['demand_trend']]} demand",
                footer=f"{q.format_lpa_range(f['salary_min_lpa'], f['salary_max_lpa'])} · {n_prog} programmes",
                href=f"?field={f['slug']}",
            )


def detail(f: dict) -> None:
    """One field, one idea per section: overview, skills, demand, pay, roadmap."""
    back_link("explore", "All fields")

    # -- Overview ---------------------------------------------------------
    section_title(f["name"], eyebrow="Field", icon_name=FIELD_ICONS.get(f["slug"], "layers"), subtitle=f["summary"])
    badges(
        badge_html(f"{TREND_LABEL[f['demand_trend']]} demand", "solid"),
        badge_html(f"Difficulty {f['difficulty']} / 5"),
        source_badge_html(f["source_verified"]),
    )

    # -- Pay and effort ---------------------------------------------------
    section_title("At a glance", eyebrow="Numbers", divider=True)
    c1, c2, c3 = st.columns(3, gap="medium")
    with c1:
        stat("Early-career pay", q.format_lpa_range(f["salary_min_lpa"], f["salary_max_lpa"]),
             caption="per year, India", icon_name="wallet")
    with c2:
        stat("Demand", TREND_LABEL[f["demand_trend"]], caption="hiring trend",
             icon_name={"rising": "trending-up", "declining": "trending-down"}.get(f["demand_trend"], "chart-line"))
    with c3:
        stat("Difficulty", f"{f['difficulty']} / 5", caption="learning curve to a first job", icon_name="target")

    # -- Skills -----------------------------------------------------------
    section_title("Key skills", eyebrow="Learn", subtitle="What employers look for, roughly in the order to learn it.", divider=True)
    chips(f["key_skills"])

    # -- Demand -----------------------------------------------------------
    section_title("Demand over time", eyebrow="Trend",
                  subtitle=f"{f['name']} against the other fields. Index: 2020 = 100.", divider=True)
    demand = q.demand()
    fig = go.Figure()
    for slug, rows in demand.groupby("field_slug", sort=False):
        fig.add_scatter(x=rows["year"], y=rows["demand_index"], name=rows["field_name"].iloc[0],
                        mode="lines", hovertemplate="%{y:.0f}<extra>%{fullData.name}</extra>")
    fig.update_xaxes(dtick=1, range=[demand["year"].min() - 0.15, demand["year"].max() + 0.15])
    plotly_chart(fig, height=320, highlight=f["name"])
    verified = bool(demand.loc[demand["field_slug"] == f["slug"], "source_verified"].all())
    note("Source: " + ("verified." if verified else
         "illustrative estimate, not measured hiring data. Replace data/field_demand.csv with a published series."))

    # -- Roadmap ----------------------------------------------------------
    section_title("Roadmap", eyebrow="Path", subtitle="Two ways in. Compare them side by side on the Compare page.", divider=True)
    job, studies = q.path_for(f["slug"], "job"), q.path_for(f["slug"], "higher_studies")
    left, right = st.columns(2, gap="large")
    with left:
        if job:
            steps(job["stages"], title="Start working", icon_name="briefcase")
    with right:
        if studies:
            steps(studies["stages"], title="Study further", icon_name="graduation-cap")

    # -- Next steps -------------------------------------------------------
    section_title("Go further", eyebrow="Next", divider=True)
    n_prog = int((q.programs()["field_slug"] == f["slug"]).sum())
    a, b = st.columns(2, gap="medium")
    with a:
        card("Compare paths", "Job now or study first? See time, pay and requirements side by side.",
             icon_name="route", href=f"compare?field={f['slug']}", footer="Compare")
    with b:
        card("See programmes", f"{n_prog} master's programmes in this field, with fees and deadlines.",
             icon_name="graduation-cap", href=f"programs?field={f['slug']}", footer="Programmes")


slug = st.query_params.get("field")
selected = q.field(slug)
if slug and not selected:
    st.query_params.clear()
    st.info("That field wasn't found. Showing all fields.")
if selected:
    detail(selected)
else:
    grid()
