"""
eval_harness.py
----------------
Runs the 120-question golden dataset against a retrieval store and reports
Recall@K / Precision@K / MRR, split by question category, plus latency.

This is a RETRIEVAL-only evaluation (does the store surface the right
source documents for a question) -- it does not require an LLM to
generate an answer, so it runs standalone in any environment, including
one with no network/API access. Answer-generation metrics (faithfulness,
answer correctness) require wiring in a real LLM call and are left as a
documented extension point (see docs/EVALUATION.md).
"""
import os
import sys
import json
import time
import argparse
from collections import defaultdict

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")))

from app.requirement_genie_bi.services.embeddings.local_vector_store import LocalTfidfStore
from app.requirement_genie_bi.services.embeddings.reranker import rerank
from app.requirement_genie_bi.services.eval.metrics import recall_at_k, precision_at_k, reciprocal_rank, ndcg_at_k


def load_golden(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def evaluate(store, golden, k=5, use_reranker=False, rerank_pool=20):
    per_category = defaultdict(lambda: {"recall": [], "precision": [], "rr": [], "ndcg": []})
    latencies = []
    unanswerable_top_scores = []

    for q in golden:
        relevant = set(q["source_documents"])
        t0 = time.time()
        pool_k = rerank_pool if use_reranker else k
        candidates = store.similarity_search(q["question"], k=pool_k)
        if use_reranker:
            candidates = rerank(q["question"], candidates, top_n=k)
        latencies.append(time.time() - t0)

        retrieved_ids = [c.metadata["document_id"] for c in candidates]

        if q["question_type"] == "unanswerable":
            top_score = candidates[0].score if candidates else 0.0
            unanswerable_top_scores.append(top_score)
            continue

        r = recall_at_k(retrieved_ids, relevant)
        p = precision_at_k(retrieved_ids, relevant)
        rr = reciprocal_rank(retrieved_ids, relevant)
        ndcg = ndcg_at_k(retrieved_ids, relevant)
        cat = per_category[q["question_type"]]
        cat["recall"].append(r)
        cat["precision"].append(p)
        cat["rr"].append(rr)
        cat["ndcg"].append(ndcg)

    summary = {}
    all_recall, all_precision, all_rr, all_ndcg = [], [], [], []
    for cat, vals in per_category.items():
        summary[cat] = {
            "n": len(vals["recall"]),
            "recall@k": round(sum(vals["recall"]) / len(vals["recall"]), 4) if vals["recall"] else None,
            "precision@k": round(sum(vals["precision"]) / len(vals["precision"]), 4) if vals["precision"] else None,
            "mrr": round(sum(vals["rr"]) / len(vals["rr"]), 4) if vals["rr"] else None,
            "ndcg@k": round(sum(vals["ndcg"]) / len(vals["ndcg"]), 4) if vals["ndcg"] else None,
        }
        all_recall.extend(vals["recall"])
        all_precision.extend(vals["precision"])
        all_rr.extend(vals["rr"])
        all_ndcg.extend(vals["ndcg"])

    overall = {
        "recall@k": round(sum(all_recall) / len(all_recall), 4) if all_recall else None,
        "precision@k": round(sum(all_precision) / len(all_precision), 4) if all_precision else None,
        "mrr": round(sum(all_rr) / len(all_rr), 4) if all_rr else None,
        "ndcg@k": round(sum(all_ndcg) / len(all_ndcg), 4) if all_ndcg else None,
        "avg_latency_ms": round(1000 * sum(latencies) / len(latencies), 3) if latencies else None,
        "n_answerable_questions": len(all_recall),
        "unanswerable_avg_top_score": (
            round(sum(unanswerable_top_scores) / len(unanswerable_top_scores), 4)
            if unanswerable_top_scores else None
        ),
    }
    return {"overall": overall, "by_category": summary}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--store-dir", required=True, help="e.g. knowledge_base/Pharma_c128")
    parser.add_argument("--golden", required=True)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--rerank", action="store_true")
    args = parser.parse_args()

    store = LocalTfidfStore.load(os.path.join(args.store_dir, "local_store"))
    if store is None:
        raise SystemExit(f"No local store found under {args.store_dir}")

    golden = load_golden(args.golden)
    result = evaluate(store, golden, k=args.k, use_reranker=args.rerank)
    print(json.dumps(result, indent=2))
