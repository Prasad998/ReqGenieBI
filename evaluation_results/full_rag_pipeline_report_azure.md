# Full RAG Pipeline Experiment Results (retrieval + generation + guardrails)

Context Relevance / Answer Correctness / Faithfulness are lexical-overlap proxies unless the Gen. Method(s) column shows 'llm' -- check that per row before trusting Faithfulness as a real signal (see module docstring).

| Configuration | Backend | Gen. Method(s) | Retrieval Recall | Context Relevance | Answer Correctness | Faithfulness |
|---|---|---|---:|---:|---:|---:|
| Baseline (128-token, no rerank) | chroma | llm | 0.1402 | 0.6689 | 0.1991 | 0.4056 |
| + Reranker (128-token, reranked) | chroma | llm | 0.0888 | 0.6425 | 0.1933 | 0.3729 |
| Final (128-token, no rerank -- best on this run) | chroma | llm | 0.1402 | 0.6689 | 0.1937 | 0.3885 |

Additional columns, computed alongside the table above:

| Configuration | NDCG@K | Answered OK | Rejected/Failed | Abstained-on-unanswerable |
|---|---:|---:|---:|---:|
| Baseline (128-token, no rerank) | 0.0974 | 107 | 3 | 0.1 |
| + Reranker (128-token, reranked) | 0.0629 | 107 | 3 | 0.1 |
| Final (128-token, no rerank -- best on this run) | 0.0974 | 107 | 3 | 0.1 |

**Caveat on the Retrieval Recall column:** it is averaged only over questions where the pipeline reached status='ok' (passed the abstention guardrail) -- not the same population as chunking_and_reranking_report.md's Recall@K (which scores all answerable questions regardless of guardrail outcome). Use chunking_and_reranking_report.md for pure retrieval comparisons; use this table for the generation-side columns it can't produce.

These numbers were produced by an actual run of run_full_rag_experiments.py -- not estimated or hand-written.