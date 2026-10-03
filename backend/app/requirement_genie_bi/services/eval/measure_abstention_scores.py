"""
measure_abstention_scores.py
------------------------------
Measures the top-1 retrieval score distribution for answerable vs
unanswerable golden questions against a given backend/collection, so the
abstention threshold in guardrails.py can be calibrated per-backend from
real numbers instead of reused from a different backend's calibration.
The local TF-IDF backend's 0.15 threshold was tuned on that backend's own
score scale -- there's no reason a different backend (e.g. Chroma with
real embeddings) produces scores on the same scale, and the full-pipeline
eval run already showed it doesn't (abstained on only 1/10 unanswerable
questions instead of the local backend's 8/10).

Usage:
    python measure_abstention_scores.py --domain-dir experiments/chunking_stores/Pharma_c128 --collection Pharma_c128 --golden synthetic_enterprise_dataset/evaluation/golden_120.json --backend chroma
"""
import os
import sys
import json
import argparse

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")))

from app.requirement_genie_bi.services.embeddings.store_factory import get_store


def main(domain_dir, collection_name, golden_path, backend):
    store, backend_used = get_store(domain_dir, collection_name=collection_name, prefer=backend)
    print(f"using backend={backend_used}")

    golden = json.load(open(golden_path, encoding="utf-8"))
    ans_scores, unans_scores = [], []
    for q in golden:
        results = store.similarity_search(q["question"], k=1)
        top = results[0].score if results else 0.0
        if q["question_type"] == "unanswerable":
            unans_scores.append(top)
        else:
            ans_scores.append(top)

    def stats(name, scores):
        if not scores:
            print(f"{name}: no data")
            return
        print(f"{name}: n={len(scores)} avg={sum(scores)/len(scores):.4f} "
              f"min={min(scores):.4f} max={max(scores):.4f}")

    print()
    stats("answerable", ans_scores)
    stats("unanswerable", unans_scores)

    if ans_scores and unans_scores:
        overlap = min(ans_scores) < max(unans_scores)
        print()
        print(f"distributions overlap: {overlap}")
        if not overlap:
            suggested = (min(ans_scores) + max(unans_scores)) / 2
            print(f"suggested threshold (midpoint, clean separation): {suggested:.4f}")
        else:
            suggested = (sum(ans_scores) / len(ans_scores) + sum(unans_scores) / len(unans_scores)) / 2
            print(f"no clean separation -- suggested threshold (midpoint of averages): {suggested:.4f}")
            print("this will still misclassify some questions either way -- see docs/EVALUATION.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain-dir", required=True)
    parser.add_argument("--collection", required=True)
    parser.add_argument("--golden", required=True)
    parser.add_argument("--backend", default="chroma", choices=["chroma", "st_faiss", "local", "auto"])
    args = parser.parse_args()
    main(args.domain_dir, args.collection, args.golden, args.backend)
