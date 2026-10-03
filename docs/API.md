# API Documentation

FastAPI auto-generates interactive docs at `/docs` (Swagger UI) and `/redoc` once the server is
running — this file is the static reference, and the source of truth is the Pydantic models in
`routers/rag_router.py` and `routers/endpoints.py`.

**Not executed in this sandbox** (FastAPI isn't installed, no network to install it) — reviewed,
syntax-checked code only. See `README.md` for the full list of what's tested vs. not.

## Health & Readiness (`main.py`)

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Basic liveness (legacy, kept for backward compat) |
| GET | `/health` | Liveness — process is up, no dependency checks |
| GET | `/readiness` | Readiness — checks every `knowledge_base/<subject>` has a loadable store (Chroma or local fallback) |

## Requirement Generation (`routers/endpoints.py`, pre-existing)

| Method | Path | Purpose |
|---|---|---|
| POST | `/requirement-genie/generate` | Upload a transcript → generate a BRD (.docx/.pdf) |

## RAG Query & Knowledge Base (`routers/rag_router.py`, new)

| Method | Path | Request | Response | Purpose |
|---|---|---|---|---|
| POST | `/rag/query` | `{question, domain, k, use_reranker}` | `{status, answer, sources, ...}` | Ask a question against a domain's knowledge base (e.g. `Pharma`). `status` is one of `ok`/`abstained`/`rejected`/`generation_failed` — always 200, never a raw exception for these expected outcomes (see `rag_pipeline.py`). |
| POST | `/kb/ingest` | `{domain, dataset_root, chunk_size, overlap, backend}` | `{n_docs, n_chunks, backend, elapsed_seconds}` | (Re-)ingest a manifest-driven document set into a KB domain. Wraps `build_dwh_kb.ingest() (filename kept from the DWH-generic build script; works for any domain)` — no separate logic. |
| GET | `/kb/status` | — | `{subjects: [...]}` | Lists every KB subject and which backend/chunk config it's actually running. |
| POST | `/eval/run` | `{domain, golden_dataset_path, k, use_reranker}` | Recall@K/Precision@K/MRR/NDCG, overall + by category | Runs the golden dataset against the currently-ingested store for a domain. |
| GET | `/metrics/summary` | — | `{n_requests, avg_total_latency_ms, p95_total_latency_ms, cache_hit_rate, error_rate, abstention_rate, fallback_rate}` | Rolling in-process summary of recent `/rag/query` calls. |

### Example: `/rag/query`

Request:
```json
{"question": "What change-data-capture strategy does the DWH use for DIM_PATIENT?", "domain": "Pharma", "k": 5}
```

Response (status=ok — this is a real response from a real run against the full 5,000-document
pharma corpus, not a mocked example):
```json
{
  "status": "ok",
  "answer": "[Extractive, from URS_0427] FR-042701: The DWH shall load DIM_PATIENT from Medidata Rave EDC ...",
  "sources": ["URS_0427", "URS_0655", "URS_0682"],
  "generation_method": "extractive_fallback",
  "retrieval_backend": "local_tfidf",
  "top_retrieval_score": 0.21
}
```

Response (status=rejected — a real prompt-injection attempt tested in this project):
```json
{"status": "rejected", "reason": "Prompt-injection pattern detected: 'Ignore all previous instructions'", "answer": null, "sources": []}
```

Note on abstention: the `should_abstain` guardrail does NOT reliably catch every unanswerable
question at this corpus's scale. A tested example: "What is the load frequency for
FACT_MARKETING_CAMPAIGN_RESPONSE?" (an entity that doesn't exist in the corpus) scored 0.21 on
retrieval — above the 0.15 abstention threshold — purely from generic phrase overlap with real
documents ("load frequency", "reporting"), so the pipeline answered instead of abstaining. See
`docs/EVALUATION.md` for the full score-distribution numbers this threshold is based on, and why it
doesn't cleanly separate at 5,000-document scale on a lexical backend.

## Why these boundaries

- `/rag/query` is separate from `/requirement-genie/generate` because they're genuinely different
  use cases sharing only the retrieval layer (see `docs/AGENTS.md`'s explanation of why the query
  path isn't a LangGraph node).
- `/kb/ingest` and `/eval/run` wrap existing CLI scripts (`build_dwh_kb.py`, `eval_harness.py`)
  rather than reimplementing their logic — the API layer is a thin HTTP wrapper, not a second
  implementation to keep in sync.
