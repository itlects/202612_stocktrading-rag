"""외부 라이브러리 없이 구현한 BM25 검색기 (한국어 음절 bigram 토큰 포함).

딥러닝 과제 실험에서 BM25가 TF-IDF·e5·파인튜닝 e5보다 좋았기 때문에(Hit@3 0.75, MRR 0.66)
CLI 기본 검색기로 채택했다.
"""
from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[가-힣A-Za-z0-9.%]+", str(text).lower())
    # 조사가 붙은 한국어 단어도 부분 일치하도록 2글자 n-gram을 함께 쓴다
    return words + [w[i:i + 2] for w in words for i in range(len(w) - 1)]


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.toks = [tokenize(d) for d in docs]
        self.tf = [Counter(t) for t in self.toks]
        self.len = np.array([len(t) for t in self.toks], dtype=float)
        self.avg = self.len.mean() if len(self.len) else 0.0
        df = Counter(w for t in self.tf for w in t)
        n = len(docs)
        self.idf = {w: math.log((n - f + 0.5) / (f + 0.5) + 1) for w, f in df.items()}

    def scores(self, query: str) -> np.ndarray:
        q = tokenize(query)
        s = np.zeros(len(self.tf))
        for i, tf in enumerate(self.tf):
            norm = self.k1 * (1 - self.b + self.b * self.len[i] / (self.avg or 1))
            for w in q:
                f = tf.get(w, 0)
                if f:
                    s[i] += self.idf[w] * f * (self.k1 + 1) / (f + norm)
        return s

    def top_k(self, query: str, k: int = 3) -> list[tuple[int, float]]:
        s = self.scores(query)
        idx = np.argsort(-s)[:k]
        return [(int(i), float(s[i])) for i in idx if s[i] > 0]
