"""
answer_generator.py
--------------------
Generates an answer from a question + retrieved context chunks.

Tries the existing project's Azure OpenAI LLM (get_azure_llm(), already
used elsewhere in this project for transcript_preprocessing) first. If
that's unavailable (no network/credentials -- the case in this sandbox)
or raises, falls back to a deterministic EXTRACTIVE answer: return the
single retrieved chunk with the highest exact-token overlap with the
question, verbatim, with a citation. This isn't a substitute for real
generation quality, but it IS a genuine, testable, always-available
fallback path (real "LLM failure" guardrail behavior, not a stub) and
It IS what let this project's answer-quality proxies actually run without
network access -- see docs/EVALUATION.md.
"""
import logging
import math
import re
from collections import Counter
from typing import List, Dict, Any, Tuple

logger = logging.getLogger("answer_generator")

TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


def _tokenize(text: str) -> List[str]:
    return [t.lower() for t in TOKEN_RE.findall(text)]


def _overlap_score(query: str, text: str) -> float:
    q_tokens = _tokenize(query)
    t_tokens = _tokenize(text)
    if not q_tokens or not t_tokens:
        return 0.0
    t_counts = Counter(t_tokens)
    overlap = sum(t_counts.get(tok, 0) for tok in q_tokens)
    return overlap / math.sqrt(len(t_tokens))


def extractive_fallback_answer(question: str, context_chunks: List[Dict[str, Any]]) -> Tuple[str, str]:
    """
    Returns (answer_text, source_document_id). Picks the context chunk
    with the highest exact-token overlap with the question and returns it
    verbatim as the "answer", with an explicit citation -- deterministic,
    always available, no LLM required.
    """
    if not context_chunks:
        return "No relevant context was retrieved for this question.", ""

    scored = sorted(context_chunks, key=lambda c: _overlap_score(question, c["page_content"]), reverse=True)
    best = scored[0]
    doc_id = best["metadata"].get("document_id", "unknown")
    return f"[Extractive, from {doc_id}] {best['page_content']}", doc_id


def generate_answer(question: str, context_chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Returns {"answer": str, "source_document_id": str, "method": "llm"|"extractive_fallback",
              "error": Optional[str]}
    """
    try:
        from app.requirement_genie_bi.config.config import get_azure_llm

        llm = get_azure_llm()
        context_text = "\n\n---\n\n".join(
            f"[{c['metadata'].get('document_id', 'unknown')}] {c['page_content']}" for c in context_chunks
        )
        prompt = (
            "Answer the question using ONLY the context below. If the context does not contain "
            "the answer, say so explicitly rather than guessing. Cite the document_id you used.\n\n"
            f"Context:\n{context_text}\n\nQuestion: {question}\nAnswer:"
        )
        response = llm.invoke(prompt)
        answer_text = getattr(response, "content", str(response))
        return {"answer": answer_text, "source_document_id": None, "method": "llm", "error": None}
    except Exception as e:
        logger.info(f"LLM generation unavailable ({e}); using extractive fallback.")
        answer_text, doc_id = extractive_fallback_answer(question, context_chunks)
        return {"answer": answer_text, "source_document_id": doc_id, "method": "extractive_fallback", "error": str(e)}
