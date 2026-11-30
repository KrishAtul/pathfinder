"""Pathfinder RAG chat agent: retrieve from ChromaDB, answer with an LLM, cite sources.

How a question is answered
--------------------------
1. **Index.** Every field, programme and career path in the SQLite database
   becomes one text document in a ChromaDB collection (``data/chroma``),
   embedded with Chroma's default local model (all-MiniLM-L6-v2, downloaded
   once on first use). The index rebuilds itself whenever the data changes.
2. **Retrieve.** Documents are ranked by hybrid search: the embedding ranking
   (question plus the student's interests) merged with a keyword (BM25) ranking,
   which catches exact names like "KTH". The top ``TOP_K`` (8) are picked, then
   programmes and career paths from the field being asked about that just missed
   the cut are swapped in for unrelated ones, keeping to the country if one is
   named. A question that compares programmes ("cheapest", "earliest deadline")
   gets that field's programmes instead, up to ``MAX_COMPARE_K``, so the
   comparison sees the whole set. Measured in docs/eval/retrieval.md.
3. **Answer.** The documents are numbered [1]..[k] in the prompt, next to the
   student's profile and the question. The model (with ``THINKING_LEVEL``
   reasoning) answers only from those documents, compares job and higher
   studies when relevant, gives a recommendation with reasons, and cites
   documents by number. The numbers are mapped back and shown as sources.

LLM provider
------------
All provider-specific code is in :func:`stream_llm` (currently Google Gemini,
via the official ``google-genai`` SDK, model ``MODEL``). To switch providers,
rewrite that one function; retrieval, prompting and citations stay the same.

Configuration
-------------
Put ``GEMINI_API_KEY=...`` in a ``.env`` file in the project root (see
``.env.example``). The key is read from the environment; it is never logged.

Usage
-----
    from core import agent

    profile = agent.Profile(interests=["AI/Machine Learning"], cgpa=8.1, goal="Study further (master's)")
    stream = agent.ask("Which AI master's could I apply to?", history=[], profile=profile)
    for chunk in stream:          # text as it arrives
        print(chunk, end="")
    stream.answer.sources         # what was cited
"""

from __future__ import annotations

import hashlib
import os
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import chromadb
import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types

from core import data, india, programmes
from core.search import BM25, rrf
from core.queries import format_lpa_range, format_tuition, job_zone_label, trend_label

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")  # makes GEMINI_API_KEY available; does not override a real env var

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

MODEL = "gemini-3.5-flash-lite"  # stable, fast, on the Gemini API free tier (checked 2026-11-30)
# How much the model reasons before answering. For gemini-3.5-flash-lite the
# docs list "minimal" (its default), "low", "medium" and "high". Other models
# support different levels (e.g. Gemini 4 adds "xhigh" and drops "minimal").
THINKING_LEVEL = "medium"
API_KEY_ENV = "GEMINI_API_KEY"
MAX_OUTPUT_TOKENS = 8192  # includes thinking tokens, so leave room above the answer itself
TOP_K = 8                 # documents sent per question
FOCUS_FROM_TOP = 3        # the top results whose fields count as "the field being asked about"
MAX_COMPARE_K = 16        # documents sent when a question compares programmes (a whole field's list)
HISTORY_TURNS = 6         # earlier question/answer pairs sent for context
COLLECTION = "pathfinder"

