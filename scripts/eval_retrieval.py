"""Evaluate the Ask advisor's retrieval against tests/eval/questions.json.

    python scripts/eval_retrieval.py            # print the results
    python scripts/eval_retrieval.py --write    # also write docs/eval/retrieval.md and .json

No Gemini key is used: this measures only which records reach the prompt.

Systems compared (all return the top K = core.agent.TOP_K records):
  embeddings          Chroma similarity search, top K (Gemini embeddings, as in the app)
  embeddings + fill   core.agent.retrieve(): the above, then missed records from the
                      asked-about field swapped in (what the app actually sends)
  keyword (BM25)      classic term matching over each record's title and text
  hybrid              BM25 and embedding rankings merged (reciprocal rank fusion)
  rule filter         field / country / university names spotted in the question,
                      using only the field names plus common short forms; no AI

Metrics per question: hit@K (any relevant record in the top K), recall@K (share of
relevant records found, out of min(K, number relevant)) and MRR (1 / rank of the
first relevant record). Questions that miss in the app's own system are listed so
they can be read for failure analysis.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import agent, programmes  # noqa: E402
from core.search import BM25, rrf  # noqa: E402

QUESTIONS = ROOT / "tests" / "eval" / "questions.json"
OUT_DIR = ROOT / "docs" / "eval"
K = agent.TOP_K

# ---------------------------------------------------------------------------
# Ground truth: resolve each question's ids and selectors against the data
# ---------------------------------------------------------------------------

def record_facts(docs: dict[str, agent.Doc]) -> dict[str, dict]:
    """kind / fields / country / university for every record id."""
    facts = {}
    for d in docs.values():
        facts[d.id] = {"kind": d.kind, "fields": {d.field_slug}, "country": None, "university": None}
    for u in programmes.load()["universities"]:
        for p in u["programmes"]:
            facts[f"program:{p['id']}"].update(fields=set(p["fields"]), country=u["country"], university=u["id"])
    return facts


def relevant_ids(q: dict, facts: dict[str, dict]) -> set[str]:
    rel = set(q["relevant"].get("ids", []))
    for sel in q["relevant"].get("select", []):
        for rid, f in facts.items():
            if (f["kind"] == sel["kind"]
                    and ("field" not in sel or sel["field"] in f["fields"])
                    and ("country" not in sel or f["country"] == sel["country"])
                    and ("university" not in sel or f["university"] == sel["university"])):
                rel.add(rid)
    unknown = rel - set(facts)
    if unknown:
        raise SystemExit(f"question {q['id']}: unknown record id(s) {sorted(unknown)}")
    if not rel:
        raise SystemExit(f"question {q['id']}: no relevant records resolved")
    return rel


# ---------------------------------------------------------------------------
# Systems
# ---------------------------------------------------------------------------

TOKEN = re.compile(r"[a-z0-9]+")


def bm25_for(docs: list[agent.Doc]) -> BM25:
    return BM25([d.id for d in docs], [d.title + "\n" + d.text for d in docs])


def embed_rank(coll, query: str) -> list[str]:
    return agent.embedding_ranking(coll, query)[0]


def previous_app(coll, lookup: dict[str, agent.Doc], question: str, k: int = K) -> list[str]:
    """The app's retrieval before the fix (commit b5d1f34): embeddings only, field fill by
    each record's main field, country ignored, always k records. Kept for comparison."""
    ids, _ = agent.embedding_ranking(coll, question)
    ranked = [lookup[i] for i in ids if i in lookup]
    picked, rest = ranked[:k], ranked[k:]
    focus = {d.field_slug for d in picked[:agent.FOCUS_FROM_TOP]}
    for d in rest:
        if d.field_slug not in focus or d.kind == "field":
            continue
        for i in range(len(picked) - 1, -1, -1):
            if picked[i].field_slug not in focus:
                picked[i] = d
                break
        else:
            break
    pos = {d.id: i for i, d in enumerate(ranked)}
    return [d.id for d in sorted(picked, key=lambda d: pos[d.id])]


