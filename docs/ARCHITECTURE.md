# Architecture & Technology Decisions

**Note on domain:** this project's knowledge base and synthetic corpus target a pharmaceutical
company's internal data warehouse (subject areas: clinical operations, manufacturing/GMP,
regulatory affairs, pharmacovigilance, quality assurance, supply chain). Earlier in this project's
history the same architecture was built and tested against a generic (non-pharma) 250-document
corpus first, then rebuilt against the full 5,000-document pharma target — the code in
`services/` is domain-agnostic; only `dataset_generator/domain_pools.py` and the knowledge-base
folder name (`knowledge_base/Pharma`) are pharma-specific. Swapping domains again means editing
that one file.

## 1. What existed before this extension

RequirementGenie-BI is a FastAPI + React app that turns an uploaded workshop transcript into a
BRD (.docx/.pdf), via:
```
Transcript -> transcript_preprocessing.py (LLM extracts fixed-schema sections)
           -> brd_assembler.py (pass-through JSON assembly)
           -> docx_generator.py -> pdf_generator.py
```
It already had a per-domain ChromaDB knowledge base (`knowledge_base/Sales`, `Marketting`,
`Finance`, `CallTranscripts`) and a fully-implemented retrieval module, `kb_enrichment.py`, that
was **never called** from the pipeline — a real, verifiable gap (see §3).

## 2. What this extension adds, and why each piece is justified

| Addition | Problem it solves | Why this technology |
|---|---|---|
| `services/embeddings/local_vector_store.py` | Retrieval needs *some* backend to run/test without network/Azure access | Hashed TF-IDF is dependency-free and deterministic — chosen explicitly as a *last-resort fallback*, not a semantic-quality claim. |
| `services/embeddings/st_faiss_store.py` | Azure OpenAI embeddings cost money/latency per call; the target narrative explicitly names Sentence-Transformers + FAISS | A locally-hosted embedding model removes the per-call API dependency; FAISS scales past the point a local TF-IDF store reasonably could. **Untested here** (no network for model weights) — sits as the middle tier between Chroma (prod) and local TF-IDF (last resort) in `store_factory.py`. |
| `services/rag/rag_pipeline.py` + `answer_generator.py` | There was no actual question-answering path — only document *generation*. The golden dataset is Q&A-shaped and had nothing real to evaluate against for answer quality | A plain function (not a graph — see `docs/AGENTS.md` for why), because the branching here (abstain-or-not) doesn't justify graph machinery |
| `services/guardrails/guardrails.py` | Spec explicitly asks for invalid-input/injection/abstention/malformed-output guardrails; none existed | Pure, dependency-free functions — always available regardless of which backend is reachable. Self-tested (see `python guardrails.py`). |
| `services/observability/metrics.py` | Spec asks for latency/token/retrieval-score/cache/error tracking; only scattered log lines existed | A small structured-JSON-log + in-memory rolling summary — deliberately not a full Prometheus setup, since that's not justified at this scale yet |
| `services/eval/answer_metrics.py` | The eval table was missing Context Relevance / Answer Correctness / Faithfulness entirely (no generation step to measure) | Lexical-overlap proxies, explicitly labeled as such — real, computed numbers, weaker evidence than an LLM judge would give |
| `services/ingest/chunking.py` | The spec requires comparing chunk sizes empirically | A configurable token chunker separate from the existing char-based docx chunker, so the BRD-generation path is unaffected |
| `services/embeddings/reranker.py` | Test whether a second-stage reranker improves ordering | Lexical (exact-token-overlap) reranker — a genuine, different signal from the first-pass cosine score, standing in for a cross-encoder model this sandbox couldn't download |
| `services/agent_graph/` (LangGraph) | The existing BRD pipeline is a straight-line function chain with **no validation step and no conditional behavior** — the kb_enrichment gap existed *because* nothing forced retrieval output to be checked before use | A graph gives an explicit validate→retry edge and a per-node testable unit, which a chain of function calls doesn't |
| `services/cache/response_cache.py` | Repeated queries/documents shouldn't re-pay retrieval cost | Redis when configured; in-memory TTL cache otherwise — measured against the full 5,000-doc corpus: ~12,800x speedup on repeated queries (29.86ms cold to 0.002ms warm; see EVALUATION.md) |
| `services/streaming/kafka_ingestion.py` | Document ingestion (extract→chunk→embed→index) is the slowest, most failure-prone stage, and today blocks the upload request with no retry queue | Kafka gives a retry/backoff mechanism via consumer redelivery instead of a bespoke retry loop. Scoped to ingestion only — **not** added to the query path, since that would only add latency there |
| `routers/rag_router.py` | Spec explicitly wants clean APIs for ingestion/query/eval, not just CLI scripts | Thin FastAPI wrapper over the same functions the CLI scripts call — no duplicated logic. **Untested here** (FastAPI not installed) — but every function it calls was tested directly. |
| `locustfile.py` | Need real p50/p95/p99 numbers to answer "what happens under load" | Locust per the spec's exact parameters (50 users, 5/sec spawn, 2 min) |
| `Dockerfile` / `docker-compose.yml` | Spec explicitly lists Docker support under production readiness; none existed | Standard slim-Python image + Redis (+ optional Kafka via a compose profile). **Untested here** (no Docker daemon/network in this sandbox) |

