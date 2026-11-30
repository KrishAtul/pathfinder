# Pathfinder

An AI platform that helps students decide between higher studies and jobs,
with an interactive dashboard for exploring fields.

**Stack:** Streamlit · Plotly · pandas · SQLite · ChromaDB

## Setup

Requires **Python 3.12** (ChromaDB has no prebuilt wheels for 3.15 yet).

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

## Structure

```
app.py               # Entry point + router: applies the theme, defines sidebar nav
pages/
  home.py            # Home page
  design_system.py   # Every UI component on one page (for development)
core/
  data.py            # SQLite + ChromaDB access
  agent.py           # AI recommendation agent
  theme.py           # Design system: tokens, CSS, components, icons, chart template
data/                # Datasets, SQLite DB, Chroma store (generated files git-ignored)
assets/icons/        # Lucide SVG icons used by icon(name)
.streamlit/config.toml  # Streamlit theme and server settings
```

## Adding a page

1. Create `pages/my_page.py` (no `set_page_config`; `app.py` handles it).
2. Add `st.Page("pages/my_page.py", title="My page")` to the navigation in `app.py`.

## Design system

Import components from `core.theme`: `section_title`, `card`, `stat`, `icon`,
`plotly_chart`. See them all on the **Design System** page.

Charts are monochrome, so keep to **4 series or fewer**. For more, use
`plotly_chart(fig, highlight="Name")` to draw one series in black and the rest
in pale grey.
