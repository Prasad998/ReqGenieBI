# Agent & Component Documentation

Two separate orchestration paths exist in this system, and they're kept separate deliberately:

1. **`services/agent_graph/` (LangGraph)** — orchestrates the transcript → BRD *generation*
   pipeline, which has real branching (a validate → retry loop).
2. **`services/rag/rag_pipeline.py` (plain function)** — orchestrates the question → answer
   *query* pipeline, which is a straight line with one conditional (abstain or don't) — not
   complex enough to justify a graph. See "Why not LangGraph for the query pipeline?" at the
   bottom of this doc.

Every component below follows the same template so the "why an agent" question always has a
concrete, comparable answer.

---

## 1. `classify_node` (agent_graph)

- **Why it exists:** Real systems need to route different transcript types to different output
  schemas eventually (URS vs. FRS vs. BRD vs. SOP). This node exists now, as a no-op pass-through,
  specifically so that future routing logic is a change to *this node only* — not a rewrite of
  `main_pipeline.py`'s control flow.
- **Responsibility:** Decide which document-type schema this transcript should be generated into.
- **Input:** `PipelineState` with `domain` set.
- **Output:** `{"doc_type": "BRD"}` (currently always BRD — the only type this project generates).
- **Tools/access:** None — pure logic, no external calls.
- **Why an agent, not a function:** Arguably overkill *today* since it's a constant. Kept as a
  graph node anyway because the alternative (an `if/elif` chain added directly into
  `main_pipeline.py` later) is exactly the kind of ad-hoc branching that made the retrieval gap
  (see `docs/ARCHITECTURE.md` §3) hard to notice in the first place.

## 2. `preprocess_node` (agent_graph)

- **Why it exists:** Wraps the existing, unchanged `transcript_preprocessing.py` LLM extraction
  step as a graph node so it participates in the validate/retry loop.
- **Responsibility:** Turn a raw transcript into the fixed-schema `sections` dict.
- **Input:** `PipelineState.transcript_path`.
- **Output:** `{"sections": {...}}`.
- **Tools/access:** Azure OpenAI chat completion (via `get_azure_llm()`), the transcript file.
- **Why an agent:** This is the node the retry edge loops back to. It needs to be a distinct,
  re-invokable unit for that loop to mean anything — a bare function call inlined into
  `main_pipeline.py` couldn't be the target of a conditional edge.

## 3. `retrieve_node` (agent_graph) — the Retrieval Agent

- **Why it exists:** This is the fix for the concrete gap found in this project (`kb_enrichment.py`
  was built but never called). Making it an explicit node — rather than a function call
  `brd_assembler.py` might or might not remember to make — is what prevents that class of bug from
  recurring.
- **Responsibility:** Pull relevant prior-BRD language from the knowledge base for each transcript
  section.
- **Input:** `PipelineState.sections`.
- **Output:** `{"kb_enriched": {...}, "retrieval_backend": "chroma"|"local_tfidf"|"none"}`.
- **Tools/access:** `kb_enrichment.enrich_sections_with_kb()` → a vector store (Chroma+Azure, or the
  local TF-IDF fallback via `store_factory.py`).
- **Why an agent:** Needs to fail independently without failing the whole pipeline (wrapped in its
  own try/except, degrading to empty enrichment) — a property that's natural for a graph node with
  its own error boundary, awkward to bolt onto an inline function call.

## 4. `generate_node` (agent_graph)

- **Why it exists:** Wraps `brd_assembler.assemble_brd()`, now with the retrieval gap closed (see
  `docs/ARCHITECTURE.md`).
- **Responsibility:** Merge `sections` + `kb_enriched` into the final BRD JSON.
- **Input:** `PipelineState.sections`, `.kb_enriched`, `.client_name/.project_name/.domain`.
- **Output:** `{"brd_json": {...}}`.
- **Tools/access:** None beyond in-memory dict assembly (no LLM call here by design — this module's
  own contract is "no reasoning, no rewriting").
- **Why an agent:** Mostly for uniformity with its neighbors in the graph; the real justification
  for graph membership is that its OUTPUT is what `validate_node` checks next.

## 5. `validate_node` (agent_graph) — the Guardrail/Verification Agent

- **Why it exists:** The pipeline had **zero validation** before this project — a BRD with empty
  required sections would ship silently. This is the first checkpoint that exists.
- **Responsibility:** Confirm the assembled BRD has non-empty content in the sections that matter
  (`project_background`, `project_scope`, `business_requirements`).
- **Input:** `PipelineState.brd_json`.
- **Output:** `{"validation_passed": bool, "validation_errors": [...]}`.
- **Tools/access:** None — pure checks against the assembled dict.
- **Why an agent:** This node's output feeds a **conditional edge** (`route_after_validate`) — the
  one piece of real branching in this whole pipeline, and the actual reason this is a graph and not
  a chain. A function-chain pipeline has no natural place to say "go back and redo step 2."

## 6. `rag_pipeline.answer_query()` — the Query-Time RAG Agent (not a graph — see below)

- **Why it exists:** THE missing piece from the first draft of this project: an actual
  question-answering path, separate from BRD generation, that the 120-question golden dataset is
  actually designed to test.
- **Responsibility:** Take a natural-language question, retrieve context, optionally rerank, apply
  guardrails, generate a cited answer.
- **Input:** `question: str`, a retrieval `store`, cache backend, k/reranker config.
- **Output:** `{"status": "ok"|"abstained"|"rejected"|"generation_failed", "answer": str|None,
  "sources": [...], ...}`.
- **Tools/access:** `guardrails.py` (input validation, prompt-injection detection, abstention),
  `answer_generator.py` (Azure LLM or extractive fallback), `reranker.py`, `response_cache.py`,
  `observability/metrics.py`.
- **Why a plain function, not an agent/graph:** There is exactly one conditional branch here
  (abstain vs. proceed), expressed as a single `if`. A `StateGraph` with one conditional edge adds
  import/compile overhead and an extra abstraction layer for no behavioral benefit over an `if`
  statement — this is the "don't add agents merely to claim multi-agent architecture" principle
  from the project spec, applied to itself. If a future version adds a real repair/retry loop
  (e.g., "generation failed validation, try again with a different context window"), *that's* the
  point where converting this to a graph node would be justified, the same way `validate_node`'s
  retry loop justified the BRD pipeline's graph.

## 7. `guardrails.py` — Guardrail/Safety Checks (tool, not an agent)

- **Why it exists:** The project spec explicitly lists guardrails for invalid input, prompt
  injection, unsupported questions, and missing context — none of which existed before this pass.
- **Responsibility:** Four independent pure-function checks: `validate_input`,
  `detect_prompt_injection`, `should_abstain`, `validate_output_shape`.
- **Input:** raw query string / retrieval score+count / generated answer string.
- **Output:** `GuardrailResult(allowed: bool, reason: str)`.
- **Tools/access:** None — regex and arithmetic only, deliberately dependency-free so it's always
  available regardless of what backends are reachable.
- **Why NOT an agent:** These are single-purpose, stateless, deterministic checks — wrapping them in
  agent/graph machinery would add ceremony without adding capability. They're called *by*
  `rag_pipeline.py`, which is the actual orchestrator.

## 8. `answer_generator.py` — Response Generation (tool)

- **Why it exists:** Something has to turn (question + retrieved context) into an answer. Tries
  the real LLM first, falls back to a deterministic extractive method if unavailable — this is what
  let the rest of this project's answer-quality proxies run without network access.
- **Responsibility:** `generate_answer(question, context_chunks) -> {"answer", "method", "error"}`.
- **Input:** question string, list of retrieved chunks with metadata.
- **Output:** generated answer text + which method produced it.
- **Tools/access:** `get_azure_llm()` (existing project config) when reachable.
- **Why NOT its own agent node:** Same reasoning as guardrails — it's a single deterministic
  function call from `rag_pipeline.py`'s perspective; there's no branching inside it that a graph
  would express better than a try/except.

---

## Why not LangGraph for the query pipeline?

The project spec says: *"Do not add agents simply for the sake of claiming 'multi-agent
architecture.'"* The BRD-generation pipeline earned a graph because it has a real retry loop with a
conditional edge. The query pipeline, as built, has one `if` statement. Forcing it into a
`StateGraph` would satisfy a checklist item, not a design need — so it's a function. If/when this
pipeline grows a second real decision point (e.g., a repair loop on failed generation, or routing
between multiple domains' stores based on a classification step), that's the signal to convert it,
the same evidence-based way `validate_node`'s retry loop justified the other pipeline's graph.
