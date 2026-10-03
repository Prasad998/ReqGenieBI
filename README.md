# Pharma DWH Requirement Genie

This project extends an existing app called RequirementGenie-BI. The original app takes a workshop
transcript and turns it into a BRD document (Word/PDF). This extension adds a second capability:
answering questions against a knowledge base of data warehouse (DWH) requirement documents, using
retrieval-augmented generation (RAG), with guardrails, caching, and evaluation.

The knowledge base is built from a synthetic corpus modeled on a pharmaceutical company's internal
DWH program: clinical operations, manufacturing/GMP, regulatory affairs, pharmacovigilance, quality
assurance, and supply chain. The corpus, the evaluation questions, and the experiment results below
were generated and run in this build session. Numbers in this file are copied from actual output,
not written by hand.

## What is actually working vs. what is not

This was built in a sandbox with no internet access, and without FastAPI, ChromaDB, LangGraph,
FAISS, sentence-transformers, Redis, Kafka, or Locust installed. Some parts were run and tested.
Some parts were written but could not be run here.

**Run and tested in this session:**
- The corpus generator (`dataset_generator/`). Generated 5,000 documents (docx, xlsx, png) in
  about 110 seconds.
- The golden evaluation set generator. Produced 120 questions across 7 categories, all answers
  taken from generated document text, not written separately.
- A local vector store with no external dependencies (`services/embeddings/local_vector_store.py`).
  Used to actually ingest the corpus and run retrieval.
- The RAG query pipeline (`services/rag/rag_pipeline.py`): retrieve, rerank, guardrail checks,
  generate an answer, cache, log metrics. Tested with real questions, including one that should be
  rejected (prompt injection) and one the guardrail should catch as low-confidence.
- Guardrails (`services/guardrails/guardrails.py`): input validation, prompt-injection pattern
  check, confidence-based abstention, output-shape check. Has its own self-test
  (`python guardrails.py`).
- The evaluation scripts: retrieval-only metrics (Recall@K, Precision@K, MRR, NDCG) and full-pipeline
  metrics (adds Context Relevance, Answer Correctness, Faithfulness as lexical-overlap proxies,
  since there is no LLM available here to judge them properly).
- The cache (`services/cache/response_cache.py`), in-memory fallback path.
- The kb_enrichment retrieval fix (see "Bugs found" below).

**Written but not run** (needs a real environment — network, API keys, or installed packages):
- LangGraph agent orchestration (`services/agent_graph/`) for the BRD-generation pipeline.
- Sentence-Transformers + FAISS embedding backend (`services/embeddings/st_faiss_store.py`).
- The FastAPI endpoints (`routers/rag_router.py`) as an actual running server. The functions behind
  each endpoint were tested directly in Python; the HTTP layer itself was not.
- Kafka producer/consumer for async ingestion (`services/streaming/kafka_ingestion.py`).
- The Redis path of the cache (the in-memory fallback path was tested).
- Locust load test file, Dockerfile, docker-compose.yml.

## What the numbers actually say

This project was evaluated twice: once against a smaller 250-document test corpus, then against
the full 5,000-document target. The two runs gave different answers, and that difference is the
main finding worth reading if you only read one section of this file.

- At 250 documents, retrieval Recall@5 was 0.53, and 64-token chunks worked best.
- At 5,000 documents, retrieval Recall@5 dropped to about 0.10, and 128-token chunks worked best
  instead.
- The reason, checked against the actual retrieved text: many generated requirement documents use
  the same sentence template ("The DWH shall load X from Y using a Z change-data strategy...") and
  differ only in the specific table/system name. With 250 documents there is not much of this
  overlap. With 5,000 documents there is a lot of it, and a keyword-based retriever (this project's
  fallback, since no embedding model was reachable) increasingly cannot tell the documents apart.
- This is presented as the actual reason to use semantic embeddings instead of keyword matching at
  this scale — not assumed in advance, but observed by running the same method at two sizes.
- A related problem: the guardrail that should refuse to answer low-confidence questions was tuned
  on the 250-document scores and worked there. At 5,000 documents, the score gap between answerable
  and unanswerable questions shrank and started to overlap. A specific unanswerable question was
  tested and it was NOT caught by the guardrail — its score was high enough to pass, for the same
  reason above (shared wording with real documents about unrelated topics). This is recorded in
  `docs/EVALUATION.md`, not hidden.
- Reranking (a simple keyword-overlap reranker, since no real reranker model was reachable) helped
  ranking order slightly at the smaller scale but made results worse at the larger scale.

Full tables are in `evaluation_results/` and `docs/EVALUATION.md`.

## Bugs found while building this

- `kb_enrichment.py` (in the original app) fully implements retrieval from the knowledge base, but
  was never called anywhere in the pipeline. Fixed by wiring it into `main_pipeline.py` and
  `brd_assembler.py`.
- Once wired in and tested for the first time, `kb_enrichment.py`'s own content filter turned out
  to reject almost every real result, because it treated any text containing the word "from" as
  SQL and threw it away. Fixed by requiring more than one SQL keyword to appear together before
  rejecting a snippet.
