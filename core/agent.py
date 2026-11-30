"""Pathfinder RAG chat agent: retrieve from ChromaDB, answer with Claude, cite sources.

How a question is answered
--------------------------
1. **Index.** Every field, programme and career path in the SQLite database
   becomes one text document in a ChromaDB collection (``data/chroma``),
   embedded with Chroma's default local model (all-MiniLM-L6-v2, downloaded
   once on first use). The index rebuilds itself whenever the data changes.
2. **Retrieve.** The question, plus the student's interests, is embedded and
   the ``TOP_K`` closest documents are fetched.
3. **Answer.** The documents go to Claude as ``search_result`` blocks with
   citations enabled, next to the student's profile and the question. The
   system prompt tells Claude to answer only from those results. Claude's
   citations point back at specific lines of specific records, which the UI
   shows as sources under each answer.

Configuration
-------------
Put ``ANTHROPIC_API_KEY=...`` in a ``.env`` file in the project root (see
``.env.example``). The key is read from the environment; it is never logged.

Usage
-----
    from core import agent

    profile = agent.Profile(interests=["AI / Machine Learning"], cgpa=8.1, goal="Study further")
    stream = agent.ask("Which AI master's could I apply to?", history=[], profile=profile)
    for chunk in stream:          # text as it arrives
        print(chunk, end="")
    stream.answer.sources         # what was cited
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import anthropic
import chromadb
from dotenv import load_dotenv

from core import data
from core.queries import format_duration, format_fee, format_lpa_range

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")  # makes ANTHROPIC_API_KEY available; does not override a real env var

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

MODEL = "claude-opus-5-5"
EFFORT = "low"            # chat over a handful of records: low effort keeps replies quick
MAX_TOKENS = 16000
TOP_K = 5                 # documents retrieved per question
HISTORY_TURNS = 6         # earlier question/answer pairs sent for context
COLLECTION = "pathfinder"

SYSTEM_PROMPT = """You are Pathfinder, an advisor that helps students in India choose between starting a job and continuing to higher studies.

Each question arrives with search results from Pathfinder's database (career fields, master's programmes, career paths) and the student's profile.

Answer only from those search results. If they don't contain what the student asks for, say that Pathfinder doesn't have that information yet and suggest what they could look up, rather than answering from general knowledge. Earlier turns are context for what the student means; facts must come from the current search results.

Some records are marked as unverified estimates. When an answer relies on one, say that the figure is an estimate. Give fees in the currency and period the record states, with the year the fee applies to; don't convert currencies.

Use the profile to make the answer personal: relate the student's CGPA to stated eligibility, weigh options against their goal, and favour their interests. Don't invent eligibility rules or cut-offs that the records don't state, and don't treat a CGPA as a guarantee of admission.

