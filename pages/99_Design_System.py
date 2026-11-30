"""Design system test page: every component and styled Streamlit element."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.theme import (
    COLORS, FONTS, SERIES, available_icons, card, icon, plotly_chart,
    section_title, setup_page, stat,
)

setup_page("Design System")

# ---- Hero --------------------------------------------------------------
section_title(
    "Design System",
    eyebrow="Pathfinder · v0.1",
    icon_name="layers",
    subtitle="Black, white and soft greys. Generous space, 1px lines, no shadows. "
             "Every component used in the app, on one page.",
)

# ---- Colour ------------------------------------------------------------
section_title("Colour", eyebrow="Tokens", subtitle="No accent colours. Hierarchy comes from ink weight and space.", divider=True)
swatches = "".join(
    f'<div style="display:flex;flex-direction:column;gap:.5rem">'
    f'<div style="height:72px;background:{hexv};border:1px solid {COLORS["border"]};border-radius:8px"></div>'
    f'<div style="font-size:.85rem;font-weight:500">{name}</div>'
    f'<div class="pf-mono" style="font-size:.75rem;color:{COLORS["muted"]}">{hexv}</div></div>'
    for name, hexv in COLORS.items()
)
st.markdown(
    f'<div style="display:grid;grid-template-columns:repeat(5,1fr);gap:1.25rem">{swatches}</div>',
    unsafe_allow_html=True,
)

# ---- Typography --------------------------------------------------------
section_title("Typography", eyebrow="Type", subtitle="Instrument Serif for headings, Inter for body, JetBrains Mono for numbers.", divider=True)
st.markdown("# Heading one: find your path")
st.markdown("## Heading two: higher studies or a job")
st.markdown("### Heading three: field overview")
st.write(
    "Body text is set in Inter at a comfortable reading size and line height. "
    "It stays dark ink on white, with secondary information in a softer grey."
)
st.caption("Caption text: sources, footnotes and helper copy.")
st.markdown(
    f'<p class="pf-mono" style="font-size:1.4rem">1,234,567.89 &nbsp; ₹8.4L &nbsp; 42% &nbsp; 2026</p>',
    unsafe_allow_html=True,
)
st.code("from core.theme import card, stat, section_title, icon", language="python")

# ---- Icons -------------------------------------------------------------
names = available_icons()
section_title("Icons", eyebrow="Lucide", subtitle=f"{len(names)} line icons, inlined as SVG via icon(name). "
              "Drop more .svg files from lucide.dev into assets/icons/.", divider=True)
tiles = "".join(
    f'<div style="display:flex;flex-direction:column;align-items:center;gap:.6rem;padding:1rem .5rem;'
    f'border:1px solid {COLORS["border"]};border-radius:8px">{icon(n, 22)}'
    f'<span class="pf-mono" style="font-size:.68rem;color:{COLORS["muted"]};text-align:center">{n}</span></div>'
    for n in names
)
st.markdown(
    f'<div style="display:grid;grid-template-columns:repeat(8,1fr);gap:.75rem">{tiles}</div>',
    unsafe_allow_html=True,
)
st.markdown(
    f"Sizes: {icon('compass', 14)} 14 &nbsp; {icon('compass', 18)} 18 &nbsp; "
    f"{icon('compass', 24)} 24 &nbsp; {icon('compass', 32, 1)} 32 (stroke 1)",
    unsafe_allow_html=True,
)

# ---- Section titles ----------------------------------------------------
section_title("Section titles", eyebrow="Component", subtitle="section_title(title, subtitle, eyebrow, icon_name, divider)", divider=True)
with st.container(border=True):
    section_title("Title only")
    section_title("With eyebrow and subtitle", eyebrow="Explore", subtitle="A short sentence that frames the section.")
    section_title("With an icon", eyebrow="Careers", icon_name="briefcase")

# ---- Cards -------------------------------------------------------------
section_title("Cards", eyebrow="Component", subtitle="card(title, body, icon_name, eyebrow, footer, href)", divider=True)
c1, c2, c3 = st.columns(3, gap="medium")
with c1:
    card("Higher studies", "Master's, PhD or a professional degree. Compare cost, duration and outcomes.",
         icon_name="graduation-cap", eyebrow="Path A", footer="12 fields", href="#cards")
with c2:
    card("Get a job", "Enter the workforce now. See starting salaries, demand and growth by role.",
         icon_name="briefcase", eyebrow="Path B", footer="40 roles", href="#cards")
with c3:
    card("Plain card", "No icon, eyebrow or link. Just a title and body text.")

# ---- Stats -------------------------------------------------------------
section_title("Stats", eyebrow="Component", subtitle="stat(label, value, delta, caption, icon_name). Direction is shown by arrow, not colour.", divider=True)
s1, s2, s3, s4 = st.columns(4, gap="medium")
with s1:
    stat("Median salary", "₹8.4L", delta="+12%", caption="vs 2025", icon_name="wallet")
with s2:
    stat("Job openings", "18,240", delta="-4.1%", caption="vs 2025", icon_name="briefcase")
with s3:
    stat("Avg. course length", "2.0 yrs", delta="0%", caption="flat", icon_name="clock")
with s4:
    stat("Fields tracked", "48", icon_name="layers")

# ---- Charts ------------------------------------------------------------
section_title("Charts", eyebrow="Plotly", subtitle="Template 'pathfinder': grey series, each with its own dash and marker. "
              "Render with plotly_chart(fig).", divider=True)
years = list(range(2020, 2027))
demand = {
    "Data science": [62, 70, 78, 85, 91, 96, 100],
    "Software": [80, 84, 83, 86, 88, 90, 92],
    "Mechanical": [55, 54, 56, 57, 56, 58, 59],
}
line = go.Figure()
for name, ys in demand.items():
    line.add_scatter(x=years, y=ys, name=name, mode="lines+markers")
    line.add_annotation(x=years[-1], y=ys[-1], text=name, showarrow=False, xanchor="left", xshift=10,
                        font=dict(size=12, color=COLORS["ink_2"]))
line.update_layout(title="Demand index by field", yaxis_title="Index (2026 = 100)",
                   margin=dict(r=110))
plotly_chart(line)

bar = go.Figure(go.Bar(x=["MSc", "MBA", "MTech", "PhD"], y=[2.1, 3.4, 2.6, 1.2],
                       text=["2.1", "3.4", "2.6", "1.2"], textposition="outside",
                       textfont=dict(family=FONTS["mono"], color=COLORS["ink"]),
                       hovertemplate="%{x}: %{y} L/yr<extra></extra>"))
bar.update_layout(title="Average annual fees (₹ lakh)", hovermode="closest", showlegend=False)
plotly_chart(bar, height=320)

# ---- Native Streamlit elements -----------------------------------------
section_title("Streamlit elements", eyebrow="Native", subtitle="Built-in widgets restyled by config.toml and the global CSS.", divider=True)
b1, b2, _ = st.columns([1, 1, 4])
b1.button("Secondary")
b2.button("Primary", type="primary")

i1, i2 = st.columns(2, gap="large")
with i1:
    st.text_input("Your name", placeholder="e.g. Atul")
    st.selectbox("Current stage", ["12th grade", "Undergraduate", "Graduate"])
    st.slider("Hours you can study per week", 0, 60, 20)
with i2:
    st.multiselect("Interests", ["AI", "Design", "Finance", "Biology", "Law"], default=["AI"])
    st.radio("Priority", ["Salary", "Passion", "Stability"], horizontal=True)
    st.checkbox("Open to relocating")
    st.toggle("Show advanced options")

t1, t2, t3 = st.tabs(["Overview", "Studies", "Jobs"])
t1.write("Tabs use a thin 1px underline for the active tab.")
t2.write("Higher studies content.")
t3.write("Jobs content.")

with st.expander("Expander"):
    st.write("Hidden detail, revealed on demand.")

a1, a2 = st.columns(2, gap="medium")
a1.info("Info message, in grey with an icon.", icon=":material/info:")
a2.warning("Warnings are grey too: no accent colours.", icon=":material/warning:")

m1, m2, m3 = st.columns(3)
m1.metric("st.metric", "₹6.2L", "+8%")
m2.metric("Down", "1,204", "-3%")
m3.metric("Flat", "48", "0")

st.dataframe(
    pd.DataFrame({"Field": ["Data science", "Software", "Mechanical"],
                  "Median salary (₹L)": [9.2, 8.1, 5.4],
                  "Growth %": [14.0, 6.5, 2.1]}),
    hide_index=True, width="stretch",
)