- The golden-question generator, in an early version, sometimes listed the same document twice as
  two different "sources" for an ambiguous question. Fixed by requiring the two sources to come
  from different projects.

## About the 5,000-document corpus in this zip

The full corpus was generated (5,000 files, 140MB) and used for all the numbers above. Shipping all
140MB was not practical, so this zip contains 459 of the 5,000 files — every document cited by the
120 golden questions is included, plus a proportional sample across every document type. The full
list of all 5,000 documents is still in `synthetic_enterprise_dataset/metadata/manifest.csv`. Run
the generator yourself to get the rest:

```bash
cd dataset_generator
python3 generate_corpus.py            # about 110 seconds, same output every time (seed=42)
python3 generate_golden_dataset.py    # rebuilds the 120-question set from the corpus
```

See `synthetic_enterprise_dataset/SAMPLE_NOTE.md` for detail.

## How to run this

```bash
cd backend
cp .env.example .env    # fill in Azure OpenAI credentials, or leave blank to use the local fallback
pip install -r app/requirements.txt
```

Ingest the corpus into a local vector store (no API key needed):
```bash
python app/requirement_genie_bi/services/ingest/build_dwh_kb.py --chunk-size 128 --overlap 16
```

Ask a question, without needing a running server:
```bash
python -c "
from app.requirement_genie_bi.services.embeddings.local_vector_store import LocalTfidfStore
from app.requirement_genie_bi.services.rag.rag_pipeline import answer_query
store = LocalTfidfStore.load('app/requirement_genie_bi/knowledge_base/Pharma/local_store')
print(answer_query('What is the load frequency for DIM_PATIENT?', store, backend_name='local_tfidf'))
"
```

Or start the API server (untested here, needs FastAPI installed):
```bash
uvicorn app.requirement_genie_bi.main:app --reload
curl -X POST http://localhost:8000/rag/query -H "Content-Type: application/json" \
  -d '{"question": "What is the load frequency for DIM_PATIENT?", "domain": "Pharma"}'
```

Re-run the evaluation (see `synthetic_enterprise_dataset/SAMPLE_NOTE.md` for the full sequence,
including rebuilding the 3 chunk-size stores that were not shipped in this zip to save space):
```bash
python app/requirement_genie_bi/services/eval/run_experiments.py \
  --kb-root ../../experiments/chunking_stores --store-prefix Pharma_c \
  --golden ../../synthetic_enterprise_dataset/evaluation/golden_120.json \
  --out ../../evaluation_results/chunking_and_reranking_report.md
```

## Directory layout

```
backend/app/requirement_genie_bi/
  main.py                    FastAPI app (health, readiness, routers)
  routers/rag_router.py      /rag/query, /kb/ingest, /kb/status, /eval/run, /metrics/summary
  services/
    kb_enrichment.py         retrieval, now wired into the pipeline (was not before)
    brd_assembler.py         BRD assembly, now merges retrieved snippets in
    main_pipeline.py         transcript -> BRD, now includes a retrieval step
    agent_graph/             LangGraph nodes for the BRD pipeline (not run here)
    rag/                     the actual question-answering pipeline
    guardrails/              input/injection/abstention/output checks (tested)
    observability/           per-request metrics logging
    embeddings/              local TF-IDF store, Sentence-Transformers+FAISS (not run), reranker
    eval/                    metrics, retrieval-only and full-pipeline evaluation scripts
    cache/                   Redis / in-memory cache (in-memory path tested)
    streaming/               Kafka producer/consumer (not run)
    ingest/                  chunking, document text extraction, corpus ingestion script

dataset_generator/           corpus + golden dataset generator, reusable
synthetic_enterprise_dataset/  the corpus (sampled, see SAMPLE_NOTE.md) and golden_120.json
experiments/chunking_stores/  the 3 chunk-size variants used for the chunking experiment
evaluation_results/          actual output from the evaluation runs, as files

docs/
  ARCHITECTURE.md            what changed and why, gap analysis
  AGENTS.md                  each agent/component: purpose, input, output, why it is or isn't an agent
  API.md                     endpoint reference
  EVALUATION.md               full numbers and the scale-dependent findings above
  INTERVIEW_NARRATIVE.md      a written-out version of the same findings, for talking through out loud
```

## What is not done

- No LLM was reachable, so answer generation falls back to returning the most relevant retrieved
  text directly (with a citation) instead of writing a new sentence. Answer-quality metrics
  (Context Relevance, Answer Correctness, Faithfulness) are lexical-overlap approximations, not
  scored by an LLM judge.
- Semantic embeddings (Sentence-Transformers+FAISS or Azure OpenAI+ChromaDB) were never actually
  run, only coded. The recall-drop finding above says they are probably needed; it does not prove
  by how much they would help, since that has not been measured.
- No live server was started, so the FastAPI endpoints, Locust load test, and Docker setup are
  unverified code, not tested code.
- The abstention guardrail threshold is a fixed number tuned on limited data. See the "What the
  numbers actually say" section above.
