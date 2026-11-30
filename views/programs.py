"""Programmes: pick a field, then a country, then browse matching universities.

One step at a time, without page reloads:
  1. What do you want to study?  -> 7 field cards (same data as Explore)
  2. Where?                      -> 4 country cards
  3. Universities matching both  -> cards with fees, duration and deadline;
                                    "Details" opens a dialog, ticking 2-3 opens a comparison.

State lives in st.session_state and is mirrored to ?field=&country= so a
refresh, or a link from Explore (programs?field=ai-ml), lands on the same step.
All programme data comes from data/programmes.json via core.queries.
"""

import html

import streamlit as st

from core import programmes as pg
from core import queries as q
from core.catalog import COUNTRY_ICONS, country_icon, field_icon
from core.theme import (
    badge_html, badges, breadcrumb, card_html, choice_card, fact_html, facts, icon, note, section_title,
)

MAX_COMPARE = 3
CHECK = "Check official site"

doc = q.programmes_doc()
fields = q.fields()
FIELD_NAMES = dict(zip(fields["slug"], fields["name"]))
COUNTRIES = [c for c in COUNTRY_ICONS if c in doc["countries"]]


# ---------------------------------------------------------------------------
# State: session first, URL as a mirror (deep links and refresh)
# ---------------------------------------------------------------------------

st.session_state.setdefault("prog_field", None)
st.session_state.setdefault("prog_country", None)
st.session_state.setdefault("prog_compare", [])

url_field, url_country = st.query_params.get("field"), st.query_params.get("country")
if url_field in FIELD_NAMES and url_field != st.session_state.prog_field:
    st.session_state.prog_field = url_field
if url_country in COUNTRIES and url_country != st.session_state.prog_country:
    st.session_state.prog_country = url_country


def set_choice(field: str | None = ..., country: str | None = ...) -> None:
    """Change the field and/or country (``...`` = leave as is), sync the URL, clear the comparison."""
    if field is not ...:
        st.session_state.prog_field = field
    if country is not ...:
        st.session_state.prog_country = country
    st.session_state.prog_compare = []
    for k in [k for k in st.session_state if str(k).startswith("cmp-")]:
        del st.session_state[k]
    for name, value in (("field", st.session_state.prog_field), ("country", st.session_state.prog_country)):
        if value:
            st.query_params[name] = value
        elif name in st.query_params:
            del st.query_params[name]


# ---------------------------------------------------------------------------
# Small formatters (None means "not confirmed")
# ---------------------------------------------------------------------------

def one_or_varies(values: list[str | None]) -> str | None:
    """The single confirmed value, 'X (varies by programme)' if several differ, or None."""
    known = list(dict.fromkeys(v for v in values if v))
    if not known:
        return None
    return known[0] if len(known) == 1 else f"{known[0]} (varies by programme)"


def uni_summary(u: dict) -> str:
    names = [p["name"] for p in u["programmes"]]
    if len(names) == 1:
        return names[0]
    return f"{len(names)} programmes: " + ", ".join(names[:2]) + (" and more" if len(names) > 2 else "")


def english_text(e: dict) -> str | None:
    parts = [f"IELTS {e['ielts']:g}" if e["ielts"] else None, e["toefl"]]
    return " · ".join(p for p in parts if p) or None


def link_html(url: str, label: str) -> str:
    return (f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'{html.escape(label)} {icon("external-link", 13)}</a>')


def counts_by(key: str, field: str | None = None) -> dict[str, int]:
    """Universities per field (key='field') or per country (key='country', within ``field``)."""
    out: dict[str, int] = {}
    for u in doc["universities"]:
        progs = [p for p in u["programmes"] if field is None or field in p["fields"]]
        if not progs:
            continue
        keys = {f for p in progs for f in p["fields"]} if key == "field" else {u["country"]}
        for k in keys:
            out[k] = out.get(k, 0) + 1
    return out


def plural(n: int, word: str) -> str:
    """'1 university', '3 universities', '2 programmes'."""
    if n == 1:
        return f"1 {word}"
    return f"{n} {word[:-1]}ies" if word.endswith("y") else f"{n} {word}s"


