from __future__ import annotations

import math
import re
from collections import Counter

TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text or "")]


class OkapiBM25:
    """Okapi BM25 with fixed k1=1.5, b=0.75. Not tuned on answer correctness."""

    def __init__(self, documents: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.docs = [tokenize(d) for d in documents]
        self.N = len(self.docs)
        self.dl = [len(d) for d in self.docs]
        self.avgdl = (sum(self.dl) / self.N) if self.N else 0.0
        df: Counter[str] = Counter()
        for d in self.docs:
            df.update(set(d))
        self.df = df

    def idf(self, term: str) -> float:
        n = self.df.get(term, 0)
        return math.log(1.0 + (self.N - n + 0.5) / (n + 0.5))

    def scores(self, query: str) -> list[float]:
        q = tokenize(query)
        out = []
        for d, dl in zip(self.docs, self.dl):
            tf = Counter(d)
            s = 0.0
            denom_norm = self.k1 * (1 - self.b + self.b * (dl / self.avgdl if self.avgdl else 0))
            for t in q:
                f = tf.get(t, 0)
                if f == 0:
                    continue
                s += self.idf(t) * (f * (self.k1 + 1)) / (f + denom_norm)
            out.append(s)
        return out