# Rule filter vocabulary: field names and their common short forms only.
FIELD_TERMS = {
    "ai-ml": ["ai", "artificial intelligence", "machine learning", "ml"],
    "data-science": ["data science", "data scientist", "data analyst", "analytics", "data"],
    "cybersecurity": ["cybersecurity", "cyber security", "cyber", "security"],
    "cloud-devops": ["cloud", "devops"],
    "iot-embedded": ["iot", "embedded", "internet of things"],
    "software-engineering": ["software", "software engineer", "software engineering", "computer science"],
}
COUNTRY_TERMS = {"India": ["india", "iit", "iits", "iiit"], "Germany": ["germany", "german"],
                 "Ireland": ["ireland", "irish", "dublin"], "Sweden": ["sweden", "swedish"]}


def rule_filter(question: str, facts: dict[str, dict], uni_names: dict[str, list[str]]) -> list[str]:
    text = " " + " ".join(TOKEN.findall(question.lower())) + " "
    has = lambda term: f" {term} " in text
    fields = {f for f, terms in FIELD_TERMS.items() if any(has(t) for t in terms)}
    countries = {c for c, terms in COUNTRY_TERMS.items() if any(has(t) for t in terms)}
    unis = {u for u, names in uni_names.items() if any(has(n) for n in names)}
    if not (fields or countries or unis):
        return []

    def keep(f: dict) -> bool:
        if unis:
            return f["university"] in unis and (not fields or f["fields"] & fields)
        return (not fields or f["fields"] & fields) and (not countries or f["country"] in countries
                                                          or f["kind"] != "program")
    order = {"field": 0, "path": 1, "program": 2}
    hits = [rid for rid, f in facts.items() if keep(f)]
    if countries or unis:  # a place was named: programmes first
        order = {"program": 0, "field": 1, "path": 2}
    return sorted(hits, key=lambda rid: (order[facts[rid]["kind"]], rid))


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def score(sent: list[str], rel: set[str]) -> dict[str, float]:
    """Score the records a system actually sends (K for most; more for the app's comparisons)."""
    found = [r for r in sent if r in rel]
    first = next((i + 1 for i, r in enumerate(sent) if r in rel), None)
    cap = min(len(sent), len(rel)) or 1
    return {"hit": float(bool(found)), "recall": len(found) / cap, "mrr": 1 / first if first else 0.0,
            "sent": float(len(sent))}