# ---------------------------------------------------------------------------
# Dialogs
# ---------------------------------------------------------------------------

def programme_block(p: dict) -> None:
    """Everything known about one programme, with unconfirmed values marked."""
    t, e = p["tuition"], p["eligibility"]
    st.markdown(f"### {p['name']}")
    badges(*[b for b in (badge_html(p["degree"]), badge_html(p["duration"]) if p["duration"] else "",
                         badge_html(p["language"]) if p["language"] else "") if b])
    tuition = q.format_tuition(t)
    rows = [
        fact_html("wallet", "Tuition", None if tuition is None else
                  tuition + (f" · {t['applies_to']}" if t["applies_to"] else "")),
        fact_html("clock", "Duration", p["duration"]),
        fact_html("languages", "Language", p["language"]),
    ]
    rows += [fact_html("calendar", i["intake"], i["deadline"]) for i in p["intakes"]] or [
        fact_html("calendar", "Deadline", None)]
    facts(rows)
    if t["notes"]:
        note(f"Tuition: {t['notes']}")

    st.markdown("**Eligibility**")
    facts([
        fact_html("graduation-cap", "Degree", e["degree"]),
        fact_html("badge-check", "Min. grade", e["min_grade"]),
        fact_html("message-circle", "English", english_text(e)),
        fact_html("file-text", "Entrance", e["entrance_exam"], missing="None stated"),
    ])
    if e["notes"]:
        note(e["notes"])
    links = [link_html(p["programme_url"], "Official programme page")]
    if p["source_url"] != p["programme_url"]:
        links.append(link_html(p["source_url"], "Source"))
    st.markdown(f'<p class="pf-note">{" · ".join(links)} · Last checked {html.escape(p["last_checked"])}</p>',
                unsafe_allow_html=True)


@st.dialog("University details", width="large")
def details_dialog(u: dict, field_name: str) -> None:
    section_title(u["name"], eyebrow=f"{u['city'] or u['country']} · {field_name}",
                  subtitle=f"{plural(len(u['programmes']), 'programme')} in {field_name}.")
    facts([fact_html("building-2", "City", u["city"]),
           fact_html("landmark", "Type", u["type"], missing="Not stated")])
    for p in u["programmes"]:
        st.divider()
        programme_block(p)
    st.divider()
    note(f"Why listed: {u['selection_basis']}")
    if u["access_notes"]:
        note(f"Data notes: {u['access_notes']}")
    note("Fees are tuition only, in local currency, as published. Always confirm on the official page before applying.")


