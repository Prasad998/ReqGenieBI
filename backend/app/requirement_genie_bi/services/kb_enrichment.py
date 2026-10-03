"""
kb_enrichment.py
---------------------------------------------------------
KB-BASED LANGUAGE ENRICHMENT (NO REASONING)

Purpose:
- Perform similarity search on the knowledge base
- Retrieve enterprise-standard BRD language
- STRICTLY for linguistic enrichment (not facts)

Rules:
- No hallucination
- No synthesis
- No section restructuring
- No LLM rewriting here
---------------------------------------------------------
"""

import os
import logging
import re
from typing import Dict, List, Optional, Tuple, Any

from app.requirement_genie_bi.utils.logger import setup_logger
from app.requirement_genie_bi.services.embeddings.local_vector_store import LocalTfidfStore

logger = setup_logger("kb_enrichment")


# -------------------------------------------------------------------
# Load all KB vector stores (subject-agnostic for now)
#
# CHANGE (Phase 2 fix): this used to hard-require Chroma + Azure OpenAI
# embeddings and would raise/return nothing if either wasn't reachable --
# which is exactly why this function's output was never actually wired
# into brd_assembler.py before (see main_pipeline.py / brd_assembler.py
# for the other half of this fix). It now falls back per-subject to the
# dependency-free LocalTfidfStore (services/embeddings/local_vector_store.py)
# under <subject>/local_store/ when Chroma/Azure aren't available, so
# retrieval degrades gracefully instead of silently disabling itself.
# -------------------------------------------------------------------
def load_kb_stores(kb_root: Optional[str] = None) -> List[Tuple[str, Any]]:
    if kb_root is None:
        from app.requirement_genie_bi.config.config import settings
        kb_root = settings.KNOWLEDGE_BASE_DIR

    stores: List[Tuple[str, Any]] = []

    if not os.path.exists(kb_root):
        logger.warning(f"KB directory not found: {kb_root}")
        return stores

    for subject in os.listdir(kb_root):
        subject_dir = os.path.join(kb_root, subject)
        chroma_path = os.path.join(subject_dir, "chroma_db")
        local_path = os.path.join(subject_dir, "local_store")

        store = None
        if os.path.exists(chroma_path):
            try:
                from langchain_chroma import Chroma
                from app.requirement_genie_bi.config.config import get_azure_embeddings
                store = Chroma(persist_directory=chroma_path, embedding_function=get_azure_embeddings())
                logger.info(f"Loaded KB store [{subject}] via Chroma/Azure OpenAI")
            except Exception as e:
                logger.info(f"Chroma/Azure unavailable for [{subject}] ({e}); trying local fallback.")

        if store is None and os.path.exists(local_path):
            try:
                store = LocalTfidfStore.load(local_path)
                if store is not None:
                    logger.info(f"Loaded KB store [{subject}] via local_tfidf fallback")
            except Exception as e:
                logger.warning(f"Failed to load local fallback store [{subject}] → {e}")

        if store is not None:
            stores.append((subject, store))
        else:
            logger.warning(f"No usable store found for subject [{subject}] (checked chroma_db/ and local_store/)")

    return stores


# -------------------------------------------------------------------
# Safe similarity search (TEXT ONLY)
# -------------------------------------------------------------------
def similarity_search_all(
    stores: List[Tuple[str, Any]],
    query: str,
    k: int = 4,
) -> List[str]:

    results: List[str] = []
    seen = set()

    for subject, store in stores:
        try:
            docs = store.similarity_search(query, k=k)
        except Exception:
            continue

        for d in docs:
            text = getattr(d, "page_content", "").strip()
            if not text:
                continue

            # HARD FILTERS
            if len(text.split()) < 6:
                continue
            if len(text) > 800:
                continue
            # BUGFIX (found when this function was first actually exercised
            # end-to-end -- it was previously dead code, never called from
            # main_pipeline.py). The original single-keyword check rejected
            # any snippet containing the word "from", which also matches
            # ordinary English ("load X from Salesforce CRM"), so it was
            # silently discarding ~100% of real snippets. Require raw
            # SQL-*shaped* text (>=2 distinct SQL keywords co-occurring)
            # instead of a single common word.
            sql_keywords = re.findall(r"\b(select|from|join|where|schema|insert|update|delete)\b", text.lower())
            if len(set(sql_keywords)) >= 2:
                continue

            if text in seen:
                continue

            seen.add(text)
            results.append(text)

    return results


# -------------------------------------------------------------------
# PUBLIC API
# -------------------------------------------------------------------
def enrich_sections_with_kb(
    sections: Dict[str, str],
    top_k_per_section: int = 4,
    kb_root: Optional[str] = None,
) -> Dict[str, List[str]]:
    """
    Input:
      sections: { section_key -> transcript text }
      kb_root: OPTIONAL override for the knowledge_base directory (mainly
        for testing without a configured .env). Defaults to
        settings.KNOWLEDGE_BASE_DIR when not provided, same as before.

    Output:
      { section_key -> [KB language snippets] }
    """

    logger.info("▶ START KB ENRICHMENT")

    kb_stores = load_kb_stores(kb_root=kb_root)
    if not kb_stores:
        logger.warning("No KB stores loaded. Skipping enrichment.")
        return {k: [] for k in sections.keys()}

    enriched: Dict[str, List[str]] = {}

    for section_key, section_text in sections.items():
        if not section_text or len(section_text.strip()) < 20:
            enriched[section_key] = []
            continue

        snippets = similarity_search_all(
            stores=kb_stores,
            query=section_text[:1000],  # bounded input
            k=top_k_per_section,
        )

        enriched[section_key] = snippets

        logger.info(
            f"[KB] {section_key}: {len(snippets)} snippets"
        )

    logger.info("✔ END KB ENRICHMENT")

    return enriched
