"""Evaluate the Ask advisor's retrieval against tests/eval/questions.json.

    python scripts/eval_retrieval.py            # print the results
    python scripts/eval_retrieval.py --write    # also write docs/eval/retrieval.md and .json

No Gemini key is used: this measures only which records reach the prompt.

Systems compared (all return the top K = core.agent.TOP_K records):
  embeddings          Chroma similarity search, top K (all-MiniLM-L6-v2, as in the app)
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
STOP = set("a an and are as at be by can could do does for from how i in is it me my of on or should "
           "that the there these this to what which with you your into about than then also".split())


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


class BM25:
    """Okapi BM25 over each record's title + text (k1=1.5, b=0.75)."""

    def __init__(self, docs: list[agent.Doc], k1: float = 1.5, b: float = 0.75):
        self.ids = [d.id for d in docs]
        self.tf = [Counter(tokens(d.title + "\n" + d.text)) for d in docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = sum(self.len) / len(self.len)
        df = Counter(t for c in self.tf for t in c)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - m + 0.5) / (m + 0.5)) for t, m in df.items()}
        self.k1, self.b = k1, b

    def rank(self, query: str) -> list[str]:
        q = tokens(query)
        scores = []
        for i, c in enumerate(self.tf):
            s = 0.0
            for t in q:
                if t in c:
                    f = c[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            scores.append(s)
        return [self.ids[i] for i in sorted(range(len(scores)), key=lambda i: -scores[i])]


def embed_rank(coll, query: str) -> list[str]:
    return coll.query(query_texts=[query], n_results=coll.count())["ids"][0]


def rrf(*rankings: list[str], c: int = 60) -> list[str]:
    score = defaultdict(float)
    for r in rankings:
        for i, rid in enumerate(r):
            score[rid] += 1 / (c + i + 1)
    return sorted(score, key=lambda rid: -score[rid])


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

def score(ranked: list[str], rel: set[str]) -> dict[str, float]:
    top = ranked[:K]
    found = [r for r in top if r in rel]
    first = next((i + 1 for i, r in enumerate(top) if r in rel), None)
    return {"hit": float(bool(found)), "recall": len(found) / min(K, len(rel)), "mrr": 1 / first if first else 0.0}


def table(rows: list[tuple[str, dict]], cols=("hit", "recall", "mrr")) -> str:
    head = "| System | Hit@{k} | Recall@{k} | MRR | ms / question |\n|---|---|---|---|---|".format(k=K)
    lines = [head]
    for name, m in rows:
        lines.append(f"| {name} | {m['hit']:.0%} | {m['recall']:.0%} | {m['mrr']:.2f} | {m['ms']:.1f} |")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--write", action="store_true", help="write docs/eval/retrieval.md and retrieval.json")
    args = ap.parse_args()

    qs = json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]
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
    bm25 = BM25(docs)
    embed_rank(coll, "warm up")  # load the embedding model before timing

    systems = {
        "embeddings": lambda q: embed_rank(coll, q),
        "embeddings + fill (app)": lambda q: [d.id for d in agent.retrieve(q, index=(coll, lookup))],
        "keyword (BM25)": bm25.rank,
        "hybrid (BM25 + embeddings)": lambda q: rrf(bm25.rank(q), embed_rank(coll, q)),
        "rule filter": lambda q: rule_filter(q, facts, uni_names),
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
                                "question": q["question"], "relevant": sorted(rel), "top": ranked[:K]})

    def mean(rows, key):
        return sum(r[key] for r in rows) / len(rows)

    overall = [(n, {k: mean(r, k) for k in ("hit", "recall", "mrr", "ms")}) for n, r in per_q.items()]
    cats = list(dict.fromkeys(q["category"] for q in qs))
    by_cat = "| Category (questions) | " + " | ".join(per_q) + " |\n|---|" + "---|" * len(per_q) + "\n"
    for c in cats:
        n = sum(1 for q in qs if q["category"] == c)
        by_cat += f"| {c} ({n}) | " + " | ".join(
            f"{mean([r for r in per_q[s] if r['category'] == c], 'recall'):.0%}" for s in per_q) + " |\n"

    app = "embeddings + fill (app)"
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
              f"(`tests/eval/questions.json`) against {len(docs)} records; top {K} per question, as in the app. "
              "No LLM is involved: this measures only which records reach the prompt. "
              "Regenerate with `python scripts/eval_retrieval.py --write`.\n\n"
              "## Overall\n\n" + table(overall) +
              "\n\n## Recall by question type\n\n" + by_cat +
              f"\n## Where the app's retrieval falls short ({len(misses)} of {len(qs)} questions below 100% recall)\n\n"
              "| Q | Question | Recall | Relevant records not retrieved | Retrieved instead (first 3) |\n"
              "|---|---|---|---|---|\n" + "\n".join(miss_lines) + "\n")
    print(report)
    if args.write:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "retrieval.md").write_text(report, encoding="utf-8")
        (OUT_DIR / "retrieval.json").write_text(json.dumps(
            {"date": date.today().isoformat(), "k": K, "overall": dict(overall), "per_question": per_q},
            indent=1), encoding="utf-8")
        print(f"wrote {OUT_DIR.relative_to(ROOT)}/retrieval.md and retrieval.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
