"""Careers: for one field, a job now vs higher studies, and the roles a job could be.

Top to bottom:
  1. Field picker (?field=<slug>).
  2. "Job or higher studies?": the two routes, what each takes, and the road to
     each as a vertical timeline in two tabs.
  3. "Which way are you leaning?": choosing "Start working" reveals
     "Roles you could land", one tab per role (one open at a time).

Routes come from data/career_paths.csv; roles from data/careers.json.
Unconfirmed values (null) are never estimated: a missing pay level or company
group collapses into one short line instead of an empty slot.
"""

import html
from urllib.parse import urlparse

import streamlit as st

from core import careers as cr
from core import queries as q
from core.catalog import field_icon
from core.theme import (
    badge_html, badges, card, chip_groups, day_list_html, icon, note, section_title, stat, steps,
)

NOT_VERIFIED = "Not verified"
JOB, STUDY = "Start working", "Study further"
SKILL_LABELS = {"core": "Core knowledge", "tools": "Tools", "soft": "Soft skills"}
COMPANY_LABELS = {"product": "Product", "service": "Service", "startup": "Startup", "government": "Government"}
PAY_LABELS = {"entry": "Entry level", "mid": "Mid level", "senior": "Senior level"}

section_title(
    "Careers",
    eyebrow="Careers",
    icon_name="briefcase",
    subtitle="Pick a field. See how a job now compares with studying further, then the roles a job could be.",
)

# -- Field picker (one row, defaults to ?field=) ----------------------------
fields = q.fields()
careers_doc = q.careers_doc()
names = dict(zip(fields["slug"], fields["name"]))
default = st.query_params.get("field")
default = default if default in names else next(iter(names))
selected_field = st.segmented_control(
    "Field", options=list(names), format_func=names.get, default=default,
    label_visibility="collapsed", key="careers_field",
)
selected_field = selected_field or default  # segmented_control returns None if the user deselects
st.query_params["field"] = selected_field
field_name = names[selected_field]

job_path, study_path = q.path_for(selected_field, "job"), q.path_for(selected_field, "higher_studies")


def pay_source_name(url: str) -> str:
    """Readable name for a pay source URL."""
    host = urlparse(url).netloc.removeprefix("www.")
    return "PayScale India (self-reported salaries)" if host == "payscale.com" else host


def years_text(p: dict) -> str:
    years = p["years_to_senior"]
    return NOT_VERIFIED if years is None or years != years else f"{int(years)} years"


# -- 1. Job or higher studies? ----------------------------------------------------
section_title("Job or higher studies?", subtitle=f"Two ways into {field_name}.", divider=True)
left, right = st.columns(2, gap="large")
for col, p, head, icon_name in ((left, job_path, JOB, "briefcase"), (right, study_path, STUDY, "graduation-cap")):
    with col:
        if p:
            card(p["title"], p["summary"], icon_name=icon_name, eyebrow=head,
                 footer=f"Years to senior level: {years_text(p)}")
        else:
            card(f"{head}: not mapped yet", "Pathfinder doesn't describe this route for this field yet.",
                 icon_name=icon_name, eyebrow=head)

section_title("What it takes", divider=True)
left, right = st.columns(2, gap="large")
with left:
    card("To get hired", job_path["entry_requirements"] if job_path else "Not mapped yet for this field.",
         icon_name="briefcase")
with right:
    card("To get admitted", study_path["entry_requirements"] if study_path else "Not mapped yet for this field.",
         icon_name="graduation-cap")

section_title("The road", subtitle="The usual steps, from the first role or degree to senior level.", divider=True)
job_tab, study_tab = st.tabs(["Road to a job", "Higher studies road"])
with job_tab:
    if job_path:
        steps(job_path["stages"], title=job_path["title"], icon_name="briefcase")
    else:
        note("The road to a job isn't mapped for this field yet.")
with study_tab:
    if study_path:
        steps(study_path["stages"], title=study_path["title"], icon_name="graduation-cap")
    else:
        note("The higher studies road isn't mapped for this field yet.")
if job_path or study_path:
    badges(badge_html("Routes are early-planning guides; years and pay are not verified", "muted", "circle-alert"))

