"""Compare: a job now vs. higher studies first, side by side, for one field."""

import streamlit as st

from core import queries as q
from core.theme import badges, card, note, range_bars, section_title, source_badge_html, steps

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


def has_pay(p: dict) -> bool:
    return p["salary_min_lpa"] == p["salary_min_lpa"]  # False for NaN (pay varies by country)


# -- The two routes ------------------------------------------------------------
section_title("The two routes", divider=True)
left, right = st.columns(2, gap="large")
for col, p, head, icon_name in ((left, job, "Start working", "briefcase"),
                                (right, studies, "Study further", "graduation-cap")):
    pay = q.format_lpa_range(p["salary_min_lpa"], p["salary_max_lpa"]) if has_pay(p) else "pay varies by country"
    with col:
        card(p["title"], p["summary"], icon_name=icon_name, eyebrow=head,
             footer=f"{p['years_to_senior']} yrs to senior · {pay}")

# -- Pay -------------------------------------------------------------------
section_title("Pay range", subtitle="From early career to senior, in lakh rupees per year.", divider=True)
rows = [(p["title"], p["salary_min_lpa"], p["salary_max_lpa"]) for p in (job, studies) if has_pay(p)]
range_bars(rows, fmt=lambda v: f"₹{v:g} L", scale_label="per year")
if not has_pay(studies):
    note(f"{studies['title']}: pay depends on the country you work in, so no rupee range is shown.")

# -- Roadmap ---------------------------------------------------------------
section_title("The road", subtitle="The usual steps from first role to senior.", divider=True)
left, right = st.columns(2, gap="large")
with left:
    steps(job["stages"], title="Start working", icon_name="briefcase")
with right:
    steps(studies["stages"], title="Study further", icon_name="graduation-cap")

# -- Requirements ----------------------------------------------------------
section_title("What it takes", divider=True)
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
