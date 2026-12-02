# Pathfinder

Pathfinder helps students in India decide between starting a job and going on to
higher studies. Pick a field, see what the work involves and what it pays, compare
the road to a job with the road through a master's, browse universities that offer
it, and ask an AI advisor that answers only from Pathfinder's data and cites its
sources.

**Live demo:** https://pathfinder-t6dy.onrender.com (free hosting: the first visit
after a quiet spell takes about a minute to wake up).

## Features

- **Home.** Four cards, one per tool. Home is the hub: there is no sidebar menu,
  and every other page has a "Back to Home" button and a breadcrumb at the top.
- **Explore.** A grid of 6 fields (AI/ML, Data Science, Cybersecurity, Cloud &
  DevOps, IoT & Embedded, Software Engineering) with search and each field's
  programme count. Open a field for:
  - India fresher pay and India job outlook first, with the US outlook as a small
    second line. Any figure without a published source shows "Not verified" with
    a badge you can tap for what's missing.
  - Key technologies, a roadmap.sh link, job and study routes, and a
    demand-over-time chart where data exists.
- **Careers.** For one field: a job now vs higher studies (routes, entry
  requirements, and each road as a timeline in two tabs). Choosing "Start
  working" reveals "Roles you could land", one tab per role: what you do,
  entry-level pay in India where published, skills (core, tools, soft) and a day
  in the role.
- **Programmes.** Three steps: field, country (India, Germany, Ireland, Sweden),
  then matching universities as cards with fees, duration and deadline. Details
  open in a dialog; tick 2–3 universities to compare them side by side. Back and
  Start over move between steps.
- **Ask.** An optional three-question profile (interests, CGPA, goal), then a
  chat with the advisor. Answers are short and pointwise: a bold one-line answer,
  bullets with exact figures, a table when comparing programmes, and a next step.
  Every fact cites a numbered Pathfinder record, listed with links below the answer.
- **Honest data.** Unknown values are left empty and shown as "Not verified" or
  "Check official site". Nothing is estimated to fill a gap.
- **Black-and-white design system** that works on phones, with line icons and no
  colour, set entirely in Roboto Mono.
- **Dark mode.** A "Dark mode" / "Light mode" button in the top-right corner of
  every page switches the whole app, charts and dialogs included. Until someone
  picks, it follows the device or browser setting.
- **Design System page** listing every component, at `/design_system`. It exists
  only when running locally; the live site doesn't have it.

## Screenshots

| | |
|---|---|
| **Home** ![Home](docs/screenshots/home.png) | **Explore** ![Explore](docs/screenshots/explore.png) |
| **A field: India first** ![Field detail](docs/screenshots/field.png) | **Careers: roles you could land** ![Careers](docs/screenshots/careers.png) |
| **Programmes: AI/ML in Germany** ![Programmes](docs/screenshots/programmes.png) | **Ask** ![Ask](docs/screenshots/ask.png) |

In dark mode:

| | |
|---|---|
| **Home** ![Home, dark](docs/screenshots/home-dark.png) | **Explore** ![Explore, dark](docs/screenshots/explore-dark.png) |
| **A field** ![Field detail, dark](docs/screenshots/field-dark.png) | **Careers** ![Careers, dark](docs/screenshots/careers-dark.png) |
| **Programmes** ![Programmes, dark](docs/screenshots/programmes-dark.png) | **Ask** ![Ask, dark](docs/screenshots/ask-dark.png) |

On a phone (390×844):

| | | |
|---|---|---|
| ![Home on a phone](docs/screenshots/home-mobile.png) | ![Explore on a phone](docs/screenshots/explore-mobile.png) | ![Field on a phone](docs/screenshots/field-mobile.png) |
| ![Careers on a phone](docs/screenshots/careers-mobile.png) | ![Programmes on a phone](docs/screenshots/programmes-mobile.png) | ![Ask on a phone](docs/screenshots/ask-mobile.png) |

`docs/screenshots/captured.json` records when the images were taken and from which
commit, since figures on the pages change with the data. To retake them, with the
app running:

```powershell
pip install -r requirements-dev.txt
python scripts/take_screenshots.py --mobile --dark --channel msedge   # uses Edge, built into Windows: no download
# or: python -m playwright install chromium  (about 150 MB), then run without --channel
# options: --only careers ask, --base-url http://localhost:8600
```

The script clicks through each flow like a visitor (AI/ML; Cybersecurity >
Start working; AI/ML > Germany), waits for Streamlit to finish drawing, and
refuses to save a page that is blank or has its key content off screen. If a
button is renamed, it names the step and selector that broke and still takes
the other shots. Ask is captured as it opens: nothing is typed and the Gemini
key is never used.

## Tech stack

