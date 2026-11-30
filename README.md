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
| **Explore** | A searchable grid of 6 fields with a preparation-level filter; open one for outlook, preparation, key technologies, a roadmap.sh link, career paths and its source. |
| **Careers** | For one field: a job now vs higher studies (routes, entry requirements, and each road as a timeline in two tabs). Choosing "Start working" reveals "Roles you could land", one tab per role: what you do, entry-level pay in India where published, skills, typical companies (once sourced) and a day in the role. Old `/compare` links show a "Careers has moved" page with an **Open Careers** button. |
| **Programmes** | Three steps: pick a field, pick a country (India, Germany, Ireland, Sweden), then browse matching universities as cards with fees, duration and deadline. Details open in a dialog; tick 2–3 to compare side by side. |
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

## Deploy (Render)

`render.yaml` describes the whole service, so Render can set it up from the repo:

1. Sign in at [render.com](https://render.com) with GitHub.
2. **New > Blueprint**, pick this repository, and confirm.
3. When asked for `GEMINI_API_KEY`, paste your key. It is stored as a secret in Render and never committed. Leave it empty to run without the advisor (the other pages still work).
4. Render installs `requirements.txt`, builds the database (`python -m core.data`) and starts Streamlit on its port. Every push to `main` redeploys.

Notes:
- **Free plan:** 512 MB of memory and the service sleeps after 15 minutes without visitors, so the first visit after a pause takes about a minute. The advisor's local embedding model is the largest memory user; if Ask fails with an out-of-memory error, change `plan: free` to `plan: starter` in `render.yaml`.
- **Python 3.12** is pinned (`PYTHON_VERSION`), because ChromaDB has no wheels for newer versions.
- The database and search index are rebuilt on each deploy and live only on the instance's temporary disk; nothing needs to persist.
- **Why not Vercel or GitHub Pages:** Pages only serves static files, and Vercel runs short-lived functions. Streamlit needs a long-running server that holds a live connection to each visitor.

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
│     ├── views/careers.py  ─┼──► core/queries.py ──► core/data.py         │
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
  home.py, explore.py, careers.py, programs.py, ask.py, design_system.py
core/
  data.py               SQLite schema, CSV validation and seeding, loaders
  programmes.py         Load and validate data/programmes.json; derived facts (verified, first deadline)
  careers.py            Load and validate data/careers.json (roles for the Careers page)
  india.py              Load and validate data/field_india.json (India pay and outlook per field)
  catalog.py            Which line icon stands for each field and country
  queries.py            Cached loaders and display formatting for pages
  agent.py              RAG advisor: index, retrieval, prompt, LLM call, citations
  theme.py              Design system: tokens, CSS, components, icons, chart template
data/                   Seed CSVs and programmes.json (sources of truth). pathfinder.db and chroma/ are generated and git-ignored.
assets/icons/           Lucide SVG icons used by icon(name)
.streamlit/config.toml  Streamlit theme (colours, fonts, radius) and server settings
.env.example            Template for .env (API key)
```

## Data

- **Sources of truth:** `fields.csv`, `career_paths.csv` and `field_demand.csv` (with `sources.csv` saying where each record came from), **`careers.json`** for the roles on the Careers page, and **`programmes.json`** for universities and their master's programmes.
- **Every record cites a source.** The database rejects any record without one.
- **`verified = 1`** means the key figures were checked on the publisher's own page on the recorded date; the source's notes say what was checked. **`verified = 0`** marks estimates, and the app labels them "Estimate · unverified".
- **Fees** are stored in their own currency, with the period and the year they apply to. They are never converted.
- **Salaries** are early-career pay in India, in lakh rupees per year.
- **Validated rebuilds:** `python -m core.data` checks every row. A bad value, unknown field or missing source is reported by file, row and column, and the old database is kept.

**Fields** (`fields.csv`). Each field cites its closest O*NET occupation in `sources.csv` (the Explore page itself shows only "Compiled from public career data"); that row's `url` is the source link, `recorded_on` the date it was last checked and `verified` its status.

| Field | O*NET occupation | roadmap.sh |
|---|---|---|
| AI/Machine Learning | 15-1221.00 Computer and Information Research Scientists | /machine-learning |
| Data Science & Analytics | 15-2051.00 Data Scientists | /ai-data-scientist |
| Cybersecurity | 15-1212.00 Information Security Analysts | /cyber-security |
| Cloud Computing & DevOps | 15-1299.08 Computer Systems Engineers/Architects | /devops |
| IoT & Embedded Systems | 17-2061.00 Computer Hardware Engineers | none exists |
| Software Engineering | 15-1252.00 Software Developers | /software-design-architecture |

- `demand_trend` is O*NET's **US** job outlook ("Bright, will grow rapidly" is stored as `rising`).
- `difficulty` is the O*NET **Job Zone** (1–5, how much preparation is needed), shown as "Preparation".
- `key_skills` are technologies O*NET lists for the occupation.
- **Field salaries in `fields.csv` are no longer shown.** The Explore field page reads India pay and outlook from `data/field_india.json` (below).
- A field with any blank figure stays `verified = 0` and is labelled "Unverified · some figures missing".

Current state:
- **Fields:** 6, all sourced from O*NET and roadmap.sh on 2026-11-30, all unverified because pay is missing. Three map to an imperfect O*NET match (AI/ML, Cloud & DevOps, IoT & Embedded); the source notes say how.
- **Programmes:** see below.
- **Career paths:** a job route and a higher-studies route for all 6 fields. Stages are qualitative early-planning guides (`seed-estimate`); years-to-senior and pay are blank ("Not verified") because no source covers them.
- **Demand-over-time figures:** illustrative estimates for AI/ML and Cybersecurity. Replace them with published data before relying on them.

### India pay and outlook (`data/field_india.json`)

- One record per field:
  - `pay`: a fresher range in INR lakh per year for one named `role` (salary sites list job titles, not fields), with `experience` band, `year`, `source_name`, `source_url` and `last_checked`.
  - `outlook`: `level` Rising / Steady / Declining, a one-line `reason`, `period`, source, `source_kind` (`primary` = the publisher's own page, `secondary` = a report quoting it) and `last_checked`.
- `null` means not verified: the tile shows "Not verified" with its own badge, and tapping the badge's (i) explains what is missing. Filled-in figures clear their badges automatically.
- Secondary sources carry a "Secondary report" badge. Figures older than 120 days (outlook) or 365 days (pay) carry a "Check again" badge.
- **Edit from the command line** (validates before saving; writes today's date):
  ```
  python -m core.india                                   # status: missing / stale / secondary, per field
  python -m core.india set-pay ai-ml --role "Machine Learning Engineer" --min 6 --max 12       --experience "0-1 years" --year 2026 --source-name AmbitionBox --url https://www.ambitionbox.com/...
  python -m core.india set-outlook ai-ml --level Rising --reason "..." --period "November 2026"       --source-name "Naukri JobSpeak" --url https://... --kind primary
  python -m core.india clear-pay ai-ml                   # back to Not verified
  python -m core.data                                    # rebuild; prints what is still missing or stale
  ```
- Today: AI/ML outlook is **Rising** (Naukri JobSpeak, October 2026, via Staffing Industry Analysts: secondary). All pay and the other outlooks are null. AmbitionBox, Naukri and Glassdoor block automated reading, so ranges are entered by hand.
- The advisor (Ask) reads the same file, so its answers give India pay and outlook first and the US outlook second.
- The old `salary_min_lpa` / `salary_max_lpa` columns were removed from `fields.csv` (database schema v6).

### Careers roles (`data/careers.json`)

- **16 roles across the 6 fields** (2–3 per field), each tied to one US occupation profile.
- `what_you_do` and `day` (3 tasks) paraphrase the occupation's **My Next Move** page; `skills.core` / `tools` / `soft` are names copied from its **O*NET OnLine** page (Knowledge; the technologies O*NET flags **In Demand** in job postings for that occupation, with generic office apps dropped and capped at 8; Essential Skills). Both links are in `sources`.
- `pay` (entry / mid / senior, INR lakh per year): each level is a range `{min, max}`, a published average `{avg, basis}`, or null. 15 of 16 roles have an **entry-level average from PayScale India** (self-reported, under 1 year of experience; the `year` field holds the page's "updated" date, some from 2023). Mid and senior are null: PayScale's page text doesn't show them. A pay figure is rejected on rebuild unless it has a year, a source URL and a `last_checked` date.
- `companies` (product / service / startup / government) stay **null** until a published source exists. Empty pay levels and company groups collapse into one short line on the page instead of empty slots.

### Programmes (`data/programmes.json`)

- **One file, read directly.** Universities, each with programmes: fields (Explore slugs), degree, duration, language, tuition (amount, currency, period, who it applies to, year), intakes and deadlines, eligibility (degree, minimum grade, IELTS, TOEFL, entrance exam), official programme URL, source URL, `last_checked`.
- **Validated on every load and every `python -m core.data`.** A bad edit fails with the exact path, e.g. `universities[3].programmes[1].tuition.currency: must be a 3-letter ISO code`.
- **`null` means not confirmed.** The app shows "Check official site" and a "Not verified" badge. Values are copied as the official page words them (durations, deadlines, grades) and never converted or estimated.
- **Coverage (checked 2026-11-30): 18 universities, 56 programmes.**
  - India: IIT Delhi, IIT Bombay, IIT Madras, IIT Hyderabad, IIIT Hyderabad. Only IIIT Hyderabad publishes a readable fee; 2027 deadlines are not yet out. The NIRF ranking site refused access, so no ranks are recorded.
  - Germany: TUM, KIT, TU Darmstadt, TU Berlin, RWTH Aachen.
  - Ireland: Trinity College Dublin, DCU, University of Limerick, University of Galway. UCD blocks automated access, so it is not listed.
  - Sweden: KTH, Chalmers, Uppsala, Lund. Linköping's programme list could not be read.
- **Adding a university:** copy an existing entry, fill only what the official page states, leave the rest `null`, then run `python -m core.data`.

## Design system

- **Look:** strictly black, white and greys; generous whitespace; 1px borders; no shadows; subtle rounded corners.
- **Fonts:** Instrument Serif for headings, Inter for body text, JetBrains Mono for numbers only. A stat whose value is a word, like "Rising", uses the serif.
- **Components** (import from `core.theme`):
  - Layout: `section_title`, `card`, `card_grid` (`with card_grid(key):` a responsive 3/2/1-column grid of `choice_card`s), `choice_card` (a whole card that acts as a button, no page reload; the only card with a hover state), `page_header` (Back to Home, optional in-page Back / Start over, and a text breadcrumb), `stat`, `badges`, `breadcrumb`
  - Facts: `fact_html` / `facts` (icon, label, value; a `None` value shows "Check official site" with a "Not verified" badge)
  - Text: `chips`, `steps`, `note` (none of these react to hover or clicks)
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
3. **Navigation is deliberately narrow.** Only the sidebar, the four Home cards and labelled buttons (Back to Home, Back, Start over, Open Careers) change what you see; nothing redirects on its own. Choices live in session state, not the URL, so a field or country can't be bookmarked or shared. `app.py` clears each page's flow (`explore_*`, `careers_*`, `prog_*`, `cmp-*`) when the user switches page, so every page starts fresh; Ask keeps its chat and profile on purpose.
4. **Streaming answers hold a worker per question.** Long answers at medium thinking keep the server busy for several seconds each.

**Data and search**

5. **Local files don't share across servers.** SQLite and ChromaDB live on one machine's disk. With several servers, each builds its own copy, and they can drift apart or race while rebuilding. Rebuilding replaces the database file, which on Windows can fail while another process has it open.
6. **The retrieval tricks assume a tiny dataset.** Sending 8 of 68 records works now, and "complete the field's set" relies on a field having only a few programmes.
   - With hundreds of programmes per field, the set won't fit in the prompt, so retrieval needs metadata filters (field, country, fee) and ranking.
   - Each record is embedded whole, with no chunking. The embedding model reads only the start of long text, and it's English-only.
7. **The first Ask request downloads the 80 MB embedding model.** That's slow on a fresh deploy, and it fails completely without internet access.
8. **The data goes stale.** Fees and deadlines change every year, and they're kept up to date by hand in CSVs and JSON. The demand-over-time figures are still estimates.

**Answer quality and safety**

9. **Citations are only as good as the model's `[n]` markers.** A wrong or missing number isn't detected, and the cited text isn't checked against the answer.
10. **Prompt injection.** Students type free text into the prompt. The system prompt asks the model to stay on the data, but nothing enforces it.
11. **Model churn.** Google retires and reroutes model IDs; `gemini-2.5-flash` is rerouted to another model from 2026-12-01. When `MODEL` stops working, the app says so, but someone has to update it.
12. **Privacy.** On the free tier, student questions and quiz answers (including CGPA) may be used by Google. That isn't acceptable for real students without a paid key and a privacy notice.

**Maintenance**

13. **The styling depends on Streamlit's internals.** The CSS targets Streamlit's `data-testid` attributes, which have already changed once (the old `data-baseweb` selectors stopped working in 1.67). A Streamlit upgrade can silently undo parts of the design. Pin the version and check the Design System page after every upgrade.
14. **No automated test suite in the repo.** The checks during development ran from a scratch folder. Moving them into `tests/` with CI would catch regressions.
15. **Big tables on phones.** The programme table scrolls sideways. With more columns or rows it needs a card layout on phones instead.
