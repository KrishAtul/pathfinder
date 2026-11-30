"""Explore: a searchable grid of career fields; ?field=<slug> opens one field's detail view."""

import plotly.graph_objects as go
import streamlit as st

from core import queries as q
from core.catalog import field_icon
from core.theme import (
    back_link, badges, card, card_grid, card_html, chips, note, plotly_chart, section_title,
    source_badge_html, stat, steps,
)

UNVERIFIED = "Unverified · some figures missing"
NOT_SOURCED = "Not sourced"


def matches(f: dict, text: str) -> bool:
    """Case-insensitive search over name, summary and key skills."""
    hay = " ".join([f["name"], f["summary"], *f["key_skills"]]).lower()
    return all(word in hay for word in text.lower().split())


def grid() -> None:
    """All fields as minimal cards, with search and a preparation filter."""
    section_title(
        "Explore fields",
        eyebrow="Explore",
        icon_name="compass",
        subtitle="Pick a field to see the technologies it uses, how much preparation it needs, and how to get there.",
    )
    fields = q.fields().to_dict("records")
    n_prog = q.programs()["field_slug"].value_counts()

    # -- Search and filter: one row -----------------------------------------
    levels = [q.JOB_ZONES[z] for z in sorted({int(f["difficulty"]) for f in fields if q.job_zone_label(f["difficulty"])})]
    left, right = st.columns([3, 2], gap="medium", vertical_alignment="bottom")
    with left:
        text = st.text_input("Search fields", placeholder="Search by name or skill, e.g. Python, Docker",
                             key="explore_search")
    with right:
        chosen = st.pills("Preparation needed", levels, selection_mode="multi", key="explore_prep",
                          help="How much education and experience the occupation usually needs, on a 5-level scale.")

    shown = [f for f in fields
             if (not text.strip() or matches(f, text))
             and (not chosen or q.job_zone_label(f["difficulty"]) in chosen)]

    st.caption(f"Showing {len(shown)} of {len(fields)} fields")
    if not shown:
        st.info("No fields match. Try a shorter search or clear the filter.")
        return

    cards = []
    for f in shown:
        prep = q.job_zone_label(f["difficulty"])
        n = int(n_prog.get(f["slug"], 0))
        footer = " · ".join(x for x in (
            f"{prep} preparation" if prep else None,
            f"{n} programme{'s' if n != 1 else ''}" if n else None,
        ) if x)
        cards.append(card_html(
            f["name"], f["summary"], icon_name=field_icon(f["slug"]),
            footer=footer, href=f"?field={f['slug']}", clamp=True,
        ))
    card_grid(cards)
    note("Outlook and preparation are US figures. Pay in India is shown only where a published source exists.")


def detail(f: dict) -> None:
    """One field, one idea per section: overview, at a glance, skills, roadmap, source."""
    back_link("explore", "All fields")

    # -- Overview ---------------------------------------------------------
    section_title(f["name"], eyebrow="Field", icon_name=field_icon(f["slug"]), subtitle=f["summary"])
    badges(source_badge_html(f["source_verified"], UNVERIFIED))

    # -- At a glance ------------------------------------------------------
    section_title("At a glance", divider=True)
    trend, prep = q.trend_label(f["demand_trend"]), q.job_zone_label(f["difficulty"])
    c1, c2, c3 = st.columns(3, gap="medium")
    with c1:
        pay = q.format_lpa_range(f["salary_min_lpa"], f["salary_max_lpa"], missing=NOT_SOURCED)
        stat("Early-career pay", pay, icon_name="wallet",
             caption="per year, India" if pay != NOT_SOURCED else "no published India figure yet")
    with c2:
        stat("Job outlook", trend or NOT_SOURCED, caption="United States",
             icon_name={"rising": "trending-up", "declining": "trending-down"}.get(f["demand_trend"], "chart-line"))
    with c3:
        stat("Preparation", prep or NOT_SOURCED, icon_name="target",
             caption=f"Level {int(f['difficulty'])} of 5" if prep else "5-level scale")

    # -- Skills -----------------------------------------------------------
    section_title("Key skills", subtitle="Technologies commonly used in this kind of work.", divider=True)
    if f["key_skills"]:
        chips(f["key_skills"])
    else:
        note("No sourced skill list yet.")

    # -- Demand (only where a series exists) ------------------------------
    demand = q.demand()
    if (demand["field_slug"] == f["slug"]).any():
        section_title("Demand over time",
                      subtitle=f"{f['name']} against the other fields with data. Index: 2020 = 100.", divider=True)
        fig = go.Figure()
        for _, rows in demand.groupby("field_slug", sort=False):
            fig.add_scatter(x=rows["year"], y=rows["demand_index"], name=rows["field_name"].iloc[0],
                            mode="lines", hovertemplate="%{y:.0f}<extra>%{fullData.name}</extra>")
        fig.update_xaxes(dtick=2, tickangle=0, range=[demand["year"].min() - 0.15, demand["year"].max() + 0.15])
        plotly_chart(fig, height=320, highlight=f["name"])
        verified = bool(demand.loc[demand["field_slug"] == f["slug"], "source_verified"].all())
        note("Source: " + ("verified." if verified else
             "illustrative estimate, not measured hiring data. Replace data/field_demand.csv with a published series."))

    # -- Roadmap ----------------------------------------------------------
    section_title("Roadmap", divider=True)
    job, studies = q.path_for(f["slug"], "job"), q.path_for(f["slug"], "higher_studies")
    if f["roadmap_url"]:
        card("Learning roadmap", "A step-by-step, community-maintained guide to the skills for this field.",
             icon_name="map", href=f["roadmap_url"], footer=f["roadmap_url"].removeprefix("https://"))
    else:
        note("roadmap.sh has no roadmap for this field yet.")
    if job or studies:
        left, right = st.columns(2, gap="large")
        with left:
            if job:
                steps(job["stages"], title="Start working", icon_name="briefcase")
        with right:
            if studies:
                steps(studies["stages"], title="Study further", icon_name="graduation-cap")
        note("Career-path stages are estimates for early planning.")

    # -- Source -----------------------------------------------------------
    section_title("Source", divider=True)
    card("Compiled from public career data",
         "Summary, key skills, job outlook and preparation level. Pay in India is not yet sourced.",
         icon_name="file-text", footer=f"Last checked {f['source_recorded_on']}")

    # -- Next steps -------------------------------------------------------
    n_prog = int((q.programs()["field_slug"] == f["slug"]).sum())
    section_title("Go further", divider=True)
    a, b = st.columns(2, gap="medium")
    with a:
        card("Careers", "A job now or study first, the roles you could land, their skills and pay.",
             icon_name="briefcase", href=f"careers?field={f['slug']}", footer="Careers")
    if n_prog:
        with b:
            card("See programmes", f"{n_prog} master's programme{'s' if n_prog != 1 else ''} in this field, "
                 "with fees and deadlines.",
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
