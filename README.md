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
views/               # Page files (not "pages/", which Streamlit would auto-run)
  home.py            # Home page
  explore.py         # Field grid; ?field=<slug> opens a field's detail view
  compare.py         # Job vs higher studies, side by side
  programs.py        # Filterable programme table
  design_system.py   # Every UI component on one page (for development)
core/
  data.py            # SQLite schema, CSV seeding, loaders
  queries.py         # Cached loaders + money/duration formatting for pages
  agent.py           # AI recommendation agent
  theme.py           # Design system: tokens, CSS, components, icons, chart template
data/                # Seed CSVs (source of truth); generated SQLite DB is git-ignored
assets/icons/        # Lucide SVG icons used by icon(name)
.streamlit/config.toml  # Streamlit theme and server settings
```

## Adding a page

1. Create `views/my_page.py` (no `set_page_config`; `app.py` handles it).
2. Add `st.Page("views/my_page.py", title="My page")` to the navigation in `app.py`.

## Data

Edit the CSVs in `data/`, then rebuild the database with `python -m core.data`.
Every record cites a source in `data/sources.csv`; `verified = 0` marks estimates.

## Design system

Import components from `core.theme`: `section_title`, `card`, `stat`, `icon`,
`plotly_chart`. See them all on the **Design System** page.

Charts are monochrome, so keep to **4 series or fewer**. For more, use
`plotly_chart(fig, highlight="Name")` to draw one series in black and the rest
in pale grey.

## AI advisor (Ask page)

The Ask page answers questions with Claude, using only Pathfinder's data, and
cites its sources.

1. Copy `.env.example` to `.env` and put your Claude API key after
   `ANTHROPIC_API_KEY=`. `.env` is git-ignored; never commit it.
2. Restart the app.

How it works (`core/agent.py`): every field, programme and career path is
embedded into ChromaDB (`data/chroma/`, rebuilt automatically when the data
changes). Each question retrieves the 5 closest records, which are sent to
Claude as `search_result` blocks with citations enabled, together with the
student's quiz answers (interests, CGPA, goal). The system prompt limits
answers to those records. The first run downloads Chroma's small embedding
model (about 80 MB) to your user cache.