def table(rows: list[tuple[str, dict]], cols=("hit", "recall", "mrr")) -> str:
    head = "| System | Hit | Recall | MRR | Records sent (avg) | ms / question |\n|---|---|---|---|---|---|"
    lines = [head]
    for name, m in rows:
        lines.append(f"| {name} | {m['hit']:.0%} | {m['recall']:.0%} | {m['mrr']:.2f} | {m['sent']:.1f} | "
                     f"{m['ms']:.1f} |")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--write", action="store_true", help="write the report to docs/eval/<name>.md and .json")
    ap.add_argument("--questions", default=str(QUESTIONS), help="question file (default tests/eval/questions.json)")
    ap.add_argument("--name", default="retrieval", help="report name under docs/eval/ (default retrieval)")
    args = ap.parse_args()

    qpath = Path(args.questions).resolve()
    qs = json.loads(qpath.read_text(encoding="utf-8"))["questions"]
    coll, lookup = agent.get_index()
    docs = list(lookup.values())
    facts = record_facts(lookup)
    uni_names = {}
    for u in programmes.load()["universities"]:
        name = " ".join(TOKEN.findall(u["name"].lower()))
        short = {"kth", "tum", "kit", "rwth", "dcu", "chalmers", "uppsala", "lund", "galway", "limerick",
                 "trinity", "darmstadt", "aachen"}
        uni_names[u["id"]] = [name] + [w for w in name.split() if w in short] + \
            [w for w in u["id"].split("-") if w in short]
    bm25 = bm25_for(docs)
    # Embed every question up front (cached in core.agent), pausing when the free tier's
    # per-minute embedding limit is hit, so the timed runs below don't wait on quota.
    for q in qs:
        for attempt in range(8):
            try:
                agent._query_vector(q["question"])
                break
            except agent.AgentError as e:
                if "quota" not in str(e).lower() or attempt == 7:
                    raise
                print(f"embedding quota reached; waiting 30 s ({q['id']})", file=sys.stderr)
                time.sleep(30)

    systems = {
        "embeddings": lambda q: embed_rank(coll, q)[:K],
        "previous app (embeddings + fill)": lambda q: previous_app(coll, lookup, q),
        "keyword (BM25)": lambda q: bm25.rank(q)[:K],
        "hybrid (BM25 + embeddings)": lambda q: rrf(embed_rank(coll, q), bm25.rank(q))[:K],
        "rule filter": lambda q: rule_filter(q, facts, uni_names)[:K],
        "app now (embeddings + country-aware fill + comparisons)":
            lambda q: [d.id for d in agent.retrieve(q, index=(coll, lookup))],
    }

    per_q = {name: [] for name in systems}
    for q in qs:
        rel = relevant_ids(q, facts)
        for name, fn in systems.items():
            t0 = time.perf_counter()
            ranked = fn(q["question"])
            ms = (time.perf_counter() - t0) * 1000
            s = score(ranked, rel)
            per_q[name].append({**s, "ms": ms, "id": q["id"], "category": q["category"],
                                "question": q["question"], "relevant": sorted(rel), "top": ranked})

    def mean(rows, key):
        return sum(r[key] for r in rows) / len(rows)

    overall = [(n, {k: mean(r, k) for k in ("hit", "recall", "mrr", "sent", "ms")}) for n, r in per_q.items()]
    cats = list(dict.fromkeys(q["category"] for q in qs))
    by_cat = "| Category (questions) | " + " | ".join(per_q) + " |\n|---|" + "---|" * len(per_q) + "\n"
    for c in cats:
        n = sum(1 for q in qs if q["category"] == c)
        by_cat += f"| {c} ({n}) | " + " | ".join(
            f"{mean([r for r in per_q[s] if r['category'] == c], 'recall'):.0%}" for s in per_q) + " |\n"

    app = "app now (embeddings + country-aware fill + comparisons)"
    misses = [r for r in per_q[app] if r["recall"] < 1]
    miss_lines = []
    for r in sorted(misses, key=lambda r: r["recall"]):
        found = [x for x in r["top"] if x in r["relevant"]]
        missed = [x for x in r["relevant"] if x not in r["top"]][:4]
        wrong = [x for x in r["top"] if x not in r["relevant"]][:3]
        miss_lines.append(f"| {r['id']} | {r['question']} | {r['recall']:.0%} | "
                          f"{', '.join(missed) or '-'}{' …' if len(r['relevant']) - len(found) > 4 else ''} | "
                          f"{', '.join(wrong) or '-'} |")

    report = (f"# Retrieval evaluation\n\nRun {date.today().isoformat()} on {len(qs)} questions "
              f"(`{qpath.relative_to(ROOT).as_posix()}`) against {len(docs)} records. Each system is scored on the records "
              f"it sends: {K} per question, except that the current app sends a field's whole programme list "
              f"(up to {agent.MAX_COMPARE_K}) for questions that compare programmes. Recall is out of "
              "min(records sent, relevant records). "
              "No LLM is involved: this measures only which records reach the prompt. "
              "Regenerate with `python scripts/eval_retrieval.py --write`.\n\n"
              "## Overall\n\n" + table(overall) +
              "\n\n## Recall by question type\n\n" + by_cat +
              f"\n## Where the current app still falls short ({len(misses)} of {len(qs)} questions below 100% recall)\n\n"
              "| Q | Question | Recall | Relevant records not retrieved | Retrieved instead (first 3) |\n"
              "|---|---|---|---|---|\n" + "\n".join(miss_lines) + "\n")
    print(report)
    if args.write:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / f"{args.name}.md").write_text(report, encoding="utf-8")
        (OUT_DIR / f"{args.name}.json").write_text(json.dumps(
            {"date": date.today().isoformat(), "k": K, "overall": dict(overall), "per_question": per_q},
            indent=1), encoding="utf-8")
        print(f"wrote {OUT_DIR.relative_to(ROOT)}/{args.name}.md and {args.name}.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