Keep answers short and plain: lead with the direct answer, then at most a few bullet points. Write for a student, not an expert."""


class AgentError(RuntimeError):
    """A problem the chat page should show to the student in plain words."""


_NO_KEY_MESSAGE = ("No Claude API key found. Copy .env.example to .env, add your key after "
                   "ANTHROPIC_API_KEY=, then restart the app.")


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
    title: str          # shown in citations
    source: str         # URL, or pathfinder://... for internal estimates
    source_name: str
    verified: bool
    lines: list[str]    # one fact per line: each becomes a citable block
    distance: float | None = None  # set by retrieve(); lower is closer

    @property
    def text(self) -> str:
        return "\n".join(self.lines)

    def to_search_result(self) -> dict:
        """As a Claude ``search_result`` content block, citations on."""
        return {
            "type": "search_result",
            "source": self.source,
            "title": self.title,
            "content": [{"type": "text", "text": line} for line in self.lines],
            "citations": {"enabled": True},
        }


def _source_line(name: str, verified: int) -> str:
    status = "verified against the publisher" if verified else "unverified estimate"
    return f"Source: {name} ({status})."


def build_documents() -> list[Doc]:
    """Turn every field, programme and career path in SQLite into a Doc."""
    docs: list[Doc] = []

    for f in data.load_fields().to_dict("records"):
        docs.append(Doc(
            id=f"field:{f['slug']}", title=f"Field: {f['name']}",
            source=f.get("source_url") or f"pathfinder://fields/{f['slug']}",
            source_name=f["source_name"], verified=bool(f["source_verified"]),
            lines=[
                f"Field: {f['name']}.",
                f"Summary: {f['summary']}",
                f"Key skills: {', '.join(f['key_skills'])}.",
                f"Early-career pay in India: {format_lpa_range(f['salary_min_lpa'], f['salary_max_lpa'])} (lakh rupees per year).",
                f"Hiring demand trend: {f['demand_trend']}.",
                f"Difficulty of getting a first job: {f['difficulty']} out of 5.",
                _source_line(f["source_name"], f["source_verified"]),
            ],
        ))

    for p in data.load_programs().to_dict("records"):
        lines = [
            f"Programme: {p['program']} at {p['university']}, {p['country']}.",
            f"Field: {p['field_name']}. Degree: {p['degree']}.",
            f"Tuition: {format_fee(p['fee_amount'], p['fee_currency'], p['fee_period'])} "
            f"({p['fee_currency']}, for {p['fee_year']}).",
            f"Eligibility: {p['eligibility']}",
            f"Application deadline: {p['deadline_typical']}.",
        ]
        duration = format_duration(p["duration_months"])
        if duration != "—":
            lines.append(f"Duration: {duration}.")
        if p["intake"]:
            lines.append(f"Intake: {p['intake']}.")
        lines.append(_source_line(p["source_name"], p["source_verified"]))
        docs.append(Doc(
            id=f"program:{p['slug']}", title=f"{p['program']}, {p['university']}",
            source=p.get("source_url") or f"pathfinder://programs/{p['slug']}",
            source_name=p["source_name"], verified=bool(p["source_verified"]), lines=lines,
        ))

    for c in data.load_career_paths().to_dict("records"):
        route = "Start working (job)" if c["path_type"] == "job" else "Higher studies first"
        docs.append(Doc(
            id=f"path:{c['slug']}", title=f"Career path: {c['title']}",
            source=c.get("source_url") or f"pathfinder://paths/{c['slug']}",
            source_name=c["source_name"], verified=bool(c["source_verified"]),
            lines=[
                f"Career path: {c['title']} ({c['field_name']}). Route: {route}.",
                f"Summary: {c['summary']}",
                f"Entry requirements: {c['entry_requirements']}",
                f"Typical progression: {' then '.join(c['stages'])}.",
                f"Typical years to senior level: {c['years_to_senior']}.",
                f"Pay range in India: {format_lpa_range(c['salary_min_lpa'], c['salary_max_lpa'])} (lakh rupees per year).",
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


def retrieve(
    question: str,
    profile: Profile | None = None,
    k: int = TOP_K,
    index: tuple[chromadb.Collection, dict[str, Doc]] | None = None,
) -> list[Doc]:
    """The k documents closest to the question (and the student's interests)."""
    coll, lookup = index or get_index()
    query = question
    if profile and profile.interests:
        query += "\nInterested in: " + ", ".join(profile.interests)
    res = coll.query(query_texts=[query], n_results=min(k, coll.count()))
    out = []
    for doc_id, dist in zip(res["ids"][0], res["distances"][0]):
        if doc_id in lookup:
            d = lookup[doc_id]
            out.append(Doc(**{**d.__dict__, "distance": float(dist)}))
    return out


# ---------------------------------------------------------------------------
# Answering (Claude)
# ---------------------------------------------------------------------------

@dataclass
class Source:
    """A document Claude actually cited in its answer."""

    title: str
    source: str
    source_name: str
    verified: bool
    quotes: list[str] = field(default_factory=list)  # the cited lines

    @property
    def url(self) -> str | None:
        return self.source if self.source.startswith(("http://", "https://")) else None


@dataclass
class Answer:
    text: str = ""
    sources: list[Source] = field(default_factory=list)   # cited, in first-cited order
    retrieved: list[Doc] = field(default_factory=list)    # everything that was sent
    refused: bool = False


def has_api_key() -> bool:
    """True if ANTHROPIC_API_KEY is set (in the environment or .env)."""
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


@lru_cache(maxsize=1)
def _client() -> anthropic.Anthropic:
    return anthropic.Anthropic()  # reads ANTHROPIC_API_KEY


def build_messages(question: str, history: list[dict], profile: Profile, docs: list[Doc]) -> list[dict]:
    """Earlier turns as plain text, then this turn: search results, profile, question.

    Search results appear only in the latest turn, so each citation's
    ``search_result_index`` is a position in ``docs``.
    """
    messages = [{"role": m["role"], "content": m["content"]} for m in history[-2 * HISTORY_TURNS:]]
    content: list[dict] = [d.to_search_result() for d in docs]
    content.append({"type": "text", "text": profile.to_prompt()})
    content.append({"type": "text", "text": f"Question: {question}"})
    messages.append({"role": "user", "content": content})
    return messages


def _collect_sources(final_message, docs: list[Doc]) -> list[Source]:
    by_index: dict[int, Source] = {}
    for block in final_message.content:
        if block.type != "text":
            continue
        for cit in getattr(block, "citations", None) or []:
            if getattr(cit, "type", None) != "search_result_location":
                continue
            i = cit.search_result_index
            if not 0 <= i < len(docs):
                continue
            d = docs[i]
            src = by_index.setdefault(i, Source(d.title, d.source, d.source_name, d.verified))
            quote = cit.cited_text.strip()
            if quote and quote not in src.quotes:
                src.quotes.append(quote)
    return list(by_index.values())


class AnswerStream:
    """Iterate for text chunks as Claude writes; read ``.answer`` afterwards.

    Works directly with ``st.write_stream``. API failures are raised as
    :class:`AgentError` with a message fit to show the student.
    """

    def __init__(self, question: str, history: list[dict], profile: Profile, docs: list[Doc]):
        self.answer = Answer(retrieved=docs)
        self._messages = build_messages(question, history, profile, docs)
        self._docs = docs

    def __iter__(self) -> Iterator[str]:
        try:
            with _client().beta.messages.stream(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                system=SYSTEM_PROMPT,
                messages=self._messages,
                output_config={"effort": EFFORT},
                # If a safety filter declines, the API retries on a fallback model.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            ) as stream:
                for text in stream.text_stream:
                    self.answer.text += text
                    yield text
                final = stream.get_final_message()
        except anthropic.AuthenticationError:
            raise AgentError("The API key was rejected. Check ANTHROPIC_API_KEY in your .env file.") from None
        except anthropic.PermissionDeniedError:
            raise AgentError("This API key isn't allowed to use the model. Check your Anthropic Console settings.") from None
        except anthropic.RateLimitError:
            raise AgentError("Too many requests right now. Wait a moment and try again.") from None
        except anthropic.APIConnectionError:
            raise AgentError("Couldn't reach the Claude API. Check your internet connection.") from None
        except anthropic.APIStatusError as e:
            raise AgentError(f"The Claude API returned an error ({e.status_code}). Try again shortly.") from None
        except anthropic.AnthropicError:
            raise AgentError("Something went wrong talking to the Claude API. Try again shortly.") from None
        except TypeError as e:
            # The SDK raises TypeError when it finds no API key or other credentials.
            if "authentication" not in str(e).lower():
                raise
            raise AgentError(_NO_KEY_MESSAGE) from None

        if final.stop_reason == "refusal":
            self.answer.refused = True
            if not self.answer.text:
                msg = "I can't help with that one. Try asking about fields, programmes or career paths."
                self.answer.text = msg
                yield msg
        self.answer.sources = _collect_sources(final, self._docs)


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
