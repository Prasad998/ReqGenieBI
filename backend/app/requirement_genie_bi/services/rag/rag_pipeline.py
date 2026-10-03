"""
rag_pipeline.py
----------------
THE missing piece from the first pass of this project: an actual
question-answering RAG pipeline (as opposed to the transcript->BRD
*generation* pipeline in main_pipeline.py, which is a different, older
use case that happens to share the retrieval layer).

    question -> [guardrail: validate_input]
             -> [guardrail: detect_prompt_injection]
             -> [cache check]
             -> retrieve (store.similarity_search)
             -> rerank (optional)
             -> [guardrail: should_abstain on low confidence / empty]
             -> generate_answer (LLM or extractive fallback)
             -> [guardrail: validate_output_shape]
             -> [cache write]
             -> [observability: RequestMetrics.log()]
             -> response

This is deliberately a plain function, not a class, and deliberately NOT
wrapped in LangGraph -- it's a straight-line pipeline with no branching
state machine needed (the one conditional branch, abstention, is a single
if/else). The LangGraph agent_graph/ module is reserved for the
BRD-generation pipeline's validate/retry loop, where the branching is
real. Not every RAG pipeline needs to be a graph; this project only adds
one where main_pipeline.py's actual branching justified it (see
docs/ARCHITECTURE.md "why an agent was preferable to a function/chain").

Fully testable in this sandbox: uses LocalTfidfStore + the extractive
fallback generator, so it runs end-to-end with zero external
dependencies. Swap the store backend (store_factory.get_store) and the
LLM becomes reachable and this same function starts using real
generation -- no caller-side change needed.
"""
import time
import uuid
import logging
from typing import Dict, Any, Optional

from app.requirement_genie_bi.services.guardrails import guardrails
from app.requirement_genie_bi.services.rag.answer_generator import generate_answer
from app.requirement_genie_bi.services.observability.metrics import RequestMetrics
from app.requirement_genie_bi.services.cache.response_cache import cache_key

logger = logging.getLogger("rag_pipeline")


def answer_query(
    question: str,
    store,
    backend_name: str,
    cache=None,
    k: int = 5,
    rerank_pool: int = 20,
    use_reranker: bool = True,
    cache_ttl: float = 300,
    include_debug: bool = False,
) -> Dict[str, Any]:
    """
    store: any object exposing .similarity_search(query, k) -> List[RetrievedDoc]
           (LocalTfidfStore, SentenceTransformerFaissStore, or a LangChain
           Chroma retriever all satisfy this).
    include_debug: when True, includes the raw retrieved context text and
        ranked document-id list in the response. Off by default (normal
        API responses shouldn't ship full context back to the caller) --
        the eval harness turns it on to compute context-relevance/
        faithfulness proxy metrics against the actual retrieved text.
    Returns a JSON-serializable response dict. Never raises -- guardrail
    rejections and errors are returned as a structured response instead,
    so a caller (FastAPI endpoint or CLI) doesn't need its own try/except
    for the common failure paths.
    """
    metrics = RequestMetrics(request_id=str(uuid.uuid4()), query=question, started_at=time.time(), backend=backend_name)

    # --- Guardrail: input validation ---
    input_check = guardrails.validate_input(question)
    if not input_check.allowed:
        metrics.error = input_check.reason
        metrics.finish().log()
        return {"status": "rejected", "reason": input_check.reason, "answer": None, "sources": []}

    # --- Guardrail: prompt injection ---
    injection_check = guardrails.detect_prompt_injection(question)
    if not injection_check.allowed:
        metrics.error = injection_check.reason
        metrics.finish().log()
        return {"status": "rejected", "reason": injection_check.reason, "answer": None, "sources": []}

    # --- Cache check ---
    ckey = cache_key("rag_answer", question, k, use_reranker) if cache else None
    if cache is not None:
        cached = cache.get(ckey)
        if cached is not None:
            metrics.cache_hit = True
            metrics.finish().log()
            return cached

    # --- Retrieval ---
    t0 = time.time()
    pool_k = rerank_pool if use_reranker else k
    candidates = store.similarity_search(question, k=pool_k)
    metrics.retrieval_latency_ms = round((time.time() - t0) * 1000, 3)
    metrics.n_candidates_retrieved = len(candidates)
    metrics.retrieval_scores = [round(c.score, 4) for c in candidates]
    metrics.top_retrieval_score = candidates[0].score if candidates else 0.0

    # --- Reranking (optional) ---
    if use_reranker and candidates:
        from app.requirement_genie_bi.services.embeddings.reranker import rerank
        t0 = time.time()
        candidates = rerank(question, candidates, top_n=k)
        metrics.rerank_latency_ms = round((time.time() - t0) * 1000, 3)
        metrics.reranked = True
    else:
        candidates = candidates[:k]

    # --- Guardrail: abstain on low confidence / missing context ---
    abstain_check = guardrails.should_abstain(metrics.top_retrieval_score, len(candidates))
    if not abstain_check.allowed:
        metrics.abstained = True
        metrics.finish().log()
        response = {
            "status": "abstained",
            "reason": abstain_check.reason,
            "answer": "I don't have enough information in the knowledge base to answer this confidently.",
            "sources": [],
        }
        if include_debug:
            response["debug_retrieved_document_ids"] = [c.metadata.get("document_id", "unknown") for c in candidates]
        if cache is not None:
            cache.set(ckey, response, ttl=cache_ttl)
        return response

    # --- Generation ---
    context_chunks = [{"page_content": c.page_content, "metadata": c.metadata} for c in candidates]
    t0 = time.time()
    gen_result = generate_answer(question, context_chunks)
    metrics.generation_latency_ms = round((time.time() - t0) * 1000, 3)
    metrics.fallback_used = gen_result["method"] == "extractive_fallback"
    metrics.approx_prompt_tokens = sum(len(c["page_content"].split()) for c in context_chunks)
    metrics.approx_completion_tokens = len(gen_result["answer"].split())

    # --- Guardrail: output shape ---
    output_check = guardrails.validate_output_shape(gen_result["answer"])
    if not output_check.allowed:
        metrics.error = output_check.reason
        metrics.finish().log()
        return {"status": "generation_failed", "reason": output_check.reason, "answer": None, "sources": []}

    sources = sorted({c.metadata.get("document_id", "unknown") for c in candidates})
    response = {
        "status": "ok",
        "answer": gen_result["answer"],
        "sources": sources,
        "generation_method": gen_result["method"],
        "retrieval_backend": backend_name,
        "top_retrieval_score": round(metrics.top_retrieval_score, 4),
    }
    if include_debug:
        response["debug_retrieved_document_ids"] = [c.metadata.get("document_id", "unknown") for c in candidates]
        response["debug_context_text"] = "\n".join(c.page_content for c in candidates)

    metrics.finish().log()
    if cache is not None:
        cache.set(ckey, response, ttl=cache_ttl)
    return response
