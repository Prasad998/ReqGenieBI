"""
answer_metrics.py
------------------
Proxy metrics for the answer-generation side of RAG evaluation, computed
WITHOUT an LLM judge (none reachable in this sandbox). These are lexical-
overlap heuristics, not semantic judgments -- clearly weaker than an
LLM-as-judge score, and documented as such everywhere they're reported.
They exist so the evaluation table can have real, computed numbers in
every column the spec asks for, rather than leaving three of four columns
blank.

  context_relevance(reference_answer, context)
      -> fraction of the reference answer's significant tokens that
         appear somewhere in the retrieved context. Proxy for "did
         retrieval surface the information needed to answer this."

  answer_correctness(generated_answer, reference_answer)
      -> token-overlap F1 (ROUGE-1-style) between generated and reference
         answers. Proxy for "is the generated answer actually right."

  faithfulness(generated_answer, context)
      -> fraction of the generated answer's tokens that also appear in
         the retrieved context. Proxy for "is the answer grounded in what
         was retrieved, rather than invented."
         CAVEAT: with the extractive fallback generator (this sandbox's
         only tested generation path), the answer IS a context chunk
         verbatim, so faithfulness trivially scores ~1.0 by construction.
         This metric only becomes discriminating once real LLM generation
         (which can paraphrase or drift) is in the loop -- see
         docs/EVALUATION.md.

Swap all three for an LLM-as-judge prompt (e.g. RAGAS or a custom
judge prompt) once real LLM access is available; the eval harness calls
these by name, so that's a localized change in this file only.
"""
import re
from collections import Counter
from typing import List, Optional

TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being", "to", "of", "in", "on",
    "for", "and", "or", "with", "this", "that", "it", "as", "by", "at", "from", "does", "do",
    "did", "what", "which", "who", "how", "when", "where", "why",
}


def _significant_tokens(text: str) -> List[str]:
    tokens = [t.lower() for t in TOKEN_RE.findall(text or "")]
    return [t for t in tokens if t not in STOPWORDS and len(t) > 2]


def context_relevance(reference_answer: str, context_text: str) -> Optional[float]:
    ref_tokens = set(_significant_tokens(reference_answer))
    if not ref_tokens:
        return None
    ctx_tokens = set(_significant_tokens(context_text))
    return round(len(ref_tokens & ctx_tokens) / len(ref_tokens), 4)


def answer_correctness(generated_answer: str, reference_answer: str) -> float:
    gen_counts = Counter(_significant_tokens(generated_answer))
    ref_counts = Counter(_significant_tokens(reference_answer))
    if not gen_counts or not ref_counts:
        return 0.0
    overlap = sum((gen_counts & ref_counts).values())
    precision = overlap / sum(gen_counts.values())
    recall = overlap / sum(ref_counts.values())
    if precision + recall == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), 4)


def faithfulness(generated_answer: str, context_text: str) -> Optional[float]:
    gen_tokens = _significant_tokens(generated_answer)
    if not gen_tokens:
        return None
    ctx_tokens = set(_significant_tokens(context_text))
    grounded = sum(1 for t in gen_tokens if t in ctx_tokens)
    return round(grounded / len(gen_tokens), 4)