# -- 2. Which way? ----------------------------------------------------------
section_title("Which way are you leaning?", divider=True)
side = st.segmented_control("Your direction", [JOB, STUDY], key=f"careers_side_{selected_field}",
                            label_visibility="collapsed")

if side == STUDY:
    note("Studying first: the higher studies road is above. Choose Start working to see the roles this field leads to.")
elif side != JOB:
    note("Choose Start working to see the roles you could land.")
else:
    # -- 3. Roles you could land, one tab per role ----------------------------
    roles = cr.roles_for(careers_doc, selected_field)
    section_title("Roles you could land", icon_name=field_icon(selected_field),
                  subtitle=f"{len(roles)} roles in {field_name}. Open one at a time.", divider=True)
    if not roles:
        st.info("No roles are listed for this field yet.")
    for tab, r in zip(st.tabs([r["title"] for r in roles]) if roles else [], roles):
        with tab:
            st.markdown(
                f'<div class="pf-section" style="margin-top:1.25rem"><div class="pf-eyebrow">{icon(r["icon"], 14)}'
                f'What you actually do</div><p class="pf-section-subtitle" style="font-size:1.1rem;color:var(--pf-ink)">'
                f'{html.escape(r["what_you_do"])}</p></div>', unsafe_allow_html=True)

            # Pay: a stat per sourced level; unsourced levels collapse into one line.
            pay = r["pay"]
            known = [lvl for lvl in cr.PAY_LEVELS if pay[lvl] is not None]
            missing = [PAY_LABELS[lvl].split()[0].lower() for lvl in cr.PAY_LEVELS if pay[lvl] is None]
            section_title("Estimated pay", subtitle="In India, INR lakh per year.")
            if known:
                for col, lvl in zip(st.columns(max(len(known), 2), gap="medium"), known):
                    v = pay[lvl]
                    with col:
                        if "avg" in v:
                            stat(PAY_LABELS[lvl], f"₹{v['avg']:g} L", icon_name="wallet", caption=v["basis"])
                        else:
                            stat(PAY_LABELS[lvl], q.format_lpa_range(v["min"], v["max"]), icon_name="wallet")
                st.markdown(
                    f'<p class="pf-note">Source: <a href="{html.escape(pay["source"], quote=True)}" target="_blank" '
                    f'rel="noopener noreferrer">{html.escape(pay_source_name(pay["source"]))}</a>, {html.escape(pay["year"])}'
                    f' · checked {html.escape(pay["last_checked"])}</p>', unsafe_allow_html=True)
            if missing:
                badges(badge_html(f"{' and '.join(missing).capitalize()} level: {NOT_VERIFIED.lower()}, "
                                  "no published India figure", "muted", "circle-alert"))

            section_title("Skills needed", divider=True)
            chip_groups([(SKILL_LABELS[g], r["skills"][g]) for g in cr.SKILL_GROUPS])

            # Companies: only show the groups that are sourced; otherwise one line.
            companies = [(COMPANY_LABELS[g], r["companies"][g]) for g in cr.COMPANY_TYPES if r["companies"][g]]
            if companies:
                section_title("Typical companies", subtitle="Grouped by type of employer.", divider=True)
                chip_groups(companies)

            section_title("A day in this role", divider=True)
            st.markdown(day_list_html("Typical tasks", r["day"]), unsafe_allow_html=True)

            src = r["sources"]
            st.markdown(
                f'<p class="pf-note" style="margin-top:2rem">Role description: '
                f'<a href="{html.escape(src["profile"]["url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
                f'{html.escape(src["profile"]["name"])}</a> (paraphrased) · Skills: '
                f'<a href="{html.escape(src["skills"]["url"], quote=True)}" target="_blank" rel="noopener noreferrer">'
                f'{html.escape(src["skills"]["name"])}</a> (tools are those it flags as in demand in job postings)'
                f' · Last checked {html.escape(r["last_checked"])}</p>',
                unsafe_allow_html=True)
            if not companies:
                note("Typical employers aren't listed yet: no published source groups them by role.")
