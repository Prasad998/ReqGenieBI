"""
embed_provider.py
------------------
Returns an (embed_fn, dim) pair for the pgvector backend, since pgvector
needs a fixed-dimension column decided at table-creation time -- unlike
Chroma, which hides the embedding call behind its own `embedding_function`
object. This is the one place PgVectorStore gets its embeddings from, so
swapping embedding providers is a change here only.

Tries Azure OpenAI first (already configured and confirmed working
against this project's real deployment), falls back to
Sentence-Transformers (same model already used by st_faiss_store.py) if
Azure isn't reachable. NOT executed anywhere this project has run so far
alongside a real Postgres instance -- reviewed, not run end-to-end.
"""
import logging
from typing import Callable, List, Tuple

logger = logging.getLogger("embed_provider")

_CACHED: dict = {}  # process-local memoization so we don't re-probe dimension on every call


def get_default_embed_fn(cache_key: str = "default") -> Tuple[Callable[[List[str]], List[List[float]]], int]:
    """
    Returns (embed_fn, dim). embed_fn takes a list of strings and returns
    a list of embedding vectors (one per input string, same order).
    """
    if cache_key in _CACHED:
        return _CACHED[cache_key]

    try:
        from app.requirement_genie_bi.config.config import get_azure_embeddings
        azure_embeddings = get_azure_embeddings()

        def embed_fn(texts: List[str]) -> List[List[float]]:
            return azure_embeddings.embed_documents(texts)

        dim = len(embed_fn(["dimension probe -- used once to size the pgvector column"])[0])
        logger.info(f"Using Azure OpenAI embeddings for pgvector (dim={dim}).")
        _CACHED[cache_key] = (embed_fn, dim)
        return _CACHED[cache_key]
    except Exception as e:
        logger.info(f"Azure embeddings unavailable for pgvector ({e}); trying Sentence-Transformers.")

    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

    def embed_fn(texts: List[str]) -> List[List[float]]:
        return model.encode(texts, convert_to_numpy=True, normalize_embeddings=True).tolist()

    dim = model.get_sentence_embedding_dimension()
    logger.info(f"Using Sentence-Transformers embeddings for pgvector (dim={dim}).")
    _CACHED[cache_key] = (embed_fn, dim)
    return _CACHED[cache_key]
