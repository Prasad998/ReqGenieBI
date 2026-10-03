# Interview Narrative

Uses the real numbers from the full 5,000-document pharma corpus run (local hashed-TF-IDF backend
— no LLM/network access in the build environment). Update the bracketed parts once you've re-run
against real Azure OpenAI or Sentence-Transformers embeddings.

> "I extended an existing FastAPI/LangChain requirement-generation system — RequirementGenie-BI —
> with a RAG query pipeline over a synthetic pharma DWH knowledge base: 5,000 documents (URS, FRS,
> BRD, SOP, technical design docs, data dictionaries, KPI sheets, and diagrams) across six subject
> areas (clinical operations, manufacturing, regulatory affairs, pharmacovigilance, quality
> assurance, supply chain), generated with cross-references between documents so multi-document
> questions have real, traceable answers.
>
> I built a 120-question golden evaluation set — 30 factual, 25 multi-document, 20 reasoning, 15
> precise-retrieval, 10 ambiguous, 10 unanswerable, 10 adversarial — grounded entirely in the
> generated corpus, no hand-written ground truth.
>
> I found that the system's retrieval module, `kb_enrichment.py`, was fully implemented but never
> called from the generation pipeline. Wiring it in surfaced a second bug: its own content filter
> was rejecting nearly every real snippet because it flagged any text containing the word 'from' as
> SQL-like. Fixed by requiring multiple SQL keywords to co-occur instead of matching one common
> English word.
>
> I ran the same chunking and reranking experiment at two different corpus sizes — first at 250
> documents, then at the full 5,000 — and got contradictory answers. At 250 documents, 64-token
> chunks won (Recall@5 = 0.532) and reranking helped ranking quality. At 5,000 documents, 128-token
> chunks won instead, Recall@5 dropped to 0.105, and reranking made results worse. I traced the drop
> to the actual retrieved chunks: at 5,000 documents there are hundreds of requirement statements
> sharing near-identical boilerplate phrasing, differing only in the specific named entity, and a
> purely lexical retriever increasingly can't tell them apart as that number grows. That's the
> evidence-based case for semantic embeddings over a lexical baseline at production scale — I
> measured the failure mode rather than assuming embeddings would be better.
>
> I built an abstention guardrail that refuses to answer when the top retrieval score is too low.
> Tuned on the 250-document corpus, it cleanly separated answerable from unanswerable questions.
> Re-measured on the 5,000-document corpus, the two score distributions started overlapping, and I
> reproduced a concrete false negative: a question about an entity that doesn't exist in the corpus
> scored above the threshold anyway, purely from generic phrase overlap with unrelated real
> documents, so the guardrail let it through instead of abstaining. I documented that as a real,
> open limitation rather than papering over it.
>
> I added a cache with a 12,800x speedup on repeated queries (29.86ms cold to 0.002ms warm at
> full corpus scale) and a set of guardrails (input validation, prompt-injection pattern
> detection, output-shape checks) that I tested directly — including confirming a real
> prompt-injection string gets rejected before it reaches generation.
>
> [Once you've run this against real Azure OpenAI or Sentence-Transformers + FAISS, and a live
> server under Locust load:]
> With semantic embeddings, Recall@5 improved from [X] to [Y] on the same 5,000-document corpus.
> Under a 50-user Locust load test, p95 latency was [X]ms with a [Y]% failure rate, and the
> bottleneck was [component]."

## Anticipated follow-up questions and where the honest answer lives

- **"Did you use a real vector database?"** — Built the full pipeline against a dependency-free
  local vector store, no network access available. The production path (Azure OpenAI embeddings +
  ChromaDB, or Sentence-Transformers + FAISS) is fully coded and auto-selected when reachable, but
  hasn't personally been run yet. Say this plainly — it's a stronger answer than pretending
  otherwise.
- **"Why did recall get worse instead of better as you scaled up?"** — This is the single most
  interesting result in the project, and worth leading with rather than hiding: it's direct
  evidence that a chosen technology (lexical TF-IDF) stopped being adequate at scale, discovered by
  actually measuring it at two sizes, not by assuming semantic embeddings are always better.
- **"Is your abstention guardrail reliable?"** — No, not fully, and I can point to the exact
  question and score that proves it (see `docs/EVALUATION.md`). That's a better answer than
  claiming it works.
- **"What would you do differently with more time?"** — Re-run the full experiment suite with real
  semantic embeddings to see if they recover the recall lost at scale; fix the 3 duplicate golden
  questions; replace the fixed abstention threshold with something relative to the score gap
  between top-1 and top-5 rather than an absolute cutoff; ship the full 5,000 raw files instead of
  a 459-document sample.
