"""metrics.py -- standard retrieval metrics, computed over document IDs."""
import math
from typing import List, Set


def recall_at_k(retrieved_ids: List[str], relevant_ids: Set[str]) -> float:
    if not relevant_ids:
        return None  # not applicable (e.g. unanswerable questions)
    hit = len(set(retrieved_ids) & relevant_ids)
    return hit / len(relevant_ids)


def precision_at_k(retrieved_ids: List[str], relevant_ids: Set[str]) -> float:
    if not retrieved_ids:
        return 0.0
    hit = len([rid for rid in retrieved_ids if rid in relevant_ids])
    return hit / len(retrieved_ids)


def reciprocal_rank(retrieved_ids: List[str], relevant_ids: Set[str]) -> float:
    for i, rid in enumerate(retrieved_ids, start=1):
        if rid in relevant_ids:
            return 1.0 / i
    return 0.0


def ndcg_at_k(retrieved_ids: List[str], relevant_ids: Set[str]) -> float:
    """Binary-relevance NDCG@K: each retrieved id is either relevant (gain=1)
    or not (gain=0). IDCG is computed against the ideal ordering (all
    relevant ids first, capped at len(retrieved_ids))."""
    if not relevant_ids or not retrieved_ids:
        return 0.0
    dcg = sum(
        (1.0 if rid in relevant_ids else 0.0) / math.log2(i + 1)
        for i, rid in enumerate(retrieved_ids, start=1)
    )
    ideal_hits = min(len(relevant_ids), len(retrieved_ids))
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, ideal_hits + 1))
    return round(dcg / idcg, 4) if idcg > 0 else 0.0
