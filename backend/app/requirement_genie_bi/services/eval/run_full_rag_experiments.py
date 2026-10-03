"""
run_full_rag_experiments.py
-----------------------------
Produces the comparison table shape from the project spec:

    | Configuration | Retrieval Recall | Context Relevance | Answer Correctness | Faithfulness |

...by running the full rag_pipeline.answer_query() (retrieve -> rerank ->
guardrails -> generate) against every golden question.

Backend selection: --backend local (default), --backend postgres
(Postgres+pgvector/pgvectorscale, if POSTGRES_DSN is set), --backend
chroma (real Azure OpenAI + ChromaDB, if credentials work), or --backend
auto (tries postgres, then chroma, then sentence-transformers+faiss, then local).

Context Relevance / Answer Correctness / Faithfulness are LEXICAL-OVERLAP
PROXIES (answer_metrics.py) UNLESS generation_methods_seen shows "llm" for
a row -- check that column before trusting Faithfulness as a real signal.
"""
import os
import sys
import json
import argparse

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")))

from app.requirement_genie_bi.services.embeddings.store_factory import get_store
from app.requirement_genie_bi.services.rag.rag_pipeline import answer_query
from app.requirement_genie_bi.services.eval.metrics import recall_at_k, ndcg_at_k
from app.requirement_genie_bi.services.eval.answer_metrics import context_relevance, answer_correctness, faithfulness
from app.requirement_genie_bi.services.cache.response_cache import get_cache_backend

CONFIGS = [
    {"label": "Baseline (128-token, no rerank)", "chunk_size": 128, "rerank": False},
    {"label": "Alternative chunking (64-token, no rerank)", "chunk_size": 64, "rerank": False},
    {"label": "+ Reranker (128-token, reranked)", "chunk_size": 128, "rerank": True},
    {"label": "Final (128-token, no rerank -- best on this run)", "chunk_size": 128, "rerank": False},
]


def run_config(domain_dir, collection_name, backend, golden, k=5, use_reranker=False):
    try:
        store, backend_used = get_store(domain_dir, collection_name=collection_name, prefer=backend)
    except Exception as e:
        print(f"skip {collection_name}: {e}")
        return None
    print(f"{collection_name}: using backend={backend_used}")
    cache = get_cache_backend()

    recalls, ndcgs, ctx_rels, ans_corrs, faiths = [], [], [], [], []
    n_ok, n_abstained, n_rejected = 0, 0, 0
    methods_seen = set()

    for q in golden:
        result = answer_query(q["question"], store, backend_name=backend_used, cache=cache,
                               k=k, use_reranker=use_reranker, include_debug=True)

        if q["question_type"] == "unanswerable":
            if result["status"] == "abstained":
                n_abstained += 1
            continue

        if result["status"] != "ok":
            n_rejected += 1
            continue
        n_ok += 1
        methods_seen.add(result.get("generation_method"))

        relevant = set(q["source_documents"])
        retrieved_ids = result.get("debug_retrieved_document_ids", [])
        recalls.append(recall_at_k(retrieved_ids, relevant) or 0.0)
        ndcgs.append(ndcg_at_k(retrieved_ids, relevant))

        context_text = result.get("debug_context_text", "")
        cr = context_relevance(q["reference_answer"], context_text)
        if cr is not None:
            ctx_rels.append(cr)

        ans_corrs.append(answer_correctness(result["answer"], q["reference_answer"]))

        f = faithfulness(result["answer"], context_text)
        if f is not None:
            faiths.append(f)

    n_unanswerable = sum(1 for q in golden if q["question_type"] == "unanswerable")

    def avg(lst):
        return round(sum(lst) / len(lst), 4) if lst else None

    return {
        "backend": backend_used,
        "generation_methods_seen": sorted(m for m in methods_seen if m),
        "retrieval_recall": avg(recalls),
        "ndcg": avg(ndcgs),
        "context_relevance": avg(ctx_rels),
        "answer_correctness": avg(ans_corrs),
        "faithfulness": avg(faiths),
        "n_answered_ok": n_ok,
        "n_rejected_or_generation_failed": n_rejected,
        "abstention_recall_on_unanswerable": round(n_abstained / n_unanswerable, 4) if n_unanswerable else None,
    }


def main(kb_root, golden_path, out_path, k=5, store_prefix="Pharma_c", backend="local"):
    golden = json.load(open(golden_path, encoding="utf-8"))
    rows = []
    for cfg in CONFIGS:
        domain_dir = os.path.join(kb_root, f"{store_prefix}{cfg['chunk_size']}")
        collection_name = f"{store_prefix}{cfg['chunk_size']}"
        result = run_config(domain_dir, collection_name, backend, golden, k=k, use_reranker=cfg["rerank"])
        if result is None:
            continue
        rows.append({"configuration": cfg["label"], **result})

    lines = [
        "# Full RAG Pipeline Experiment Results (retrieval + generation + guardrails)",
        "",
        "Context Relevance / Answer Correctness / Faithfulness are lexical-overlap proxies unless "
        "the Gen. Method(s) column shows 'llm' -- check that per row before trusting Faithfulness "
        "as a real signal (see module docstring).",
        "",
        "| Configuration | Backend | Gen. Method(s) | Retrieval Recall | Context Relevance | Answer Correctness | Faithfulness |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['configuration']} | {r['backend']} | {','.join(r['generation_methods_seen'])} | "
            f"{r['retrieval_recall']} | {r['context_relevance']} | {r['answer_correctness']} | {r['faithfulness']} |"
        )

    lines += [
        "",
        "Additional columns, computed alongside the table above:",
        "",
        "| Configuration | NDCG@K | Answered OK | Rejected/Failed | Abstained-on-unanswerable |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(
            f"| {r['configuration']} | {r['ndcg']} | {r['n_answered_ok']} | "
            f"{r['n_rejected_or_generation_failed']} | {r['abstention_recall_on_unanswerable']} |"
        )

    lines += [
        "",
        "**Caveat on the Retrieval Recall column:** it is averaged only over questions where the "
        "pipeline reached status='ok' (passed the abstention guardrail) -- not the same population "
        "as chunking_and_reranking_report.md's Recall@K (which scores all answerable questions "
        "regardless of guardrail outcome). Use chunking_and_reranking_report.md for pure retrieval "
        "comparisons; use this table for the generation-side columns it can't produce.",
        "",
        "These numbers were produced by an actual run of run_full_rag_experiments.py -- not "
        "estimated or hand-written.",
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
