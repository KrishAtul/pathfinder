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
app.py               # Streamlit entry point (home page)
pages/               # Extra pages, auto-added to the sidebar by Streamlit
core/
  data.py            # SQLite + ChromaDB access
  agent.py           # AI recommendation agent
  theme.py           # Shared styling and chart defaults
data/                # Datasets, SQLite DB, Chroma store (generated files git-ignored)
assets/              # Images, logos, CSS
.streamlit/config.toml  # Streamlit theme and server settings
```
