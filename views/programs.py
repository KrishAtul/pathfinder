"""Programs: a filterable table of higher-studies programmes; select a row for details."""

import streamlit as st

from core import queries as q
from core.theme import badge_html, badges, card, note, section_title, source_badge_html

section_title(
    "Programmes",
    eyebrow="Higher studies",
    icon_name="graduation-cap",
    subtitle="Master's programmes by field and country. Fees are shown in their own currency.",
)

programs = q.programs()
fields = q.fields()
names = dict(zip(fields["slug"], fields["name"]))

# -- Filters: one row ------------------------------------------------------
preset = st.query_params.get("field")
f1, f2, f3, f4 = st.columns([2, 2, 2, 1], gap="medium", vertical_alignment="bottom")
with f1:
    chosen_fields = st.multiselect("Field", list(names), format_func=names.get,
                                   default=[preset] if preset in names else [], placeholder="All fields")
with f2:
    countries = st.multiselect("Country", sorted(programs["country"].unique()), placeholder="All countries")
with f3:
    search = st.text_input("Search", placeholder="University or programme")
with f4:
    verified_only = st.toggle("Verified only")

view = programs
if chosen_fields:
    view = view[view["field_slug"].isin(chosen_fields)]
if countries:
    view = view[view["country"].isin(countries)]
if search.strip():
    s = search.strip().lower()
    view = view[view["university"].str.lower().str.contains(s, regex=False)
                | view["program"].str.lower().str.contains(s, regex=False)]
if verified_only:
    view = view[view["source_verified"] == 1]

# -- Table -----------------------------------------------------------------
st.caption(f"Showing {len(view)} of {len(programs)} programmes")
if view.empty:
    st.info("No programmes match these filters.")
    st.stop()

table = view.assign(
    fee=[q.format_fee(a, c, p) for a, c, p in zip(view["fee_amount"], view["fee_currency"], view["fee_period"])],
    status=view["source_verified"].map({1: "Verified", 0: "Estimate"}),
)[["university", "program", "country", "fee", "deadline_typical", "status"]]

event = st.dataframe(
    table,
    hide_index=True,
    width="stretch",
    on_select="rerun",
    selection_mode="single-row",
    key="programs_table",
    column_config={
        "university": st.column_config.TextColumn("University", width="medium"),
        "program": st.column_config.TextColumn("Programme", width="medium"),
        "country": st.column_config.TextColumn("Country", width="small"),
        "fee": st.column_config.TextColumn("Fee", width="medium"),
        "deadline_typical": st.column_config.TextColumn("Deadline", width="medium"),
        "status": st.column_config.TextColumn("Source", width="small"),
    },
)
note("Select a row to see eligibility and the source. Fees are tuition only, in local currency, for the year shown.")

# -- Selected programme ----------------------------------------------------
rows = event.selection.rows if event else []
if rows:
    p = view.iloc[rows[0]]
    section_title(p["program"], eyebrow=p["university"], subtitle=f"{p['country']} · {p['degree']} · {p['field_name']}",
                  divider=True)
    duration = q.format_duration(p["duration_months"])
    badges(*[b for b in (
        badge_html(f"{q.format_fee(p['fee_amount'], p['fee_currency'], p['fee_period'])} ({p['fee_year']})", "solid"),
        badge_html(duration) if duration != "—" else "",
        badge_html(f"Intake {p['intake']}") if p["intake"] else "",
        source_badge_html(p["source_verified"]),
    ) if b])
    a, b = st.columns(2, gap="large")
    with a:
        card("Eligibility", p["eligibility"], icon_name="check")
    with b:
        card("Deadline", p["deadline_typical"], icon_name="calendar",
             footer=p["source_name"], href=p["source_url"] or None)
    note("Tuition only, for the year shown. Always confirm on the university's own page before applying.")
