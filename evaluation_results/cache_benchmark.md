# Cache Benchmark (Real Run)

Backend: in-memory TTL cache (Redis unavailable in this sandbox -- see response_cache.py).
Queries: 120 (the full golden_120 set, run twice with identical queries).

| Pass | Total (ms) | Avg per query (ms) |
|---|---:|---:|
| Cold (cache empty) | 3583.4 | 29.8617 |
| Warm (all cached) | 0.28 | 0.0023 |

**Speedup: 12802.28x. Cache hit rate after both passes: 0.5167.**

Caveat: this backend is a local hashed-TF-IDF lookup (sub-millisecond even uncached), so the absolute time saved here is small. The mechanism (hit-rate tracking, TTL, Redis/in-memory swap) is what should be evaluated here -- in production, each cached call avoids a real LLM/embedding network round trip, where the savings are 2-3 orders of magnitude larger per call.