| Component | Technology | Purpose |
|---|---|---|
| UI and server | Streamlit 1.67 | Pages, navigation, dialogs, chat, caching, all in Python |
| Charts | Plotly | Demand-over-time chart on Explore, with a monochrome template |
| Data handling | pandas | Loading and filtering tables between the database and pages |
| Structured data | SQLite (Python's `sqlite3`) | Fields, career paths, demand and sources, built from the CSVs |
| Content files | JSON (`programmes.json`, `careers.json`, `field_india.json`) | Universities, roles, India pay and outlook, with validation |
| Retrieval | ChromaDB storing Gemini embeddings (`gemini-embedding-001`) | Finds the records most relevant to an Ask question; no model runs on the server |
| LLM | Google Gemini via `google-genai` | Writes the advisor's answers, streamed |
| Config | python-dotenv | Reads `GEMINI_API_KEY` from a git-ignored `.env` locally |
| Fonts and icons | Roboto Mono; Lucide SVG | One monospace family for headings, body and numbers; line icons inlined as SVG |
| Light and dark | `[theme.light]` / `[theme.dark]` in `.streamlit/config.toml`, matching CSS tokens, `theme_toggle()` | A button switches modes; the device setting is the default |
| Hosting | Render (`render.yaml` Blueprint) | Runs the Streamlit server; redeploys on every push to `main` |
| Screenshots (dev only) | Playwright, with Edge, Chrome or Chromium (`requirements-dev.txt`) | Retakes the README screenshots, desktop and phone; not installed on Render |

## Run locally

Requires **Python 3.12**. ChromaDB has no prebuilt wheels for newer versions.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then put your Gemini key after GEMINI_API_KEY=
streamlit run app.py
```

Open http://localhost:8501. Everything except the Ask page works without an API key.

- **Gemini key:** free from https://aistudio.google.com/apikey. `.env` is git-ignored; never commit it.
- **Environment variables:**
  - `GEMINI_API_KEY`: the advisor's key.
  - `PATHFINDER_DEV`: optional. `1` enables the Design System page (`/design_system`) and `0` removes it. By default it exists locally and not on Render.
- **First run:** the database is built from the CSVs automatically. The first Ask question builds the search index with one Gemini embedding call for all records (a few seconds).
- **After editing a data file in `data/`:** run `python -m core.data`. It validates everything, rebuilds the database, and lists the India figures still missing or stale. The search index rebuilds itself.
- **After editing `core/` files:** if a change doesn't show after a reload, restart `streamlit run`. Streamlit sometimes keeps an old copy of a shared module.

## Check everything works

`scripts/check_e2e.py` drives a real browser through every feature and fails on
any error:
- **Home:** the four cards and Back to Home.
- **Explore:** search, a field page and its info badge, and Back to Explore.
- **Careers:** the field picker and role tabs.
- **Programmes:** the steps, both dialogs, Back and Start over.
- **Ask:** two real questions, with sources, and Clear conversation.
- **Elsewhere:** the light/dark button and the old `/compare` link.

```powershell
pip install -r requirements-dev.txt          # once; then: python -m playwright install chromium
python scripts/check_e2e.py                                       # the local app on :8501
python scripts/check_e2e.py https://pathfinder-t6dy.onrender.com  # the live site
```

It prints one PASS/FAIL line per check (18 in all) and exits non-zero if any fail. The
Ask checks send two real questions, so they use the Gemini key's quota. Last run:
18 of 18 passed, locally and on the live site.

## Deploy (Render)

`render.yaml` describes the whole service, so Render can set it up from the repo:

1. Sign in at [render.com](https://render.com) with GitHub.
2. **New > Blueprint**, pick this repository, and confirm.
3. When asked for `GEMINI_API_KEY`, paste your key. Render stores it as a secret; it is never committed. Leave it empty to run without the advisor; the other pages still work.
4. Render installs `requirements.txt`, builds the database (`python -m core.data`) and starts Streamlit on the port it assigns. Every push to `main` redeploys.

What the Blueprint sets:

| Setting | Value | Why |
|---|---|---|
| `PYTHON_VERSION` | 3.12.10 | ChromaDB has no wheels for newer Pythons |
| `GEMINI_API_KEY` | entered in the dashboard (`sync: false`) | Keeps the key out of the repo |
| `STREAMLIT_CLIENT_SHOW_ERROR_DETAILS` | `type` | Visitors see only the error type; full tracebacks stay in the Render logs |
| `healthCheckPath` | `/_stcore/health` | Render waits for this before sending traffic |
| `RENDER=true` | set by Render itself | The app leaves out the Design System page when it sees it |

**Free-plan limits:**
- **Memory:** 512 MB, and the service sleeps after 15 minutes without visitors.
- **Ask:** earlier versions ran a local embedding model, and on the free plan the first Ask question restarted the server before it could answer. Embeddings now come from the Gemini API, so no model is downloaded or run on the server.
- **Gemini free tier:** building the search index embeds all 74 records at once, which uses most of a minute's embedding allowance; each question then needs one embedding and one answer call.
- **Disk:** the database and search index are rebuilt on each deploy and live only on the instance's temporary disk. Nothing needs to persist.

## Project structure

```
app.py         Entry point: theme, page registry (no sidebar menu), per-page state reset
views/         One file per page (home, explore, careers, programs, ask, design_system)
core/          Data loading and validation, cached queries, the RAG advisor, the design system
data/          Sources of truth: CSVs and JSON files (pathfinder.db and chroma/ are generated, git-ignored)
assets/icons/  Lucide SVG line icons used by icon(name)
docs/          README images (docs/screenshots/) and evaluation reports (docs/eval/)
scripts/       Developer tools: check_e2e.py (end-to-end check), take_screenshots.py (README images), eval_retrieval.py (retrieval evaluation)
tests/eval/    Evaluation questions with the records each should retrieve
render.yaml    Render deployment Blueprint
requirements.txt / requirements-dev.txt   App dependencies / extra developer tools (Playwright)
```

`views/` is deliberately not called `pages/`: Streamlit auto-runs a folder named `pages/` on a cold start, which would skip the router in `app.py`.

<details>
<summary>File-by-file</summary>

```
core/
  data.py         SQLite schema, CSV validation and seeding, loaders; python -m core.data rebuilds
  programmes.py   Load and validate data/programmes.json; derived facts (verified, first deadline)
  careers.py      Load and validate data/careers.json (roles for the Careers page)
  india.py        Load, validate and edit data/field_india.json (India pay and outlook per field)
  catalog.py      Which line icon stands for each field and country
  queries.py      Cached loaders and display formatting for pages
  agent.py        RAG advisor: Gemini embeddings, index, retrieval, prompt, LLM call, citations
  search.py       Keyword (BM25) ranking and rank fusion, used by the evaluation baselines
  theme.py        Design system: light and dark tokens, CSS, components, icons, chart templates
scripts/
  check_e2e.py         Clicks through every feature in a real browser, local or live
  take_screenshots.py  Retakes the README screenshots (desktop, --mobile, --dark)
  eval_retrieval.py    Scores retrieval on tests/eval/*.json and writes docs/eval/
tests/eval/
  questions.json  41 questions with the records each should retrieve (used for tuning)
  holdout.json    10 questions written after tuning, run once
.streamlit/config.toml  Streamlit theme: shared fonts and shape, light and dark colours, server settings
.env.example            Template for .env (API key, optional PATHFINDER_DEV)
```
</details>

## Architecture

```
                         Browser (desktop or phone)
                                   │  WebSocket
                                   ▼
┌──────────────────────────── Streamlit server ────────────────────────────┐
│                                                                          │
│  app.py ─ router: page config, theme CSS, pages, state reset             │
│     │                                                                    │
│     ├── views/home.py                                                    │
│     ├── views/explore.py  ─┐                                             │
│     ├── views/careers.py  ─┼──► core/queries.py ──► core/data.py         │
│     ├── views/programs.py ─┘    (cached per data       │                 │
│     │                            version)              ▼                 │
│     │                                            data/pathfinder.db      │
│     │                                            (SQLite, generated)     │
│     │                                            + data/*.json           │
│     └── views/ask.py ──► core/agent.py                                   │
│           (quiz, chat)     ├─ retrieve() ──► ChromaDB  data/chroma/      │
│                            │                 (Gemini embeddings)         │
│                            └─ stream_llm() ─────────────────────────┐    │
│                                                                     │    │
│  core/theme.py ─ tokens, CSS, components, icons, Plotly template    │    │
└─────────────────────────────────────────────────────────────────────┼────┘
                                                                      │ HTTPS
                                                                      ▼
                                                          Google Gemini API
```

**How an Ask question is answered**

```
question + profile ─► Gemini embedding ─► rank all records by similarity (ChromaDB)
                     ─► 8 records: the top ranked, with the asked-about field's overview, and
                        off-topic records swapped for programmes in the right field and country
                        (a question comparing programmes gets the field's whole list, up to 16)
                     ─► prompt: numbered records [1]..[n], profile, question
                     ─► Gemini (thinking: medium), streamed back
                     ─► [n] markers in the answer ─► source list with links + verified badges
```

## Design decisions

Each choice below is what the code does today, with the trade-offs it brings.

### Streamlit for the UI and server
- **Why:** the whole app is Python: pages, data tools and chat UI alike. The code relies on Streamlit's built-ins:
  - `st.navigation` for pages;
  - `st.dialog` for programme details and comparison;
  - `st.chat_message` and `st.chat_input` for Ask;
  - `st.cache_data` keyed on the data version;
  - session state for each page's flow.
- **Why not the alternatives:** a separate frontend (React or similar) with a Python API would mean two codebases and a JavaScript build for a one-person project. Server-rendered Flask or Django pages would need hand-written interactivity for dialogs, tabs and streaming chat.
- **Advantages:**
  - Fast to build and change.
  - Streaming answers and dialogs come built in.
  - One language end to end.
- **Disadvantages:**
  - Every click re-runs the page script on the server.
  - Choices live in session state, not the URL, so they can't be bookmarked.
  - The custom look is CSS on top of Streamlit's internal `data-testid`s, which can change between versions.
  - It needs a long-running server, so static hosts are out.

### SQLite for structured data
- **Why:** `python -m core.data` builds one SQLite file from the CSVs in `data/`.
  - Each table uses CHECK constraints and a foreign key to `sources`, so every record must cite a source.
  - Pages join that source in for badges and links.
  - The build writes to a temporary file and swaps it in, so a bad edit keeps the old database.
- **Why not the alternatives:** a server database like PostgreSQL adds a service to run and secure for a small, read-only dataset. Reading the CSVs straight into pandas would lose the constraints and the source joins.
- **Advantages:**
  - No server.
  - Bad data is rejected at build time, with the file, row and column named.
  - The generated file is git-ignored, so the CSVs stay the reviewable source.
- **Disadvantages:**
  - The data lives on one machine.
  - Each server instance builds its own copy.
  - Replacing the file can fail on Windows while another process holds it open.

### ChromaDB with Gemini embeddings for the advisor's retrieval (RAG)
- **Why:**
  - `core/agent.py` turns every field, programme and career path into a text record, embeds them with the Gemini API (`gemini-embedding-001`, 768 dimensions), and stores the vectors in an embedded ChromaDB collection in `data/chroma/`.
  - The collection carries a hash of its content and the embedding model, and rebuilds itself only when either changes.
  - Ranking is then adjusted for the field, country and university the question names (see Evaluation).
- **Why not the alternatives:**
  - **A local embedding model** (the original all-MiniLM-L6-v2): an 80 MB download and slow on a small CPU. On Render's free plan the first question restarted the server before answering. It also found fewer of the right records (87% recall, against 96% with Gemini embeddings and the same logic).
  - **Keyword search (BM25):** finds only 50% of the right records for paraphrased questions. Blending it in at half weight helped the old local model with exact names, but with Gemini embeddings it lowered recall (92% vs 97%), so its weight is now 0 (`KEYWORD_WEIGHT`).
  - **A hosted vector database:** adds an account, a key and network calls for 74 records.
  - **Sending all the data with every question:** prompts would be large and slow.
- **Advantages:**
  - No model on the server: nothing to download, little memory or CPU.
  - Uses the same key as the answers.
  - Measured: 100% recall on the main question set and on 10 held-out questions.
- **Disadvantages:**
  - Every question needs one extra API call (an embedding) before the answer, and the free tier limits embeddings per minute.
  - Retrieval needs the API key and internet; without a key the advisor is off (the rest of the app works).
  - ChromaDB pins the project to Python 3.12.
  - The field, country and university word lists in `core/agent.py` are hand-written and need updating when data is added.

### Gemini API for answers
- **Why:** the advisor uses `google-genai` with `gemini-3.5-flash-lite` (the `MODEL` constant): a fast model on the free tier, with adjustable thinking (`THINKING_LEVEL`) and streaming, so answers appear as they're written. All provider code sits in one function, `stream_llm()`.
- **Why not the alternatives:**
  - The advisor first used the Anthropic API and was moved to Gemini; a free tier suits a student project in development.
  - A local open-source model would need far more memory and CPU than the app's server has.
- **Advantages:**
  - No cost while developing.
  - Streamed answers.
  - Swapping providers means rewriting one function; retrieval, prompts and citations stay the same.
- **Disadvantages:**
  - One key's rate limit is shared by every visitor.
  - On the free tier Google may use prompts, including quiz answers.
  - Model IDs get retired, so `MODEL` needs occasional updates.

### JSON data files for nested content
- **Why:** universities, roles and India figures are nested, and each comes with its own provenance, so they live in JSON:
  - `programmes.json`: universities → programmes → tuition, intakes, eligibility;
  - `careers.json`: roles → skills, companies, pay levels;
  - `field_india.json`: pay and outlook, each with source, period and date.

  Each file has a hand-written validator (`core/programmes.py`, `careers.py`, `india.py`). It names the exact path of a bad value, rejects a figure without a source and date, and treats `null` as "not verified". `python -m core.india` edits `field_india.json` safely from the command line.
- **Why not the alternatives:**
  - Flat CSVs would need dozens of columns or many linked files for this shape.
  - Putting it in SQLite tables would make every edit a SQL statement.
  - A spreadsheet or CMS would lose review in git and validation on rebuild.
- **Advantages:**
  - Readable and reviewable in git.
  - A bad edit fails loudly with its exact location.
  - Gaps stay visible instead of being estimated.
- **Disadvantages:**
  - Edited by hand, so keeping fees, deadlines and pay current is manual.
  - Two storage styles in one project: CSV built into SQLite, and JSON read directly.

### Roboto Mono and a light/dark toggle
- **Why:**
  - One monospace family (Roboto Mono, the font Major League Hacking uses) gives a precise, technical look, and numbers line up without a separate number font.
  - Dark mode uses Streamlit's own `[theme.light]` / `[theme.dark]` config, so Streamlit's widgets switch too, not just the custom parts.
  - Streamlit can't change its theme from Python, but it remembers a visitor's choice in the browser and applies it when a page loads. The toggle (`theme_toggle()` in `core/theme.py`) saves the opposite mode for every page path and reloads.
  - The app's CSS and charts read the active theme from `st.context.theme`, so everything matches. Before Streamlit reports a theme, the CSS follows the device setting with a `prefers-color-scheme` media query.
- **Why not the alternatives:**
  - **Recolouring only the app's own CSS** from a session-state switch: Streamlit's inputs, tabs, checkboxes and dialogs would stay in the old mode.
  - **Showing Streamlit's settings menu,** which has a theme picker: it also exposes developer options, and a menu is less obvious than a button.
  - **Keeping the serif headings:** Instrument Serif read as decorative rather than precise.
- **Advantages:**
  - One font file instead of three.
  - Visitors start in the mode their device already uses, and one click switches it.
  - The choice is remembered on every page and on later visits in the same browser.
  - Light and dark share one set of token names, so components need no changes.
- **Disadvantages:**
  - Monospace text is wider, so pages hold fewer words per line.
  - Switching reloads the page, which starts a fresh session. An open Ask chat is cleared, as happens anyway when leaving the page.
  - The toggle writes Streamlit's own browser-storage key (`stActiveTheme-<path>-v2`). A Streamlit upgrade could rename it; the toggle would then stop working until updated, but nothing else breaks.

### `render.yaml` for deployment
- **Why:** the Render Blueprint keeps the whole deployment in the repo:
  - build and start commands;
  - the pinned Python version;
  - the health check and auto-deploy on push;
  - the key declared as a dashboard secret;
  - short error messages for visitors.

  Render runs a long-lived web service, which Streamlit needs for its live connection to each visitor.
- **Why not the alternatives:**
  - GitHub Pages serves only static files, and Vercel runs short-lived serverless functions; neither can run Streamlit.
  - Streamlit Community Cloud would also work. Render was the host chosen for this project, and its Blueprint keeps the settings versioned.
- **Advantages:**
  - Reproducible setup.
  - Deploys on every push.
  - The key never touches git.
  - Developer-only pages and error details are hidden from visitors automatically.
- **Disadvantages:**
  - The free plan sleeps after 15 minutes idle.
  - The disk is temporary, so data is rebuilt on every deploy.

## Data sources and disclaimer

> **Disclaimer.** Fees, deadlines, pay and job outlook in Pathfinder are
> **indicative only**. They were copied from public pages on the dates shown and
> change often. Always confirm on the university's or employer's official site
> before applying or deciding. Values marked "Not verified" or "Check official
> site" could not be confirmed.

Where the data comes from:

| Data | Source |
|---|---|
| Field summaries, key technologies, US job outlook | O*NET (US Department of Labor), via each field's closest occupation |
| Learning roadmaps | roadmap.sh |
| Role descriptions and daily tasks | My Next Move (US Department of Labor), paraphrased |
| Role skills and tools | O*NET OnLine (Knowledge, "In Demand" technologies, Essential Skills) |
| Role entry-level pay in India | PayScale India (self-reported salaries) |
| India job outlook | Naukri JobSpeak (AI/ML, October 2026, via Staffing Industry Analysts) |
| Universities and programmes | Each university's official programme pages |
| Career-path stages, demand-over-time chart | Pathfinder's own estimates, labelled as such |

- **Every record cites a source.** The database rejects any record without one.
- **Verified sources:** `verified = 1` means the key figures were checked on the publisher's own page on the recorded date. `verified = 0` marks estimates, labelled "Estimate · unverified" in the app.
- **Fees** are stored in their own currency, with the period and the year they apply to. They are never converted.
- **Pay** is in lakh rupees per year.

### Fields (`data/fields.csv`)

Each field cites its closest O*NET occupation in `sources.csv`. The Explore page itself shows only "Compiled from public career data".

| Field | O*NET occupation | roadmap.sh |
|---|---|---|
| AI/Machine Learning | 15-1221.00 Computer and Information Research Scientists | /machine-learning |
| Data Science & Analytics | 15-2051.00 Data Scientists | /ai-data-scientist |
| Cybersecurity | 15-1212.00 Information Security Analysts | /cyber-security |
| Cloud Computing & DevOps | 15-1299.08 Computer Systems Engineers/Architects | /devops |
| IoT & Embedded Systems | 17-2061.00 Computer Hardware Engineers | none exists |
| Software Engineering | 15-1252.00 Software Developers | /software-design-architecture |

- `demand_trend` is O*NET's **US** job outlook ("Bright, will grow rapidly" is stored as `rising`), shown as the small "United States" line.
- `difficulty` is the O*NET **Job Zone** (1–5, how much preparation is needed). It's kept in the data but no longer shown in the app or given to the advisor.
- Three fields map to an imperfect O*NET match (AI/ML, Cloud & DevOps, IoT & Embedded); the source notes say how.
- **Career paths** (`career_paths.csv`): a job route and a higher-studies route for all 6 fields. Stages are qualitative early-planning guides; years-to-senior and pay are blank ("Not verified").
- **Demand over time** (`field_demand.csv`): illustrative estimates for AI/ML and Cybersecurity only. Replace them with published data before relying on them.

### India pay and outlook (`data/field_india.json`)

- **One record per field:**
  - `pay`: a fresher range in INR lakh per year for one named `role` (salary sites list job titles, not fields), with `experience` band, `year`, `source_name`, `source_url` and `last_checked`.
  - `outlook`: `level` (Rising / Steady / Declining), a one-line `reason`, `period`, source, `source_kind` (`primary` = the publisher's own page, `secondary` = a report quoting it) and `last_checked`.
- **Empty values:** `null` shows as "Not verified" with a badge. Filled-in figures clear their badges automatically.
- **Other badges:** secondary sources carry a "Secondary report" badge. Figures older than 120 days (outlook) or 365 days (pay) carry a "Check again" badge.
- **Editing:** use the command line, which validates before saving and writes today's date:
  ```
  python -m core.india                                   # status: missing / stale / secondary, per field
  python -m core.india set-pay ai-ml --role "Machine Learning Engineer" --min 6 --max 12 \
      --experience "0-1 years" --year 2026 --source-name AmbitionBox --url https://www.ambitionbox.com/...
  python -m core.india set-outlook ai-ml --level Rising --reason "..." --period "November 2026" \
      --source-name "Naukri JobSpeak" --url https://... --kind primary
  python -m core.india clear-pay ai-ml                   # back to Not verified
  python -m core.data                                    # rebuild; prints what is still missing or stale
  ```
- **Today:** the AI/ML outlook is **Rising** (secondary source). All pay figures and the other outlooks are empty. AmbitionBox, Naukri and Glassdoor block automated reading, so ranges are entered by hand.
- **The advisor** reads the same file, so its answers give India pay and outlook first.

### Careers roles (`data/careers.json`)

- **16 roles across the 6 fields** (2–3 per field), each tied to one US occupation profile.
- **Descriptions:** `what_you_do` and `day` (3 tasks) paraphrase the occupation's My Next Move page.
- **Skills:** `skills.core`, `tools` and `soft` are copied from O*NET OnLine. Tools are the technologies O*NET flags "In Demand" in job postings, with generic office apps dropped and capped at 8.
- **Pay:** `pay` covers entry, mid and senior. 15 of 16 roles have an entry-level average from PayScale India (under 1 year of experience; some pages were last updated in 2023). Mid and senior are empty. A pay figure is rejected unless it has a year, a source URL and a `last_checked` date.
- **Companies:** `companies` stay empty until a published source exists. Empty pay levels and company groups collapse into one short line on the page.

### Programmes (`data/programmes.json`)

- **What's stored:** universities, each with programmes, with these details for each programme:
  - fields, degree, duration, language;
  - tuition: amount, currency, period, who pays it, year;
  - intakes and deadlines;
  - eligibility: degree, minimum grade, IELTS, TOEFL, entrance exam;
  - the official programme URL, a source URL and `last_checked`.
- **Validated on every load and every rebuild.** A bad edit fails with the exact path, e.g. `universities[3].programmes[1].tuition.currency: must be a 3-letter ISO code`.
- **`null` means not confirmed.** The app shows "Check official site" and a "Not verified" badge. Values are copied as the official page words them, and never converted or estimated.
- **Coverage (checked 2026-11-30): 18 universities, 56 programmes.**
  - India: IIT Delhi, IIT Bombay, IIT Madras, IIT Hyderabad, IIIT Hyderabad. Only IIIT Hyderabad publishes a readable fee, and 2027 deadlines are not yet out.
  - Germany: TUM, KIT, TU Darmstadt, TU Berlin, RWTH Aachen.
  - Ireland: Trinity College Dublin, DCU, University of Limerick, University of Galway.
  - Sweden: KTH, Chalmers, Uppsala, Lund.
- **Adding a university:** copy an existing entry, fill only what the official page states, leave the rest `null`, then run `python -m core.data`.

## Design system

- **Look:** strictly black, white and greys; generous whitespace; 1px borders; no shadows; subtle rounded corners.
- **Font:** Roboto Mono for everything (headings at weight 600, body at 400), the same family Major League Hacking uses: precise, even letter widths, numbers that line up.
- **Dark mode:**
  - Streamlit applies `[theme.light]` or `[theme.dark]` from `.streamlit/config.toml`: the visitor's choice if they've used the toggle, otherwise their device setting.
  - The app's own CSS uses `COLORS_DARK` when Streamlit reports a dark theme, or falls back to a `prefers-color-scheme: dark` media query.
  - Charts use the `pathfinder-dark` Plotly template when Streamlit reports a dark theme.
  - The dark palette is the light greys inverted: page `#0E0E0E`, text `#EDEDED`, borders `#2A2A2A`.
  - The **Dark mode / Light mode** button is fixed in the top-right corner of every page (`theme_toggle()`, called from `app.py`).
- **Interaction:** only things that do something react to hover: click cards, buttons and links. Stats, chips, badges and info cards stay still.
- **Components** (import from `core.theme`):
  - **Layout:**
    - `section_title`, `card`, `stat`, `badges`, `breadcrumb`;
    - `card_grid`: a responsive 3/2/1-column grid of click cards;
    - `choice_card`: a whole card that acts as a button, with no page reload;
    - `page_header`: Back to Home, an optional Back or Start over, and the breadcrumb.
  - **Facts and badges:**
    - `fact_html` / `facts`: icon, label, value; an empty value shows "Check official site" with a "Not verified" badge;
    - `info_badge_html`: a badge with a tap-to-open note;
    - `stat_line_html`: a small second line inside a stat.
  - **Text:** `chips`, `steps`, `note`.
  - **Charts:** `plotly_chart` (picks the `pathfinder` or `pathfinder-dark` template), `range_bars`.
  - **Theme:** `COLORS` / `COLORS_DARK` tokens; `is_dark()` and `palette()` give the current mode for anything drawn in Python.
  - **Icons:** `icon(name)`, which inlines a Lucide line icon.
  - See them all on the Design System page, at `/design_system` (local only).
- **Charts:**
  - No gridlines; lines are named inside the plot.
  - At most 4 series; for more, use `plotly_chart(fig, highlight="Name")`.
  - Always use `plotly_chart()`, not `st.plotly_chart`, or Streamlit's own chart theme overrides the style.
- **Phones:** below 640px the layout switches to one column, with tighter margins, section gaps and heading sizes.

**Adding a page:** create `views/my_page.py`, without `set_page_config` (`app.py` handles it). Then add `st.Page("views/my_page.py", title="My page")` to the navigation in `app.py`.

## AI advisor

Settings are constants at the top of `core/agent.py`:

| Constant | Default | Meaning |
|---|---|---|
| `MODEL` | `gemini-3.5-flash-lite` | Stable, fast, on the Gemini free tier (checked 2026-11-30). |
| `THINKING_LEVEL` | `"medium"` | How much the model reasons first: `minimal`, `low`, `medium`, `high`. |
| `TOP_K` | `8` | Records sent per question. |
| `MAX_OUTPUT_TOKENS` | `8192` | Includes thinking tokens. |
| `MAX_COMPARE_K` | `16` | Records sent when a question compares programmes ("cheapest", "earliest deadline"): the field's whole list. |
| `EMBED_MODEL` | `gemini-embedding-001` | Embeds records and questions for search (768 dimensions, `EMBED_DIM`). |
| `KEYWORD_WEIGHT` | `0.0` | Weight of a keyword (BM25) ranking merged with the embedding ranking. Off: it lowered recall with Gemini embeddings. |
| `FOCUS_FROM_TOP` | `3` | If the question names no field, the fields of the top 3 results count as the ones asked about. |
| `FIELD_WORDS`, `COUNTRY_WORDS` | word lists | How a question names a field ("cyber", "devops") or a country ("IITs" counts as India). Update them when fields or countries are added. |

- **Grounded answers:** the system prompt tells the model to answer only from the retrieved records and to cite every fact with `[n]`.
- **Pointwise format:** a bold one-line answer, then bullets of one fact each with exact figures, a Markdown table for programme comparisons, and about 200 words at most. For a decision it adds Recommendation, Why, Job vs higher studies and Next step. Questions outside Pathfinder's data get a one-line "not covered" and where to look, with no citations.
- **Swapping the LLM:** all provider code is in `stream_llm(system, turns)`. Rewrite that one function to use another provider.
- **Free-tier caveats:** Google may use prompts and answers, including the student's quiz answers, to improve its products, and requests per minute are capped. Use a paid key before real students do.

## Evaluation

How well does the advisor find the right records? `tests/eval/questions.json` has
41 questions in six kinds, each with the records that should come back. Where
possible those are chosen by rule from the data, e.g. "every cybersecurity programme
in Germany". `scripts/eval_retrieval.py` scores several ways of finding records,
each on the records it actually sends. No LLM and no API key are involved: this
measures only what reaches the prompt. Full reports, with every question:
[docs/eval/retrieval.md](docs/eval/retrieval.md) and [docs/eval/holdout.md](docs/eval/holdout.md).

### Three stages

| Weakness found | Fix |
|---|---|
| Comparisons ("cheapest", "earliest deadline") need a field's whole list, which didn't fit in 8 slots | A question that compares programmes gets that field's programmes, up to 16, filtered by any country named |
| The fill step ignored the country, swapping in programmes from elsewhere | Fill only adds programmes from the named country; each programme now knows all its fields, not just its main one |
| The local embedding model missed exact names ("KTH") and paraphrases, and crashed the free host | Gemini embeddings; fields and universities named in the question are spotted directly |
| A field named in a "compare two fields" question could drop out | Fields named in the question become the focus, and their overview is always sent |

| App version | Main set (41): recall | MRR | Held-out (10): recall | MRR |
|---|---|---|---|---|
| 1. Original: local MiniLM embeddings + field fill | 87% | 0.80 | 84% | 0.79 |
| 2. Structural fixes + keyword blend, still MiniLM | 97% | 0.92 | 97% | 0.82 |
| **3. Now: Gemini embeddings + structural fixes** | **100%** | **1.00** | **100%** | **1.00** |

*Recall: share of the right records sent, out of min(records sent, records relevant).
MRR: how high the first right one ranks (1.0 = first). The app sends 8 records,
or a field's whole list (up to 16) for comparisons: 8.5 on average.*

Baselines on the main set, all with Gemini embeddings where used:

| System | Recall | MRR |
|---|---|---|
| Embeddings only | 97% | 1.00 |
| Embeddings + the original field fill | 96% | 1.00 |
| Keyword (BM25) only | 82% | 0.80 |
| Hybrid (embeddings + BM25) | 92% | 0.99 |
| Rule filter (field, country and university names) | 78% | 0.67 |
| **App now** | **100%** | **1.00** |

**What helped and what didn't:**
- **Better embeddings mattered most.** Switching from the local model to Gemini embeddings took plain embedding search from 84% to 97%, and fixed paraphrases ("robots and smart devices") that the local model got wrong.
- **The structural fixes close the rest.** A whole field for comparisons, respecting the country, and spotting named fields and universities take 97% to 100%. Comparison questions go from 95% to 100%.
- **Keyword search stopped helping.** With the local model, blending in BM25 rescued exact names. With Gemini embeddings, the blend lowered recall (92% vs 97%), so it's switched off. That was decided on the main set; the held-out set agreed.

**Caveats:**
- **Small sets:** 41 + 10 questions, written by the developer, not real student questions. 100% here means these questions work, not that every question will.
- **Held-out set no longer blind:** it had been seen before the keyword weight was set to 0.
- **Retrieval only:** these numbers say nothing about the answer's wording.

**Not yet measured:** whether answers stay faithful to the records they cite (needs the Gemini API), and the cost and latency of whole answers.

```powershell
python scripts/eval_retrieval.py --write                                              # main set -> docs/eval/retrieval.md (uses the Gemini key)
python scripts/eval_retrieval.py --questions tests/eval/holdout.json --name holdout --write   # held-out -> docs/eval/holdout.md
```

## What could break at scale

Pathfinder is built for a small dataset and a handful of users. These are the
points that would fail first as usage or data grows, roughly in order of
likelihood.

**Users and traffic**

1. **One Gemini key for everyone.** All students share one key's rate limit. A classroom using Ask at once would hit "quota used up" errors, and there are no per-user limits.
2. **One process holds every session.** Every click re-runs the page script on the server, and each session's chat and quiz answers live in that process's memory.
   - CPU becomes the limit as users grow.
   - A restart wipes every session.
   - Several servers would need a load balancer with sticky sessions.
3. **Embedding quota.** Each question needs a Gemini embedding call, and the free tier caps them per minute (building the index uses most of a minute's allowance).
4. **Streaming answers hold a worker per question.** Long answers at medium thinking keep the server busy for several seconds each.

**Data and search**

5. **Local files don't share across servers.** SQLite and ChromaDB live on one machine's disk. With several servers, each builds its own copy, and the copies can drift apart.
6. **Retrieval assumes a tiny dataset.** Sending 8 of 74 records, or a whole field's list for comparisons (up to 16), works now.
   - With hundreds of programmes per field, comparisons would need real filters (fee, deadline) before ranking, instead of sending the whole field.
   - The field, country and university word lists in `core/agent.py` are hand-written and need updating when data is added.
   - Records are embedded whole, with no chunking.
7. **Search needs the Gemini API.** Without a key or internet, the advisor is off; the rest of the app works.
8. **The data goes stale.** Fees, deadlines and pay change every year and are updated by hand. `python -m core.india` flags stale India figures; the rest has no automatic reminder.

**Answer quality and safety**

9. **Citations are only as good as the model's `[n]` markers.** A wrong or missing number isn't detected.
10. **Prompt injection.** Students type free text into the prompt. The system prompt asks the model to stay on the data, but nothing enforces it.
11. **Model churn.** Google retires model IDs. When `MODEL` stops working, the app says so, but someone has to update it.
12. **Privacy.** On the free tier, student questions and quiz answers (including CGPA) may be used by Google. That isn't acceptable for real students without a paid key and a privacy notice.

**Maintenance**

13. **The styling depends on Streamlit's internals.** The CSS targets Streamlit's `data-testid` attributes, which change between versions. Pin the version and check the Design System page in light and dark mode after every upgrade; `python scripts/take_screenshots.py --dark` makes that quick.
14. **Checks run by hand, not on every push.** `scripts/check_e2e.py` (every feature, in a browser) and the retrieval evaluation are in the repo, but nothing runs them automatically. Running them in CI on each push would catch regressions before Render deploys.

## Author

© 2026 Atul Krishna R. All rights reserved. Built by Atul Krishna R.