@st.dialog("Compare universities", width="large")
def compare_dialog(unis: list[dict], field_name: str) -> None:
    st.caption(f"Side by side for {field_name}. Values marked Not verified could not be confirmed.")
    cols = st.columns(len(unis), gap="large")
    for col, u in zip(cols, unis):
        with col:
            st.markdown(f"### {u['name']}")
            st.caption(u["city"] or u["country"])
            for p in u["programmes"]:
                st.markdown(f"**{p['name']}**")
                facts([
                    fact_html("wallet", "Tuition", q.format_tuition(p["tuition"])),
                    fact_html("clock", "Duration", p["duration"]),
                    fact_html("calendar", "Deadline", pg.first_deadline(p)),
                    fact_html("languages", "Language", p["language"]),
                    fact_html("message-circle", "English", english_text(p["eligibility"])),
                    fact_html("file-text", "Entrance", p["eligibility"]["entrance_exam"], missing="None stated"),
                ])
                st.markdown(link_html(p["programme_url"], "Official page"), unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Steps
# ---------------------------------------------------------------------------

def step_field() -> None:
    section_title("What do you want to study?", eyebrow="Programmes · Step 1 of 3", icon_name="graduation-cap",
                  subtitle="Choose a field. Next you'll pick a country, then see the universities that offer it.")
    per_field = counts_by("field")
    cols = st.columns(3, gap="medium")
    for i, f in enumerate(fields.to_dict("records")):
        n = per_field.get(f["slug"], 0)
        with cols[i % 3]:
            if choice_card(f"field-{f['slug']}", f["name"], icon_name=field_icon(f["slug"]),
                           footer=plural(n, "university") if n else "No universities yet"):
                set_choice(field=f["slug"])
                st.rerun()


def step_country(field: str) -> None:
    breadcrumb(["Programmes", FIELD_NAMES[field]])
    section_title("Where?", eyebrow="Step 2 of 3", icon_name="map",
                  subtitle=f"Choose a country for {FIELD_NAMES[field]}.")
    per_country = counts_by("country", field)
    cols = st.columns(len(COUNTRIES), gap="medium")
    for col, c in zip(cols, COUNTRIES):
        n = per_country.get(c, 0)
        with col:
            if choice_card(f"country-{c.lower()}", c, icon_name=country_icon(c),
                           footer=plural(n, "university") if n else "None listed yet"):
                set_choice(country=c)
                st.rerun()
    if st.button("Change field", type="tertiary", key="back_to_field"):
        set_choice(field=None)
        st.rerun()


def step_results(field: str, country: str) -> None:
    field_name = FIELD_NAMES[field]
    breadcrumb(["Programmes", field_name, country])
    a, b, _ = st.columns([1, 1, 4], gap="small")
    with a:
        if st.button("Change field", type="tertiary", key="change_field"):
            set_choice(field=None)
            st.rerun()
    with b:
        if st.button("Change country", type="tertiary", key="change_country"):
            set_choice(country=None)
            st.rerun()

    unis = pg.universities_for(doc, field, country)
    section_title(f"{field_name} in {country}", eyebrow="Step 3 of 3", icon_name=country_icon(country),
                  subtitle=(f"{plural(len(unis), 'university')} with a matching master's programme." if unis else None))
    if not unis:
        st.info(f"Pathfinder has no confirmed {field_name} master's programme in {country} yet. "
                "Try another country, or check university websites directly.")
        return

    # -- Compare bar ----------------------------------------------------------
    chosen = [u for u in unis if st.session_state.get(f"cmp-{u['id']}")]
    left, right = st.columns([3, 1], vertical_alignment="center")
    with left:
        note("Tick 2 or 3 universities to compare them side by side." if len(chosen) < 2
             else f"{len(chosen)} selected for comparison.")
    with right:
        if st.button(f"Compare ({len(chosen)})", disabled=len(chosen) < 2,
                     key="open_compare", width="stretch"):
            compare_dialog(chosen, field_name)

    # -- University cards, two columns ------------------------------------------
    cols = st.columns(2, gap="large")
    for i, u in enumerate(unis):
        progs = u["programmes"]
        rows = [
            fact_html("wallet", "Fees", one_or_varies([q.format_tuition(p["tuition"], with_year=False) for p in progs])),
            fact_html("clock", "Duration", one_or_varies([p["duration"] for p in progs])),
            fact_html("calendar", "Deadline", one_or_varies([pg.first_deadline(p) for p in progs])),
        ]
        checked = progs[0]["last_checked"]
        with cols[i % 2]:
            st.markdown(" ".join(card_html(
                u["name"], uni_summary(u), icon_name="building-2", eyebrow=u["city"] or country,
                footer=f"Checked {checked}", extra_html=f'<span class="pf-facts">{"".join(rows)}</span>',
            ).split()), unsafe_allow_html=True)
            d, c = st.columns([1, 1], vertical_alignment="center")
            with d:
                if st.button("Details", key=f"details-{u['id']}", width="stretch"):
                    details_dialog(u, field_name)
            with c:
                full = len(chosen) >= MAX_COMPARE and u not in chosen
                st.checkbox("Compare", key=f"cmp-{u['id']}", disabled=full,
                            help=f"Up to {MAX_COMPARE} universities" if full else None)
            st.write("")  # breathing room between rows

    note("Fees are tuition only, in local currency, as each university publishes them. "
         "Values marked Not verified could not be confirmed on an official page; check before applying.")


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------

field, country = st.session_state.prog_field, st.session_state.prog_country
if field not in FIELD_NAMES:
    step_field()
elif country not in COUNTRIES:
    step_country(field)
else:
    step_results(field, country)
