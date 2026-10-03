"""
run_experiments.py
-------------------
Runs the full experiment matrix (chunk size x reranking on/off) against
the golden dataset and writes a comparison report.

Backend selection: --backend local (default, no API needed), --backend
postgres (Postgres+pgvector/pgvectorscale, if POSTGRES_DSN is set),
--backend chroma (real Azure OpenAI + ChromaDB, if credentials work), or
--backend auto (tries postgres, then chroma, then sentence-transformers+faiss, then local).
"""
import os
import sys
import json
import argparse

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")))

from app.requirement_genie_bi.services.embeddings.store_factory import get_store
from app.requirement_genie_bi.services.eval.eval_harness import evaluate, load_golden

CHUNK_SIZES = [128, 64, 32]  # scaled-down analog of the spec's 512/256/128 (see docs/EVALUATION.md)


def main(kb_root, golden_path, out_path, k=5, store_prefix="Pharma_c", backend="local"):
    golden = load_golden(golden_path)
    rows = []
    for cs in CHUNK_SIZES:
        domain_dir = os.path.join(kb_root, f"{store_prefix}{cs}")
        try:
            store, backend_used = get_store(domain_dir, collection_name=f"{store_prefix}{cs}", prefer=backend)
        except Exception as e:
            print(f"skip {cs}: {e}")
            continue
        print(f"chunk_size={cs}: using backend={backend_used}")
        for use_rerank in (False, True):
            result = evaluate(store, golden, k=k, use_reranker=use_rerank)
            rows.append({"chunk_size": cs, "reranker": use_rerank, "backend": backend_used, **result["overall"]})

    rows.sort(key=lambda r: (r["chunk_size"], r["reranker"]))

    used_backends = sorted(set(r["backend"] for r in rows)) if rows else ["none"]
    lines = [
        "# Chunking + Reranking Experiment Results",
        "",
        f"Backend(s) actually used: {', '.join(used_backends)}. k={k}. Golden set: {len(golden)} questions.",
        "",
        "| Chunk Size | Reranker | Recall@K | Precision@K | MRR | NDCG@K | Avg Latency (ms) |",
        "|-----------:|:--------:|---------:|-------------:|----:|-------:|------------------:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['chunk_size']} | {'Yes' if r['reranker'] else 'No'} | "
            f"{r['recall@k']} | {r['precision@k']} | {r['mrr']} | {r['ndcg@k']} | {r['avg_latency_ms']} |"
        )

    if rows:
        best = max(rows, key=lambda r: (r["recall@k"] or 0, r["precision@k"] or 0))
        lines += [
            "",
            f"**Best on this run (by Recall@K then Precision@K): chunk_size={best['chunk_size']}, "
            f"reranker={'on' if best['reranker'] else 'off'}, backend={best['backend']} "
            f"(Recall@K={best['recall@k']}, Precision@K={best['precision@k']}, MRR={best['mrr']}).**",
        ]

    lines += [
        "",
        "These numbers were produced by an actual run of run_experiments.py, not estimated.",
    ]

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    with open(out_path.replace(".md", ".json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)

    print("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--kb-root", required=True)
    parser.add_argument("--golden", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--store-prefix", default="Pharma_c", help="Folder prefix under kb-root, e.g. 'Pharma_c' for Pharma_c128/")
    parser.add_argument("--backend", default="local", choices=["local", "postgres", "chroma", "st_faiss", "auto"])
    args = parser.parse_args()
    main(args.kb_root, args.golden, args.out, k=args.k, store_prefix=args.store_prefix, backend=args.backend)
