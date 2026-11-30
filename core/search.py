"""Keyword search and rank fusion, shared by the advisor (core.agent) and the evaluation.

- ``BM25``: classic term-matching ranking (Okapi BM25) over a list of texts. It
  catches exact names ("KTH", "IIIT Hyderabad") that embedding search can miss.
- ``rrf``: reciprocal rank fusion, which merges several rankings into one by
  rewarding items that rank high in any of them. No scores need to be comparable.

Plain Python, no dependencies; built in well under a millisecond for this dataset.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

TOKEN = re.compile(r"[a-z0-9]+")
STOP = set("a an and are as at be by can could do does for from how i in is it me my of on or should "
           "that the there these this to what which with you your into about than then also".split())


def tokens(text: str) -> list[str]:
    """Lower-case word tokens without common stop words."""
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


class BM25:
    """Okapi BM25 over ``texts`` (k1=1.5, b=0.75). ``rank`` returns ``ids`` best first."""

    def __init__(self, ids: list[str], texts: list[str], k1: float = 1.5, b: float = 0.75):
        self.ids = list(ids)
        self.tf = [Counter(tokens(t)) for t in texts]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = (sum(self.len) / len(self.len)) if self.len else 1.0
        df = Counter(t for c in self.tf for t in c)
        n = len(self.tf)
        self.idf = {t: math.log(1 + (n - m + 0.5) / (m + 0.5)) for t, m in df.items()}
        self.k1, self.b = k1, b

    def scores(self, query: str) -> list[float]:
        q = tokens(query)
        out = []
        for i, c in enumerate(self.tf):
            s = 0.0
            for t in q:
                f = c.get(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            out.append(s)
        return out

    def rank(self, query: str) -> list[str]:
        s = self.scores(query)
        return [self.ids[i] for i in sorted(range(len(s)), key=lambda i: -s[i])]


def rrf(*rankings: list[str], weights: tuple[float, ...] | None = None, c: int = 60) -> list[str]:
    """Reciprocal rank fusion: merge rankings; c=60 is the usual damping constant.

    ``weights`` (one per ranking, default all 1) lets one ranking count for less,
    e.g. keyword matches as a tie-breaker behind embeddings.
    """
    weights = weights or (1.0,) * len(rankings)
    score: dict[str, float] = defaultdict(float)
    for w, r in zip(weights, rankings):
        for i, item in enumerate(r):
            score[item] += w / (c + i + 1)
    return sorted(score, key=lambda item: -score[item])