SYSTEM_PROMPT = """You are Pathfinder, an advisor that helps students in India choose between starting a job and continuing to higher studies.

Each question arrives with numbered search results from Pathfinder's database (career fields, master's programmes, career paths) and the student's profile.

How to answer:
- Work only from the search results. Reason from them: compare figures, check the student's CGPA against stated eligibility, and work out what follows for this student. Don't fill gaps from general knowledge. If the results don't cover what was asked, say that Pathfinder doesn't have that information yet and suggest what to look up.
- Earlier turns tell you what the student means; facts must come from the current search results.
- Cite every fact with the number of the result it came from, in square brackets right after the sentence or bullet, like [2] or [1][3]. Use only numbers from the current results, and don't add a reference list at the end.
- Some results are unverified estimates. When a point depends on one, say it's an estimate. Give fees in the currency and period stated, with the year they apply to; don't convert currencies.
- Don't invent eligibility rules or cut-offs, and don't treat a CGPA as a guarantee of admission.

When the student is choosing (job or higher studies, between programmes, between fields), structure the answer as:
**Recommendation:** one or two sentences with a clear choice for this student. If the results genuinely don't support a choice, say what would decide it.
**Why:** two to four bullets linking the student's profile (goal, interests, CGPA) to the evidence.
**Job vs higher studies:** when both routes are relevant, a short side-by-side on the same points for each: time to senior level, pay, upfront cost, entry requirements. Skip points the results don't cover.
**Next step:** one concrete thing to do now.

For a factual question (a fee, a deadline, a skill list), answer it directly in a few lines instead, without a recommendation.

Write plainly for a student, not an expert, and keep the whole answer under about 250 words."""


class AgentError(RuntimeError):
    """A problem the chat page should show to the student in plain words."""


_NO_KEY_MESSAGE = (f"No Gemini API key found. Copy .env.example to .env, add your key after "
                   f"{API_KEY_ENV}=, then restart the app.")


# ---------------------------------------------------------------------------
# Student profile
# ---------------------------------------------------------------------------

GOALS = ["Start working soon", "Study further (master's)", "Not sure yet"]


