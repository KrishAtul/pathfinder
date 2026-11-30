# Pathfinder

Pathfinder helps students in India decide between starting a job and going on to
higher studies. It shows career fields, master's programmes and career paths side
by side, and has an AI advisor that answers questions from the same data, cites
its sources and tailors answers to the student's profile.

**Stack:** Streamlit · Plotly · pandas · SQLite · ChromaDB · Google Gemini

## What's in the app

| Page | What it does |
|---|---|
| **Home** | Links to the four tools. |
| **Explore** | A card per field; open one for pay, demand, difficulty, key skills, a demand chart and both roadmaps. |
| **Compare** | For one field: a job now vs a master's first, covering time to senior level, pay, steps and entry requirements. |
| **Programmes** | Filter master's programmes by field, country, text or "verified only"; select a row for eligibility, deadline and source. |
| **Ask** | A three-question profile quiz, then a chat with the AI advisor. |
| **Design System** | Every UI component on one page, for development. |

## Setup

Requires **Python 3.12**. ChromaDB has no prebuilt wheels for Python 3.15 yet.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then put your Gemini key after GEMINI_API_KEY=
streamlit run app.py
```

Open http://localhost:8501. Everything except the Ask page works without an API key.

- **Gemini key:** free from https://aistudio.google.com/apikey. `.env` is git-ignored; never commit it.
- **First run:** the database is built from the CSVs automatically, and ChromaDB downloads its embedding model (about 80 MB) to your user cache the first time someone uses Ask.
- **After editing a CSV in `data/`:** run `python -m core.data`. The app picks up the new database on the next page load, and the search index rebuilds itself.
- **After editing `core/` files:** if a change doesn't show up after a reload, restart `streamlit run`. Streamlit sometimes keeps an old copy of a shared module.

## Architecture

```
                         Browser (desktop or phone)
                                   │  WebSocket
                                   ▼
