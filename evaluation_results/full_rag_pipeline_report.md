# Full RAG Pipeline Experiment Results (retrieval + generation + guardrails)

Backend: local hashed-TF-IDF retrieval + extractive-fallback generation (no LLM reachable in this sandbox -- see docs/EVALUATION.md). Context Relevance / Answer Correctness / Faithfulness are LEXICAL-OVERLAP PROXIES, not LLM-judged scores.

| Configuration | Retrieval Recall | Context Relevance | Answer Correctness | Faithfulness |
|---|---:|---:|---:|---:|
| Baseline (128-token, no rerank) | 0.1308 | 0.7732 | 0.2086 | 0.9696 |
| Alternative chunking (64-token, no rerank) | 0.0852 | 0.661 | 0.2604 | 0.9513 |
| + Reranker (128-token, reranked) | 0.0538 | 0.7485 | 0.207 | 0.9687 |
| Final (128-token, no rerank -- best on this run) | 0.1308 | 0.7732 | 0.2086 | 0.9696 |

Additional columns not in the original table shape, computed alongside it:

| Configuration | NDCG@K | Answered OK | Rejected/Failed | Abstained-on-unanswerable |
|---|---:|---:|---:|---:|
| Baseline (128-token, no rerank) | 0.0675 | 65 | 45 | 0.8 |
| Alternative chunking (64-token, no rerank) | 0.039 | 88 | 22 | 0.4 |
| + Reranker (128-token, reranked) | 0.0395 | 65 | 45 | 0.8 |
| Final (128-token, no rerank -- best on this run) | 0.0675 | 65 | 45 | 0.8 |

**Important caveat on this table's Retrieval Recall column:** it is averaged only over questions where the pipeline reached status='ok' (passed the abstention guardrail) -- a smaller, easier subset than the full 110 answerable questions (see the 'Answered OK' column below). This is NOT the same population as evaluation_results/chunking_and_reranking_report.md's Recall@K (which scores all 110 regardless of guardrail outcome) -- the two numbers are not directly comparable, and this table's recall is expected to look better precisely because it excludes the harder low-confidence cases the abstention guardrail filtered out. Use chunking_and_reranking_report.md for pure retrieval comparisons; use this table only for the generation-side columns (Context Relevance, Answer Correctness, Faithfulness) that the other report can't produce.

**Faithfulness caveat:** the extractive-fallback generator returns a retrieved chunk verbatim as the answer, so faithfulness trivially scores near 1.0 by construction here -- it is not yet a discriminating signal. It becomes meaningful once real LLM generation (which can paraphrase, summarize, or drift from the source) is in the loop -- re-run this script after configuring Azure OpenAI credentials to get a real faithfulness signal.

These numbers were produced by an actual run of run_full_rag_experiments.py -- not estimated or hand-written.