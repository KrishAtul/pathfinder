"""Explore: a searchable grid of career fields; clicking one opens its detail view on the same page.

The open field lives in st.session_state["explore_field"] (no URL parameter), so the
search and filter survive "Back to Explore". app.py clears explore_* keys when the
user leaves the page.
"""

import html

import plotly.graph_objects as go
import streamlit as st

from core import india as ind
from core import queries as q
from core.catalog import field_icon
from core.theme import (
    card_grid, choice_card, chips, info_badge_html, note, page_header, plotly_chart, section_title,
    stat, stat_line_html, steps,
)

NOT_SOURCED = "Not sourced"
NOT_VERIFIED = "Not verified"
UNVERIFIED = "Unverified · some figures missing"
TREND_ICON = {"rising": "trending-up", "declining": "trending-down"}
PAY_NOTE = ("Missing: a fresher pay range for India. Pay will come from a published India source "
            "(AmbitionBox, Naukri, Glassdoor or a campus placement report), shown with its year and link. "
            "Until then nothing is estimated.")
OUTLOOK_NOTE = ("Missing: an India hiring-demand figure for this field. The India outlook comes from a dated "
                "published report (for example Naukri JobSpeak). The US line below is the O*NET outlook, "
                "shown for comparison only.")
STALE = "Check again"
SECONDARY_NOTE = ("This figure comes from a report that quotes the original publisher, not from the publisher's "
                  "own page. It is shown with that label until it is confirmed at the source.")


def stale_badge(block: dict, kind: str) -> str:
    """A 'Check again' badge when a figure is older than core.india.STALE_DAYS, else ''."""
    if not ind.is_stale(block, kind):
        return ""
    return info_badge_html(STALE, f"Last checked {block['last_checked']}, more than {ind.STALE_DAYS[kind]} days ago. "
                                  "Figures like this change; confirm it on the source page before relying on it.")


def matches(f: dict, text: str) -> bool:
    """Case-insensitive search over name, summary and key skills."""
    hay = " ".join([f["name"], f["summary"], *f["key_skills"]]).lower()
    return all(word in hay for word in text.lower().split())


def grid() -> None:
    """All fields as minimal cards, with search and a preparation filter."""
    page_header(["Home", "Explore"], key="explore")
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
    # Streamlit drops a widget's value on runs where it isn't drawn (the detail view), so
    # keep copies in plain keys and restore them, so "Back to Explore" keeps search and filter.
    for widget, saved in (("explore_search", "explore_saved_search"), ("explore_prep", "explore_saved_prep")):
        if widget not in st.session_state and saved in st.session_state:
            st.session_state[widget] = st.session_state[saved]
    left, right = st.columns([3, 2], gap="large", vertical_alignment="bottom")
    with left:
        text = st.text_input("Search fields", placeholder="Search by name or skill, e.g. Python, Docker",
                             key="explore_search")
    with right:
        chosen = st.pills("Preparation needed", levels, selection_mode="multi", key="explore_prep")
    st.session_state.explore_saved_search, st.session_state.explore_saved_prep = text, chosen

    shown = [f for f in fields
             if (not text.strip() or matches(f, text))
             and (not chosen or q.job_zone_label(f["difficulty"]) in chosen)]

    st.markdown(f'<p class="pf-grid-count" aria-live="polite">Showing {len(shown)} of {len(fields)} fields</p>',
                unsafe_allow_html=True)
    if not shown:
        st.info("No fields match. Try a shorter search or clear the filter.")
        return

    with card_grid("explore"):
        for f in shown:
            prep = q.job_zone_label(f["difficulty"])
            n = int(n_prog.get(f["slug"], 0))
            footer = " · ".join(x for x in (
                f"{prep} prep" if prep else None,
                f"{n} programme{'s' if n != 1 else ''}" if n else None,
            ) if x)
            if choice_card(f"field-{f['slug']}", f["name"], f["summary"], icon_name=field_icon(f["slug"]),
                           footer=footer, clamp=True):
                st.session_state.explore_field = f["slug"]
                st.rerun()
    note("Preparation needed is the education and experience the work usually takes, on a 5-level scale. "
         "Open a field for India pay and outlook, shown only where a published source exists.")