┌──────────────────────────── Streamlit server ────────────────────────────┐
│                                                                          │
│  app.py ─ router: page config, theme CSS, sidebar navigation             │
│     │                                                                    │
│     ├── views/home.py                                                    │
│     ├── views/explore.py  ─┐                                             │
│     ├── views/compare.py  ─┼──► core/queries.py ──► core/data.py         │
│     ├── views/programs.py ─┘    (cached per DB         │                 │
│     │                            version; money        ▼                 │
│     │                            formatting)     data/pathfinder.db      │
│     │                                            (SQLite, generated)     │
│     │                                                  ▲                 │
│     └── views/ask.py ──► core/agent.py                 │ built from      │
│           (quiz, chat)     │                     data/*.csv (git)        │
│                            ├─ retrieve() ──► ChromaDB  data/chroma/      │
│                            │                 (MiniLM embeddings, local)  │
│                            └─ stream_llm() ─────────────────────────┐    │
│                                                                     │    │
│  core/theme.py ─ tokens, CSS, components, icons, Plotly template    │    │
└─────────────────────────────────────────────────────────────────────┼────┘
                                                                      │ HTTPS
                                                                      ▼
                                                          Google Gemini API
                                                       (gemini-3.5-flash-lite)
```

**How an Ask question is answered**

```
question + profile ─► embed ─► ChromaDB: 8 closest records
                                (+ missing records from the field asked about)
                     ─► prompt: numbered records [1]..[8], profile, question
                     ─► Gemini (thinking: medium), streamed back
                     ─► [n] markers in the answer ─► source list with links + verified badges
```

### Project layout

```
app.py                  Entry point and router
views/                  Page files. Not named pages/: Streamlit auto-runs a folder
                        called pages/ on a cold start, skipping the router.
  home.py, explore.py, compare.py, programs.py, ask.py, design_system.py
core/
  data.py               SQLite schema, CSV validation and seeding, loaders
  queries.py            Cached loaders and display formatting for pages
  agent.py              RAG advisor: index, retrieval, prompt, LLM call, citations
  theme.py              Design system: tokens, CSS, components, icons, chart template
data/                   Seed CSVs (source of truth). pathfinder.db and chroma/ are generated and git-ignored.
assets/icons/           Lucide SVG icons used by icon(name)
.streamlit/config.toml  Streamlit theme (colours, fonts, radius) and server settings
.env.example            Template for .env (API key)
CLAUDE.md               Working rules for Claude Code in this repo (git hygiene)
```

## Data

- **The CSVs in `data/` are the source of truth.** `fields.csv`, `programs.csv`, `career_paths.csv` and `field_demand.csv` hold the data; `sources.csv` says where each record came from.
- **Every record cites a source.** The database rejects any record without one.
- **`verified = 1`** means the key figures were checked on the publisher's own page on the recorded date; the source's notes say what was checked. **`verified = 0`** marks estimates, and the app labels them "Estimate · unverified".
- **Fees** are stored in their own currency, with the period and the year they apply to. They are never converted.
- **Salaries** are early-career pay in India, in lakh rupees per year.
- **Validated rebuilds:** `python -m core.data` checks every row. A bad value, unknown field or missing source is reported by file, row and column, and the old database is kept.

Current state:
- **Programmes:** 6 of 10 verified on 2026-11-30. The other 4 have notes saying what's still missing.
- **Fields, career paths and demand-over-time figures:** illustrative estimates. Replace them with published data before relying on them.

## Design system

- **Look:** strictly black, white and greys; generous whitespace; 1px borders; no shadows; subtle rounded corners.
- **Fonts:** Instrument Serif for headings, Inter for body text, JetBrains Mono for numbers only. A stat whose value is a word, like "Rising", uses the serif.
- **Components** (import from `core.theme`):
  - Layout: `section_title`, `card`, `stat`, `badges`
  - Text: `chips`, `steps`, `back_link`, `note`
  - Data: `range_bars`, `plotly_chart`
  - Icons: `icon(name)`, which inlines a Lucide line icon
  - See them all on the **Design System** page.
- **Charts:**
  - No gridlines. Lines are named inside the plot, so charts keep their width on phones.
  - Keep to **4 series or fewer**. For more, use `plotly_chart(fig, highlight="Name")`.
  - Always use `plotly_chart()` rather than `st.plotly_chart`, or Streamlit's own chart theme overrides the style.
- **Phones:** below 640px the layout switches to one column, with tighter margins, section gaps and heading sizes.

**Adding a page:** create `views/my_page.py` (no `set_page_config`; `app.py` handles it), then add `st.Page("views/my_page.py", title="My page")` to the navigation in `app.py`.

## AI advisor

Settings are constants at the top of `core/agent.py`:

| Constant | Default | Meaning |
|---|---|---|
| `MODEL` | `gemini-3.5-flash-lite` | Stable, fast, on the Gemini free tier (checked 2026-11-30). |
| `THINKING_LEVEL` | `"medium"` | How much the model reasons first. For this model: `minimal`, `low`, `medium`, `high`. |
| `TOP_K` | `8` | Records sent per question. |
| `MAX_OUTPUT_TOKENS` | `8192` | Includes thinking tokens. |

- **Grounded answers:** the system prompt tells the model to answer only from the retrieved records and to cite every fact with `[n]`. For a decision it gives a recommendation, the reasons, a job-vs-studies comparison and a next step.
- **Swapping the LLM:** all provider code is in one function, `stream_llm(system, turns)`. Rewrite that function to use another provider; retrieval, prompting and citations don't change.
- **Free-tier caveats:** Google may use prompts and answers, including the student's quiz answers, to improve its products, and requests per minute are capped. A paid key removes both; use one before real students do.

## Why each technology

**Streamlit (UI and server)**
- The whole app, data tools and chat UI included, is Python, so one person can build and change it quickly.
- Built-in chat elements, forms, tables and caching covered most of what this app needed.
- Trade-off: layout control is limited. The custom look is CSS on top of Streamlit's internals (see risks below).

**Plotly (charts)**
- Interactive hover tooltips with no extra work.
- A custom template keeps every chart monochrome.
- Works natively in Streamlit.
- Simple charts (pay ranges) are plain HTML instead, because they reflow better on phones.

**pandas (tables)**
- Filtering and formatting tables of programmes is a few lines.
- `st.dataframe` takes DataFrames directly.

**SQLite (structured data)**
- No server to run: one file, built from CSVs that stay readable and reviewable in git.
- Constraints catch bad data, and SQL joins attach each record's source.
- More than fast enough for a read-only dataset this size.

**ChromaDB (vector search for the advisor)**
- Runs inside the app process and stores to a local folder, so there's no extra service.
- Comes with a small embedding model that runs locally, so retrieval needs no second API key.

**Google Gemini, via `google-genai` (answers)**
- Free tier for development.
- A fast model with adjustable thinking.
- Google's official SDK supports streaming, so answers appear as they're written.
- Kept behind one function so the provider can change.

**CSV files as the data source**
- People who aren't developers can review and edit data.
- Git shows exactly what changed.
- Validation on rebuild stops bad edits.

**Instrument Serif, Inter, JetBrains Mono (fonts)**
- A serif for character in headings, a highly legible sans for body text, and a monospace with even-width digits so numbers line up.
- All free Google Fonts.

**Lucide icons, inlined as SVG**
- Consistent line icons that take the text colour.
- No icon font or extra requests; only the icons used are in `assets/icons/`.

**python-dotenv**
- Keeps the API key in a git-ignored `.env` file, not in code.

## What could break at scale

Pathfinder is built for a small dataset and a handful of users. These are the
points that would fail first as usage or data grows, roughly in order of
likelihood.

**Users and traffic**

1. **One Gemini key for everyone.** All students share one key's rate limit. The free tier is capped at a low number of requests per minute (see Google's rate-limit page for current numbers), so a classroom using Ask at once would hit "quota used up" errors. There are also no per-user limits, so one user can exhaust it for all.
2. **Streamlit's model is one process with a live connection per user.** Every click re-runs the page script on the server, and each session's chat and quiz answers live in that process's memory.
   - CPU becomes the limit as users grow.
   - A restart wipes every session.
   - Running several servers needs a load balancer with sticky sessions.
3. **Links reload the page and reset the session.** Cards are plain links (`?field=…`), so opening one starts a new session. A student who leaves Ask through a card loses their chat and profile.
4. **Streaming answers hold a worker per question.** Long answers at medium thinking keep the server busy for several seconds each.

**Data and search**

5. **Local files don't share across servers.** SQLite and ChromaDB live on one machine's disk. With several servers, each builds its own copy, and they can drift apart or race while rebuilding. Rebuilding replaces the database file, which on Windows can fail while another process has it open.
6. **The retrieval tricks assume a tiny dataset.** Sending 8 of 19 records works now, and "complete the field's set" relies on a field having only a few programmes.
   - With hundreds of programmes per field, the set won't fit in the prompt, so retrieval needs metadata filters (field, country, fee) and ranking.
   - Each record is embedded whole, with no chunking. The embedding model reads only the start of long text, and it's English-only.
7. **The first Ask request downloads the 80 MB embedding model.** That's slow on a fresh deploy, and it fails completely without internet access.
8. **The data goes stale.** Fees and deadlines change every year, and they're kept up to date by hand in CSVs. The field and demand figures are still estimates.

**Answer quality and safety**

9. **Citations are only as good as the model's `[n]` markers.** A wrong or missing number isn't detected, and the cited text isn't checked against the answer.
10. **Prompt injection.** Students type free text into the prompt. The system prompt asks the model to stay on the data, but nothing enforces it.
11. **Model churn.** Google retires and reroutes model IDs; `gemini-2.5-flash` is rerouted to another model from 2026-12-01. When `MODEL` stops working, the app says so, but someone has to update it.
12. **Privacy.** On the free tier, student questions and quiz answers (including CGPA) may be used by Google. That isn't acceptable for real students without a paid key and a privacy notice.

**Maintenance**

13. **The styling depends on Streamlit's internals.** The CSS targets Streamlit's `data-testid` attributes, which have already changed once (the old `data-baseweb` selectors stopped working in 1.67). A Streamlit upgrade can silently undo parts of the design. Pin the version and check the Design System page after every upgrade.
14. **No automated test suite in the repo.** The checks during development ran from a scratch folder. Moving them into `tests/` with CI would catch regressions.
15. **Big tables on phones.** The programme table scrolls sideways. With more columns or rows it needs a card layout on phones instead.
