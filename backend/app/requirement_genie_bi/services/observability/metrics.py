"""
metrics.py (observability)
---------------------------
Structured, per-request metrics capture for the RAG query path. Emits one
JSON log line per request (easy to ship to any log aggregator later)
and keeps a small in-memory rolling window for a lightweight /metrics
summary endpoint, without pulling in a full Prometheus client.

Fields tracked (mapped directly to the project spec's observability list):
  request latency, retrieval latency, generation latency, token usage
  (approximated via word count when no real tokenizer/LLM response is
  available), number of retrieved chunks, retrieval scores, reranker
  scores, cache hit/miss, errors, retries, fallback triggered.
"""
import json
import logging
import time
import threading
from dataclasses import dataclass, field, asdict
from typing import List, Optional
from collections import deque

logger = logging.getLogger("observability.metrics")

_LOCK = threading.Lock()
_RECENT: deque = deque(maxlen=500)  # rolling window for the summary endpoint


@dataclass
class RequestMetrics:
    request_id: str
    query: str
    started_at: float
    retrieval_latency_ms: Optional[float] = None
    rerank_latency_ms: Optional[float] = None
    generation_latency_ms: Optional[float] = None
    total_latency_ms: Optional[float] = None
    n_candidates_retrieved: int = 0
    top_retrieval_score: Optional[float] = None
    retrieval_scores: List[float] = field(default_factory=list)
    reranked: bool = False
    cache_hit: bool = False
    backend: Optional[str] = None
    approx_prompt_tokens: Optional[int] = None
    approx_completion_tokens: Optional[int] = None
    abstained: bool = False
    error: Optional[str] = None
    retries: int = 0
    fallback_used: bool = False

    def finish(self):
        self.total_latency_ms = round((time.time() - self.started_at) * 1000, 3)
        return self

    def log(self):
        record = asdict(self)
        logger.info(json.dumps(record))
        with _LOCK:
            _RECENT.append(record)
        return record


def summary() -> dict:
    """Cheap in-process summary -- backs a /metrics/summary endpoint. Not a
    substitute for real Prometheus/Grafana in a multi-worker deployment
    (this in-memory deque isn't shared across worker processes), but gives
    an honest, real picture in a single-process dev/demo deployment."""
    with _LOCK:
        records = list(_RECENT)
    if not records:
        return {"n_requests": 0}

    total_latencies = [r["total_latency_ms"] for r in records if r["total_latency_ms"] is not None]
    cache_hits = sum(1 for r in records if r["cache_hit"])
    errors = sum(1 for r in records if r["error"])
    abstained = sum(1 for r in records if r["abstained"])
    fallbacks = sum(1 for r in records if r["fallback_used"])

    return {
        "n_requests": len(records),
        "avg_total_latency_ms": round(sum(total_latencies) / len(total_latencies), 3) if total_latencies else None,
        "p95_total_latency_ms": _percentile(total_latencies, 95),
        "cache_hit_rate": round(cache_hits / len(records), 4),
        "error_rate": round(errors / len(records), 4),
        "abstention_rate": round(abstained / len(records), 4),
        "fallback_rate": round(fallbacks / len(records), 4),
    }


def _percentile(values: List[float], pct: float) -> Optional[float]:
    if not values:
        return None
    s = sorted(values)
    idx = int(round((pct / 100) * (len(s) - 1)))
    return round(s[idx], 3)
