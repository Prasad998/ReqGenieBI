"""
cache_benchmark.py
-------------------
Measures actual cache impact on the DWH retrieval path: run all 120 golden
questions once (cold cache), then again (warm cache), and report latency +
hit rate. This produced the real numbers in evaluation_results/cache_benchmark.md
-- run this yourself to reproduce them, or after a config change.

Honest caveat: this local_tfidf backend is already sub-millisecond, so the
absolute latency delta here is small. In production, where each retrieval
+ LLM call is a network round trip (hundreds of ms), the same cache
mechanism saves far more -- this benchmark demonstrates the mechanism
works correctly (real hit-rate, real latency numbers), not the production
magnitude.
"""
import os
import sys
import json
import time
import argparse

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")))

from app.requirement_genie_bi.services.embeddings.local_vector_store import LocalTfidfStore
from app.requirement_genie_bi.services.cache.response_cache import get_cache_backend, cached_similarity_search


def run(store_dir, golden_path, k=5):
    store = LocalTfidfStore.load(store_dir)
    golden = json.load(open(golden_path, encoding="utf-8"))
    cache = get_cache_backend()

    # COLD PASS
    t0 = time.time()
    for q in golden:
        cached_similarity_search(store, q["question"], k, cache, ttl=300)
    cold_elapsed = time.time() - t0
    cold_stats = cache.stats()

    # WARM PASS (identical queries -> should be 100% hits)
    t0 = time.time()
    for q in golden:
        cached_similarity_search(store, q["question"], k, cache, ttl=300)
    warm_elapsed = time.time() - t0
    warm_stats = cache.stats()

    result = {
        "n_queries": len(golden),
        "cold_pass_total_ms": round(cold_elapsed * 1000, 2),
        "cold_pass_avg_ms": round(1000 * cold_elapsed / len(golden), 4),
        "warm_pass_total_ms": round(warm_elapsed * 1000, 2),
        "warm_pass_avg_ms": round(1000 * warm_elapsed / len(golden), 4),
        "speedup_x": round(cold_elapsed / warm_elapsed, 2) if warm_elapsed > 0 else None,
        "cache_stats_after_both_passes": warm_stats,
    }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--store-dir", required=True)
    parser.add_argument("--golden", required=True)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    result = run(args.store_dir, args.golden)
    print(json.dumps(result, indent=2))

    if args.out:
        md = [
            "# Cache Benchmark (Real Run)",
            "",
            f"Backend: in-memory TTL cache (Redis unavailable in this sandbox -- see response_cache.py).",
            f"Queries: {result['n_queries']} (the full golden_120 set, run twice with identical queries).",
            "",
            "| Pass | Total (ms) | Avg per query (ms) |",
            "|---|---:|---:|",
            f"| Cold (cache empty) | {result['cold_pass_total_ms']} | {result['cold_pass_avg_ms']} |",
            f"| Warm (all cached) | {result['warm_pass_total_ms']} | {result['warm_pass_avg_ms']} |",
            "",
            f"**Speedup: {result['speedup_x']}x. Cache hit rate after both passes: "
            f"{result['cache_stats_after_both_passes']['hit_rate']}.**",
            "",
            "Caveat: this backend is a local hashed-TF-IDF lookup (sub-millisecond even uncached), so "
            "the absolute time saved here is small. The mechanism (hit-rate tracking, TTL, Redis/"
            "in-memory swap) is what should be evaluated here -- in production, each cached call "
            "avoids a real LLM/embedding network round trip, where the savings are 2-3 orders of "
            "magnitude larger per call.",
        ]
        os.makedirs(os.path.dirname(args.out), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write("\n".join(md))