def detail(f: dict) -> None:
    """One field, one idea per section: overview, at a glance, skills, roadmap, source."""
    if page_header(["Home", "Explore", f["name"]], back="Back to Explore", key="explore-detail"):
        st.session_state.explore_field = None
        st.rerun()

    # -- Overview ---------------------------------------------------------
    section_title(f["name"], eyebrow="Field", icon_name=field_icon(f["slug"]), subtitle=f["summary"])

    # -- At a glance: India first; a tile missing data carries its own badge --
    section_title("At a glance", subtitle="India first. Figures without a published source show Not verified.",
                  divider=True)
    india = q.india_for(f["slug"])
    pay, out = (india or {}).get("pay"), (india or {}).get("outlook")
    trend, prep = q.trend_label(f["demand_trend"]), q.job_zone_label(f["difficulty"])
    c1, c2, c3 = st.columns(3, gap="medium")
    with c1:
        if pay and pay["min"] is not None:
            stat("Fresher pay in India", q.format_lpa_range(pay["min"], pay["max"]), icon_name="wallet",
                 caption=f"{pay['role']} · {pay['experience']} · per year · {pay['year']}",
                 extra_html=stat_line_html(pay["source_name"], pay["source_url"], f" · checked {pay['last_checked']}")
                 + stale_badge(pay, "pay"))
        else:
            stat("Fresher pay in India", NOT_VERIFIED, icon_name="wallet", caption="INR, lakh per year",
                 extra_html=info_badge_html(UNVERIFIED, PAY_NOTE))
    with c2:
        us_line = stat_line_html(f"United States: {trend}") if trend else ""
        if out and out["level"] is not None:
            secondary = out["source_kind"] == "secondary"
            stat("Job outlook in India", out["level"], caption=out["reason"],
                 icon_name=TREND_ICON.get(out["level"].lower(), "chart-line"),
                 extra_html=stat_line_html(out["source_name"], out["source_url"], f" · {out['period']}") + us_line
                 + (info_badge_html("Secondary report", SECONDARY_NOTE) if secondary else "")
                 + stale_badge(out, "outlook"))
        else:
            stat("Job outlook in India", NOT_VERIFIED, icon_name="chart-line", caption="Rising, Steady or Declining",
                 extra_html=us_line + info_badge_html(UNVERIFIED, OUTLOOK_NOTE))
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
        url = f["roadmap_url"]
        st.markdown(f'<p>Step-by-step learning roadmap: <a href="{html.escape(url, quote=True)}" target="_blank" '
                    f'rel="noopener noreferrer">{html.escape(url.removeprefix("https://"))} ↗</a></p>',
                    unsafe_allow_html=True)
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
    section_title("Sources", divider=True)
    india_bits = []
    for label, block, has in (("India outlook", out, out and out["level"]), ("India pay", pay, pay and pay["min"] is not None)):
        if not has:
            india_bits.append(f"{label}: not yet sourced")
            continue
        extra = (f" (for {html.escape(block['role'])})" if label == "India pay"
                 else " (secondary report)" if block["source_kind"] == "secondary" else "")
        india_bits.append(f'{label}{extra}: <a href="{html.escape(block["source_url"], quote=True)}" target="_blank" '
                          f'rel="noopener noreferrer">{html.escape(block["source_name"])}</a>, checked '
                          f'{html.escape(block["last_checked"])}')
    st.markdown(f'<p class="pf-note">Summary, key skills, US outlook and preparation level: compiled from public '
                f'career data, last checked {html.escape(str(f["source_recorded_on"]))}.<br>{"<br>".join(india_bits)}.</p>',
                unsafe_allow_html=True)

selected = q.field(st.session_state.get("explore_field"))
if selected:
    detail(selected)
else:
    grid()