## 3. The concrete gap that was found and fixed

**Before:** `kb_enrichment.py` loaded every domain's Chroma store and ran similarity search to pull
"enterprise-standard BRD language" — fully implemented, well-documented, completely disconnected.
`brd_assembler.assemble_brd()` only ever consumed `sections` from `transcript_preprocessing`; the
`kb_enriched_sections` parameter described in its own docstring didn't exist as an actual parameter.

**Fix:**
- `main_pipeline.py` now has an explicit `kb_enrichment` stage between preprocessing and assembly,
  wrapped so a retrieval failure degrades to "no snippets" rather than breaking generation.
- `brd_assembler.assemble_brd()` now accepts `kb_enriched` and merges it in as
  `<section>__kb_reference` — additive, not a rewrite of the transcript-derived content (keeping the
  module's own "no reasoning, no rewriting" contract).
- `kb_enrichment.load_kb_stores()` now falls back per-subject to a local store when Chroma/Azure
  aren't reachable, instead of returning nothing.

**A second, real bug this surfaced:** the very first time `enrich_sections_with_kb()` was actually
exercised end-to-end (smoke-tested against the new local store in this session), it returned **zero
snippets for every section**. The cause: `similarity_search_all()`'s SQL-injection guard rejected any
snippet containing the single word **"from"** — which also matches ordinary sentences like *"load X
**from** Salesforce CRM"*, so it was silently discarding effectively all real content. This function
had never run end-to-end before (nothing called it), so the bug was invisible. Fixed by requiring
≥2 distinct SQL keywords to co-occur before rejecting a snippet, and confirmed fixed with a real
before/after test (see the smoke-test transcript in this session's history).

## 4. Chunk-size and reranking decisions (measured twice, at two different scales)

The spec's reference chunk sizes (512/256/128 tokens) assume long source documents. This corpus's
generated documents average **~85 words** each (concise, single-purpose requirement statements), so
512/256-token chunks never split a document at all. The experiment was rescoped to
**128/64/32 tokens** (see `docs/EVALUATION.md` for the full results).

This project was evaluated twice, at two different corpus sizes, and the two runs disagree:

- **At 250 documents**, 64-token chunks won (Recall@5=0.532), and reranking improved MRR but not
  recall/precision.
- **At the full 5,000 documents**, 128-token chunks won instead (Recall@5=0.105 — much lower
  overall, see below), and reranking made results *worse*, not better.

**Why recall dropped so much between the two runs:** checked directly against the retrieved
chunks, not assumed — at 5,000 documents there are hundreds of near-duplicate-phrased requirement
statements (the same "The DWH shall load X from Y using a Z change-data strategy..." template,
differing only in the named entity), and a purely lexical retriever increasingly can't tell them
apart as that number grows. This is the actual, measured case for semantic embeddings over the
lexical fallback at production scale — not a justification written before running anything.

**Decision:** ship 128-token chunking, no reranker, as the current default — because that's what
the 5,000-document run says to do, even though it contradicts the earlier 250-document run's
conclusion. Re-run both experiments again once Sentence-Transformers+FAISS or Azure OpenAI
embeddings are reachable; the expectation is that semantic embeddings narrow the gap between the
two corpus sizes, but that's a prediction, not yet a result.

## 5. Remaining gap analysis (updated after the second pass)

| Capability | First pass | After this second pass |
|---|---|---|
| KB retrieval → generation (BRD path) | Built but disconnected | Wired in, smoke-tested, one real bug fixed |
| **Question-answering RAG pipeline** | **Did not exist at all** — only document generation existed | **Built and tested end-to-end** (`services/rag/`) — real retrieve→rerank→guardrail→generate flow, including a real abstention and a real injection rejection |
| Agent orchestration (BRD path) | Deps installed (`crewai`/`pyautogen`/`pydantic-ai`), unused | LangGraph graph written (untested — see README) |
| Sentence-Transformers + FAISS | Not present at all, despite being named in the target narrative | Written (`st_faiss_store.py`), wired as a real tier in `store_factory.py`, untested (no network for model weights) |
| Guardrails | None | Input validation, prompt-injection detection, abstention, output-shape check — all self-tested |
| Observability | Scattered log lines | Structured per-request `RequestMetrics` + rolling summary — tested |
| DWH domain coverage | None | Full 5,000-document synthetic pharma corpus (see `docs/EVALUATION.md`), local vector store, real ingestion pipeline |
| Retrieval evaluation | None | 120-question golden set + real Recall/Precision/MRR/**NDCG** numbers |
| Answer-quality evaluation | **None — table had 3 of 4 columns unfillable** | Context Relevance / Answer Correctness / Faithfulness proxies, actually computed (`full_rag_pipeline_report.md`) |
| Chunking/reranking experiments | None | Real 6-way retrieval comparison + full-pipeline comparison |
| Caching | None | Redis/in-memory abstraction, real benchmark (in-memory path), wired into the query pipeline |
| Async ingestion | None | Kafka producer/consumer written (untested) |
| API endpoints | Only BRD generation | Added `/rag/query`, `/kb/ingest`, `/kb/status`, `/eval/run`, `/metrics/summary`, `/health`, `/readiness` (router code untested — FastAPI not installed here — but the logic underneath every endpoint was tested directly) |
| Load testing | None | Locust file written (untested — no live server/broker in this sandbox) |
| Docker | **None** | Dockerfile + docker-compose.yml written (untested — no Docker daemon/network here) |
| Production embeddings | N/A | Not exercised (no network) — code path exists and is preferred automatically when Azure creds + `langchain-chroma` are present |

## 6. Known limitations to fix next

- 3 of the 120 golden questions share identical wording with another question (template collision
  in the "ambiguous" category generator) — doesn't affect grounding correctness, but slightly
  understates true unique-question coverage. Easy fix: append a disambiguating suffix in
  `generate_golden_dataset.py`.
- A related bug WAS found and fixed in that same generator: an early version picked two "source
  documents" for a cross-project ambiguous question without checking they were actually different
  documents, occasionally citing the same document twice. Fixed by picking one fact per distinct
  project. See `docs/EVALUATION.md` for detail.
- The abstention guardrail's fixed 0.15 score threshold, tuned on the 250-document corpus, no
  longer cleanly separates answerable from unanswerable questions at 5,000-document scale (the two
  score distributions now overlap) — confirmed with a real false-negative example in
  `docs/EVALUATION.md`. This is the same underlying problem as the recall drop in §4: more
  documents, more accidental lexical overlap. Needs either a smarter threshold (e.g. relative to
  the score gap between top-1 and top-5, not an absolute cutoff) or a semantic backend.
- The image "documents" in the corpus are captioned, not OCR'd (no OCR available offline) — their
  indexed text is the manifest title, matching the existing project's `ImageIngestor` pattern of not
  doing OCR either. Swap in real OCR/vision captioning before relying on in-image text being
  searchable.
- The LangGraph `validate_node`'s retry loop re-runs the same deterministic extraction on failure
  (no LLM-based repair step), so a retry currently can't change the outcome. A `repair_node` that
  re-prompts the LLM with the specific validation errors is the natural next extension.
- The shipped zip contains a 459-document sample of the full 5,000-document corpus (raw file size),
  not all 5,000 files. The generator is deterministic (seed=42) and reproduces the full corpus in
  about 110 seconds — see `synthetic_enterprise_dataset/SAMPLE_NOTE.md`.
- `full_rag_pipeline_report.md`'s Retrieval Recall column is computed over a different (guardrail-
  filtered) subset of questions than `chunking_and_reranking_report.md`'s — the two are not
  directly comparable; see the caveat printed in that report itself.
- Faithfulness currently scores near-1.0 for every configuration because the tested generation path
  is the extractive fallback (the answer literally IS a context chunk). It only becomes a
  discriminating metric once real LLM generation is measured.
- `opentelemetry-instrumentation-fastapi` is already listed in the original `requirements.txt` but
  was never wired up — `services/observability/metrics.py` is a lightweight, dependency-free
  alternative built for this sandbox's constraints. Wiring real OTel spans through the existing
  dependency is a reasonable next step once running in an environment where that's exercised.
