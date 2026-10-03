"""
reranker.py
-----------
A lightweight LEXICAL reranker used as a stand-in for a real cross-encoder
reranker (e.g. bge-reranker, cohere rerank) in this sandbox, which has no
network access to download a reranker model.

It re-scores the first-pass retrieval candidates using exact-token overlap
with length normalization -- a genuinely different signal from the hashed
TF-IDF cosine score used for first-pass retrieval (which can suffer hash
collisions and gives no special weight to exact rare-term matches), so it
demonstrates the real *purpose* of a second-stage reranker: cheap, broad
first-pass retrieval, then a more precise re-ordering of a small candidate
pool.

Swap `lexical_rerank_score` for a real cross-encoder call in production;
everything downstream (top-N selection) is unchanged.
"""
import math
import re
from collections import Counter
from typing import List

from app.requirement_genie_bi.services.embeddings.local_vector_store import RetrievedDoc

TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


def _tokenize(text: str) -> List[str]:
    return [t.lower() for t in TOKEN_RE.findall(text)]


def lexical_rerank_score(query: str, text: str) -> float:
    q_tokens = _tokenize(query)
    t_tokens = _tokenize(text)
    if not q_tokens or not t_tokens:
        return 0.0
    t_counts = Counter(t_tokens)
    overlap = sum(t_counts.get(tok, 0) for tok in q_tokens)
    return overlap / math.sqrt(len(t_tokens))


def rerank(query: str, candidates: List[RetrievedDoc], top_n: int = 5) -> List[RetrievedDoc]:
    rescored = sorted(candidates, key=lambda c: lexical_rerank_score(query, c.page_content), reverse=True)
    return rescored[:top_n]