@dataclass
class Profile:
    """Answers from the profile quiz. Every field is optional."""

    interests: list[str] = field(default_factory=list)  # field names, e.g. "Cybersecurity"
    cgpa: float | None = None                            # on a 10-point scale
    goal: str | None = None                              # one of GOALS

    def is_empty(self) -> bool:
        return not (self.interests or self.cgpa is not None or self.goal)

    def to_prompt(self) -> str:
        """The profile as plain lines for the model."""
        if self.is_empty():
            return "Student profile: not provided."
        lines = ["Student profile:"]
        if self.interests:
            lines.append(f"- Interested in: {', '.join(self.interests)}")
        if self.cgpa is not None:
            lines.append(f"- CGPA: {self.cgpa:.1f} out of 10")
        if self.goal:
            lines.append(f"- Goal: {self.goal}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Documents (what gets embedded and retrieved)
# ---------------------------------------------------------------------------

@dataclass
class Doc:
    """One retrievable record: a field, a programme, or a career path."""

    id: str             # e.g. "program:cmu-msml"
    title: str          # shown in the source list
    source: str         # URL, or pathfinder://... for internal estimates
    source_name: str
    verified: bool
    lines: list[str]    # one fact per line
    field_slug: str = ""           # the record's main field
    fields: tuple[str, ...] = ()   # every field it belongs to (a programme can have several)
    country: str = ""              # programmes only
    university: str = ""           # programmes only: "<id> <name>", for spotting a named university
    distance: float | None = None  # set by retrieve(); embedding distance, lower is closer

    @property
    def kind(self) -> str:
        return self.id.split(":", 1)[0]  # "field", "program" or "path"

    @property
    def text(self) -> str:
        return "\n".join(self.lines)

    def to_prompt(self, number: int) -> str:
        """As a numbered search result for the prompt."""
        return f"[{number}] {self.title}\n{self.text}"


def _known_text(value, fmt) -> str:
    """fmt(value), or 'not confirmed' when the value is missing (None or NaN)."""
    if value is None or value != value:
        return "not confirmed"
    return fmt(value)


def _source_line(name: str, verified: int) -> str:
    status = "verified against the publisher" if verified else "unverified: some figures are estimates or missing"
    return f"Source: {name} ({status})."


def build_documents() -> list[Doc]:
    """Turn every field, programme and career path in SQLite into a Doc."""
    docs: list[Doc] = []

    fields = data.load_fields()
    india_doc = india.load(field_slugs=set(fields["slug"]))
    for f in fields.to_dict("records"):
        rec = india.for_field(india_doc, f["slug"]) or {"pay": {"min": None}, "outlook": {"level": None}}
        pay, out = rec["pay"], rec["outlook"]
        trend, zone = trend_label(f["demand_trend"]), job_zone_label(f["difficulty"])
        docs.append(Doc(
            id=f"field:{f['slug']}", title=f"Field: {f['name']}",
            source=f.get("source_url") or f"pathfinder://fields/{f['slug']}",
            source_name=f["source_name"], verified=bool(f["source_verified"]), field_slug=f["slug"],
            fields=(f["slug"],),
            lines=[
                f"Field: {f['name']}.",
                f"Summary: {f['summary']}",
                f"Technologies used on the job: {', '.join(f['key_skills'])}.",
                (f"Fresher pay in India ({pay['role']}, {pay['experience']}): "
                 f"{format_lpa_range(pay['min'], pay['max'])} (lakh rupees per year), "
                 f"{pay['source_name']}, {pay['year']}." if pay["min"] is not None else
                 "Fresher pay in India: not verified (no published source in Pathfinder's data yet)."),
                (f"Job outlook in India: {out['level'].lower()}. {out['reason']} "
                 f"({out['source_name']}, {out['period']}"
                 f"{'; secondary report' if out['source_kind'] == 'secondary' else ''})." if out["level"] else
                 "Job outlook in India: not verified (no published source in Pathfinder's data yet)."),
                (f"Job outlook in the United States (O*NET): {trend.lower()}." if trend else
                 "Job outlook in the United States: not in Pathfinder's data."),
                (f"Preparation needed: {zone.lower()} (O*NET Job Zone {int(f['difficulty'])} of 5)." if zone else
                 "Preparation needed: not in Pathfinder's data."),
                f"Learning roadmap: {f['roadmap_url'] or 'none listed'}.",
                _source_line(f["source_name"], f["source_verified"]),
            ],
        ))

    field_names = dict(zip(fields["slug"], fields["name"]))
    for u in programmes.load(field_slugs=set(field_names))["universities"]:
        for p in u["programmes"]:
            t, e = p["tuition"], p["eligibility"]
            unknown = "not confirmed (check the official page)"
            deadlines = "; ".join(
                f"{i['intake']}: {i['deadline'] or unknown}" for i in p["intakes"]) or unknown
            english = ", ".join(x for x in (f"IELTS {e['ielts']:g}" if e["ielts"] else "", e["toefl"] or "") if x)
            lines = [
                f"Programme: {p['name']} at {u['name']}, {u['city'] or 'city not stated'}, {u['country']}.",
                f"Fields: {', '.join(field_names[f] for f in p['fields'])}. Degree: {p['degree']}.",
                f"Duration: {p['duration'] or unknown}. Language: {p['language'] or unknown}.",
                f"Tuition: {format_tuition(t) or unknown}"
                + (f" ({t['applies_to']})" if t["applies_to"] else "") + "."
                + (f" Note: {t['notes']}" if t["notes"] else ""),
                f"Intakes and deadlines: {deadlines}.",
                f"Eligibility: degree: {e['degree'] or unknown}; minimum grade: {e['min_grade'] or unknown}; "
                f"English test: {english or unknown}; entrance exam: {e['entrance_exam'] or 'none stated'}."
                + (f" Note: {e['notes']}" if e["notes"] else ""),
                f"Official page: {p['programme_url']} (last checked {p['last_checked']}).",
                f"Source: {u['name']} official website ("
                + ("key facts confirmed" if programmes.is_verified(p)
                   else f"unverified: {', '.join(programmes.missing_facts(p))} not confirmed") + ").",
            ]
            docs.append(Doc(
                id=f"program:{p['id']}", title=f"{p['name']}, {u['name']}",
                source=p["programme_url"], source_name=f"{u['name']} (official site)",
                verified=programmes.is_verified(p), lines=lines, field_slug=p["fields"][0],
                fields=tuple(p["fields"]), country=u["country"], university=f"{u['id']} {u['name']}",
            ))

    for c in data.load_career_paths().to_dict("records"):
        route = "Start working (job)" if c["path_type"] == "job" else "Higher studies first"
        docs.append(Doc(
            id=f"path:{c['slug']}", title=f"Career path: {c['title']}",
            source=c.get("source_url") or f"pathfinder://paths/{c['slug']}",
            source_name=c["source_name"], verified=bool(c["source_verified"]), field_slug=c["field_slug"],
            fields=(c["field_slug"],),
            lines=[
                f"Career path: {c['title']} ({c['field_name']}). Route: {route}.",
                f"Summary: {c['summary']}",
                f"Entry requirements: {c['entry_requirements']}",
                f"Typical progression: {' then '.join(c['stages'])}.",
                f"Typical years to senior level: {_known_text(c['years_to_senior'], lambda v: f'{v:g}')}.",
                f"Pay range in India: {_known_text(c['salary_min_lpa'], lambda _: format_lpa_range(c['salary_min_lpa'], c['salary_max_lpa']) + ' (lakh rupees per year)')}.",
                _source_line(c["source_name"], c["source_verified"]),
            ],
        ))
    return docs


# ---------------------------------------------------------------------------
# Vector index (ChromaDB)
# ---------------------------------------------------------------------------

def _content_hash(docs: list[Doc]) -> str:
    h = hashlib.sha256()
    for d in sorted(docs, key=lambda d: d.id):
        h.update(d.id.encode())
        h.update(d.text.encode())
        h.update(d.source.encode())
    return h.hexdigest()[:16]


def get_index(chroma_dir: Path | str = data.CHROMA_DIR) -> tuple[chromadb.Collection, dict[str, Doc]]:
    """Open the Chroma collection, (re)building it if the data has changed.

    Returns the collection and a lookup of every Doc by id. Rebuilding is
    cheap here (a few dozen records) and happens only when the content hash
    stored on the collection differs from the current data.
    """
    data.ensure_database()
    docs = build_documents()
    digest = _content_hash(docs)
    client = chromadb.PersistentClient(path=str(chroma_dir))
    try:
        coll = client.get_collection(COLLECTION)
        if (coll.metadata or {}).get("content_hash") != digest:
            client.delete_collection(COLLECTION)
            raise LookupError
    except Exception:  # missing or stale: build it fresh
        coll = client.create_collection(COLLECTION, metadata={"content_hash": digest})
        coll.add(
            ids=[d.id for d in docs],
            documents=[d.text for d in docs],
            metadatas=[{"title": d.title, "source": d.source, "verified": d.verified} for d in docs],
        )
    return coll, {d.id: d for d in docs}


# Words that name a country in a question (programmes are in these four countries).
COUNTRY_WORDS = {
    "India": ("india", "indian", "iit", "iits", "iiit", "iiits"),
    "Germany": ("germany", "german"),
    "Ireland": ("ireland", "irish", "dublin"),
    "Sweden": ("sweden", "swedish"),
}
# Words that name a field. A named field becomes the focus and its overview is always sent.
FIELD_WORDS = {
    "ai-ml": ("ai", "artificial intelligence", "machine learning", "ml"),
    "data-science": ("data science", "data scientist", "data scientists", "data analyst", "analytics"),
    "cybersecurity": ("cybersecurity", "cyber security", "cyber"),
    "cloud-devops": ("cloud", "devops"),
    "iot-embedded": ("iot", "embedded", "internet of things"),
    "software-engineering": ("software engineering", "software engineer", "software engineers", "software"),
}
# Words in university names that don't identify one university.
_GENERIC_UNI_WORDS = {"university", "universit", "universitat", "of", "technology", "institute", "technical",
                      "technische", "college", "the", "royal", "indian", "international", "information",
                      "city", "iit", "iiit", "tu"}
# Keyword matches count for half as much as embedding similarity when the two rankings
# are merged: enough to lift exact names, without drowning out meaning in paraphrases.
KEYWORD_WEIGHT = 0.5
# A question compares programmes when it has a comparison word and a programme word.
_COMPARE = re.compile(r"\b(cheapest|cheaper|lowest|most affordable|earliest|soonest|shortest|longest|"
                      r"compare|comparing|comparison|versus|vs|accept|accepts)\b", re.I)
_PROGRAMME = re.compile(r"\b(master|masters|master's|programmes?|programs?|msc|m\.?tech|mtech|degrees?|"
                        r"courses?|universit(y|ies)|tuition|fees?|deadlines?|ielts|toefl)\b", re.I)
_BM25_CACHE: dict[str, BM25] = {}


def countries_in(question: str) -> set[str]:
    """Countries a question names, e.g. 'M.Tech at the IITs' -> {'India'}."""
    words = set(re.findall(r"[a-z]+", question.lower()))
    return {c for c, names in COUNTRY_WORDS.items() if words & set(names)}


def _phrase_in(phrase: str, text: str) -> bool:
    return re.search(r"\b" + re.escape(phrase) + r"\b", text) is not None


def fields_in(question: str) -> set[str]:
    """Fields a question names, e.g. 'cybersecurity compared with cloud' -> {cybersecurity, cloud-devops}."""
    q = question.lower()
    return {f for f, phrases in FIELD_WORDS.items() if any(_phrase_in(p, q) for p in phrases)}


def universities_in(question: str, lookup: dict[str, Doc]) -> set[str]:
    """Universities a question names, by distinctive words in their id or name ('KTH', 'Galway')."""
    country_words = {w for names in COUNTRY_WORDS.values() for w in names}
    words = set(re.findall(r"[a-z]+", question.lower()))
    named = set()
    for uni in {d.university for d in lookup.values() if d.university}:
        distinctive = set(re.findall(r"[a-z]+", uni.lower())) - _GENERIC_UNI_WORDS - country_words
        if words & {w for w in distinctive if len(w) >= 3}:
            named.add(uni)
    return named


def compares_programmes(question: str) -> bool:
    """True for 'Which cybersecurity master's is cheapest?', not for comparing two fields."""
    return bool(_COMPARE.search(question) and _PROGRAMME.search(question))


def _bm25(lookup: dict[str, Doc]) -> BM25:
    key = _content_hash(list(lookup.values()))
    if key not in _BM25_CACHE:
        docs = list(lookup.values())
        _BM25_CACHE.clear()
        _BM25_CACHE[key] = BM25([d.id for d in docs], [d.title + "\n" + d.text for d in docs])
    return _BM25_CACHE[key]


def retrieve(
    question: str,
    profile: Profile | None = None,
    k: int = TOP_K,
    index: tuple[chromadb.Collection, dict[str, Doc]] | None = None,
) -> list[Doc]:
    """The documents most useful for the question, best first (usually k; more for comparisons).

    1. Rank every document by hybrid search: the embedding ranking (question plus
       the student's interests) fused with a BM25 keyword ranking weighted
       ``KEYWORD_WEIGHT``.
    2. The fields being asked about are the fields the question names, or else
       the fields of the top ``FOCUS_FROM_TOP`` results. Countries named in the
       question narrow programmes; a named university's programmes all count.
    3. If the question compares programmes, return the focus fields' programmes
       (in the named countries, if any), up to ``MAX_COMPARE_K``.
    4. Otherwise take the top k, make sure each named field's overview is in,
       then swap on-topic programmes and career paths that missed the cut in for
       the lowest-ranked off-topic documents.
    """
    coll, lookup = index or get_index()
    query = question
    if profile and profile.interests:
        query += "\nInterested in: " + ", ".join(profile.interests)
    res = coll.query(query_texts=[query], n_results=coll.count())
    distance = {doc_id: float(d) for doc_id, d in zip(res["ids"][0], res["distances"][0])}
    order = rrf([i for i in res["ids"][0] if i in lookup], _bm25(lookup).rank(query),
                weights=(1.0, KEYWORD_WEIGHT))
    ranked = [Doc(**{**lookup[i].__dict__, "distance": distance.get(i)}) for i in order if i in lookup]

    named_fields = fields_in(question)
    focus = named_fields or {d.field_slug for d in ranked[:FOCUS_FROM_TOP]}
    places = countries_in(question)
    unis = universities_in(question, lookup)

    def on_topic(d: Doc) -> bool:
        if d.kind == "program" and d.university in unis:
            return True
        if not set(d.fields or (d.field_slug,)) & focus:
            return False
        return not (places and d.kind == "program" and d.country not in places)

    if compares_programmes(question):
        progs = [d for d in ranked if d.kind == "program" and on_topic(d)]
        if len(progs) >= 2:
            return progs[:MAX_COMPARE_K]

    picked, rest = ranked[:k], ranked[k:]

    def swap_in(d: Doc, allow_on_topic: bool) -> bool:
        """Replace the lowest-ranked off-topic pick (or, if allowed, the lowest non-overview pick)."""
        for i in range(len(picked) - 1, -1, -1):
            if not on_topic(picked[i]):
                picked[i] = d
                return True
        if allow_on_topic:
            for i in range(len(picked) - 1, -1, -1):
                if picked[i].kind != "field":
                    picked[i] = d
                    return True
        return False

    # 1. A field the question names always gets its overview.
    for d in rest:
        if d.kind == "field" and d.field_slug in named_fields:
            swap_in(d, allow_on_topic=True)
    # 2. On-topic programmes and career paths that just missed the cut replace off-topic picks.
    for d in rest:  # in rank order
        if d in picked or d.kind == "field" or not on_topic(d):
            continue
        if not swap_in(d, allow_on_topic=False):
            break  # every slot is already on topic
    position = {doc_id: i for i, doc_id in enumerate(d.id for d in ranked)}
    return sorted(picked, key=lambda d: position[d.id])


# ---------------------------------------------------------------------------
# LLM call: the only provider-specific code
# ---------------------------------------------------------------------------

def has_api_key() -> bool:
    """True if the LLM API key is set (in the environment or .env)."""
    return bool(os.environ.get(API_KEY_ENV))


@lru_cache(maxsize=1)
def _gemini_client(api_key: str) -> genai.Client:
    return genai.Client(api_key=api_key)


def stream_llm(system: str, turns: list[dict]) -> Iterator[str]:
    """Stream a reply from the LLM, as text chunks.

    ``turns`` is the conversation as plain text,
    ``[{"role": "user" | "assistant", "content": str}, ...]``, ending with
    the user's turn. Failures are raised as :class:`AgentError` with a
    message fit to show the student.

    This is the only function that knows which provider is used (Google
    Gemini). To switch providers, reimplement it with the same contract.
    """
    api_key = os.environ.get(API_KEY_ENV)
    if not api_key:
        raise AgentError(_NO_KEY_MESSAGE)
    contents = [
        genai_types.Content(
            role="model" if t["role"] == "assistant" else "user",
            parts=[genai_types.Part.from_text(text=t["content"])],
        )
        for t in turns
    ]
    config = genai_types.GenerateContentConfig(
        system_instruction=system,
        max_output_tokens=MAX_OUTPUT_TOKENS,
        thinking_config=genai_types.ThinkingConfig(thinking_level=THINKING_LEVEL),
    )
    try:
        for chunk in _gemini_client(api_key).models.generate_content_stream(
            model=MODEL, contents=contents, config=config,
        ):
            if chunk.text:
                yield chunk.text
    except genai_errors.ClientError as e:
        if e.code in (401, 403) or "api key" in str(e.message or "").lower():
            raise AgentError(f"The Gemini API key was rejected. Check {API_KEY_ENV} in your .env file.") from None
        if e.code == 429:
            raise AgentError("The free Gemini quota is used up for now. Wait a minute and try again.") from None
        if e.code == 400 and "thinking" in str(e.message or "").lower():
            raise AgentError(f"{MODEL} doesn't accept THINKING_LEVEL = {THINKING_LEVEL!r}. "
                             "Change THINKING_LEVEL in core/agent.py.") from None
        if e.code == 404:
            raise AgentError(f"The model {MODEL} wasn't found. It may have been retired; update MODEL in core/agent.py.") from None
        raise AgentError(f"The Gemini API rejected the request ({e.code}). Try rephrasing the question.") from None
    except genai_errors.ServerError as e:
        raise AgentError(f"The Gemini API is having trouble ({e.code}). Try again shortly.") from None
    except genai_errors.APIError:
        raise AgentError("Something went wrong talking to the Gemini API. Try again shortly.") from None
    except httpx.TransportError:
        raise AgentError("Couldn't reach the Gemini API. Check your internet connection.") from None


# ---------------------------------------------------------------------------
# Answering
# ---------------------------------------------------------------------------

@dataclass
class Source:
    """A document the model cited in its answer."""

    number: int         # the [n] used in the answer text
    title: str
    source: str
    source_name: str
    verified: bool

    @property
    def url(self) -> str | None:
        return self.source if self.source.startswith(("http://", "https://")) else None


@dataclass
class Answer:
    text: str = ""
    sources: list[Source] = field(default_factory=list)   # cited, in number order
    retrieved: list[Doc] = field(default_factory=list)    # everything that was sent


_CITATION = re.compile(r"\[(\d+(?:\s*[,;]\s*\d+)*)\]")


def collect_sources(text: str, docs: list[Doc]) -> list[Source]:
    """Map the [n] markers in an answer back to the numbered documents.

    Numbers outside 1..len(docs) are ignored (the model invented them).
    """
    cited: set[int] = set()
    for group in _CITATION.findall(text):
        cited.update(int(n) for n in re.split(r"[,;]", group))
    return [
        Source(n, d.title, d.source, d.source_name, d.verified)
        for n, d in enumerate(docs, start=1) if n in cited
    ]


def build_turns(question: str, history: list[dict], profile: Profile, docs: list[Doc]) -> list[dict]:
    """Earlier turns as plain text, then this turn: numbered results, profile, question.

    Citation markers are stripped from earlier answers, because their
    numbers referred to that turn's search results, not this one's.
    """
    turns = [
        {"role": m["role"],
         "content": re.sub(r"[ \t]*" + _CITATION.pattern, "", m["content"]) if m["role"] == "assistant" else m["content"]}
        for m in history[-2 * HISTORY_TURNS:]
    ]
    results = "\n\n".join(d.to_prompt(n) for n, d in enumerate(docs, start=1)) or "(no results)"
    turns.append({
        "role": "user",
        "content": f"Search results:\n\n{results}\n\n{profile.to_prompt()}\n\nQuestion: {question}",
    })
    return turns


class AnswerStream:
    """Iterate for text chunks as the model writes; read ``.answer`` afterwards.

    Works directly with ``st.write_stream``. Failures are raised as
    :class:`AgentError` with a message fit to show the student.
    """

    def __init__(self, question: str, history: list[dict], profile: Profile, docs: list[Doc]):
        self.answer = Answer(retrieved=docs)
        self._turns = build_turns(question, history, profile, docs)
        self._docs = docs

    def __iter__(self) -> Iterator[str]:
        for text in stream_llm(SYSTEM_PROMPT, self._turns):
            self.answer.text += text
            yield text
        if not self.answer.text.strip():  # e.g. the provider blocked the reply
            msg = "I couldn't answer that one. Try asking about fields, programmes or career paths."
            self.answer.text = msg
            yield msg
        self.answer.sources = collect_sources(self.answer.text, self._docs)


def ask(
    question: str,
    history: list[dict],
    profile: Profile | None = None,
    index: tuple[chromadb.Collection, dict[str, Doc]] | None = None,
) -> AnswerStream:
    """Retrieve documents for the question and return a stream of the answer.

    ``history`` is earlier turns as ``{"role": "user"|"assistant", "content": str}``.
    """
    profile = profile or Profile()
    if not question.strip():
        raise AgentError("Type a question first.")
    docs = retrieve(question, profile, index=index)
    return AnswerStream(question.strip(), history, profile, docs)
