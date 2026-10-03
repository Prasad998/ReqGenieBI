"""
store_factory.py
-----------------
Single entry point for getting a retrieval store for a knowledge-base
subject/domain (e.g. "Pharma"). Tries backends in order of production
preference, falling back automatically:

    1. Postgres + pgvector (+ pgvectorscale)  (POSTGRES_DSN env var)  -- NEW production default
    2. ChromaDB + Azure OpenAI embeddings      (chroma_db/)            -- previous production default,
                                                                            kept as a fallback
    3. Sentence-Transformers + FAISS            (st_faiss/)             -- local semantic,
                                                                            no external API
    4. LocalTfidfStore (lexical fallback)       (local_store/)          -- zero dependencies

This is the one place that decides "which backend are we actually using",
so both ingestion (build_dwh_kb.py) and retrieval (kb_enrichment.py /
agent_graph / rag_pipeline) stay backend-agnostic.

CHANGE LOG: Postgres/pgvector added as the new #1 tier, replacing Chroma
as the production default per the decision to move off an embedded
single-process store onto a real multi-writer database. Chroma is left
in place as a fallback rather than deleted -- if POSTGRES_DSN isn't set,
or the postgres/pgvector/pgvectorscale extensions aren't reachable, the
system falls back to exactly the behavior it had before this change.
"""
import os
import logging
from typing import Optional

from app.requirement_genie_bi.services.embeddings.local_vector_store import LocalTfidfStore, RetrievedDoc

logger = logging.getLogger("store_factory")


class ChromaScoredWrapper:
    """
    Wraps a LangChain Chroma vectorstore so it exposes the SAME
    .similarity_search(query, k) -> List[RetrievedDoc] interface as
    LocalTfidfStore and SentenceTransformerFaissStore.

    Two real problems this fixes, found by actually running this against a
    live Chroma store:
    1. Chroma.similarity_search() returns plain Document objects with NO
       score attribute at all.
    2. Chroma.similarity_search_with_score() returns raw DISTANCE (lower
       = more similar) -- the opposite convention from every other
       backend in this project. Using similarity_search_with_relevance_scores()
       instead normalizes direction to "higher = more relevant".

    KNOWN OPEN ISSUE: the abstention threshold (0.15, in guardrails.py)
    was calibrated against LocalTfidfStore's raw cosine scores and is not
    guaranteed to match Chroma's (or now Postgres hybrid search's) score
    scale -- not yet recalibrated per backend.
    """
    def __init__(self, chroma_store):
        self._store = chroma_store

    def similarity_search(self, query: str, k: int = 4):
        try:
            results = self._store.similarity_search_with_relevance_scores(query, k=k)
        except Exception as e:
            logger.warning(f"similarity_search_with_relevance_scores failed ({e}); falling back to unscored search.")
            docs = self._store.similarity_search(query, k=k)
            return [RetrievedDoc(page_content=d.page_content, metadata=d.metadata, score=0.0) for d in docs]
        return [RetrievedDoc(page_content=doc.page_content, metadata=doc.metadata, score=float(score))
                for doc, score in results]


def _try_postgres(collection_name: str, require_nonempty: bool = True):
    """
    require_nonempty mirrors _try_chroma's flag below, for the same
    reason: ingestion needs a handle to an empty-but-about-to-be-populated
    table; retrieval should treat an empty table as "not ready" and fall
    through to the next backend instead of confidently returning nothing.
    """
    dsn = os.getenv("POSTGRES_DSN")
    if not dsn:
        logger.info("POSTGRES_DSN not set; skipping Postgres/pgvector backend.")
        return None
    try:
        from app.requirement_genie_bi.services.embeddings.pgvector_store import PgVectorStore
        from app.requirement_genie_bi.services.embeddings.embed_provider import get_default_embed_fn

        embed_fn, dim = get_default_embed_fn()
        store = PgVectorStore(dsn=dsn, collection_name=collection_name, embed_fn=embed_fn, embedding_dim=dim)
        store.ensure_schema()

        if require_nonempty and store.row_count() == 0:
            logger.info(f"Postgres table for '{collection_name}' has no rows yet; falling back.")
            return None
        return store
    except Exception as e:
        logger.info(f"Postgres/pgvector backend unavailable ({e}); trying Chroma.")
        return None


def _try_chroma(persist_dir: str, collection_name: str, require_nonempty: bool = True):
    """
    require_nonempty=True (default): used by the RETRIEVAL path (get_store,
    below) -- refuses to hand back an empty collection so callers don't
    silently query nothing instead of falling through to a populated
    fallback store.
    require_nonempty=False: used by the INGESTION path (build_dwh_kb.py) --
    a fresh collection IS empty before it's populated, so that check would
    wrongly reject a perfectly good handle to write into.
    """
    try:
        from langchain_chroma import Chroma
        from app.requirement_genie_bi.config.config import get_azure_embeddings
        embeddings = get_azure_embeddings()  # does NOT raise on bad/placeholder credentials
        store = Chroma(collection_name=collection_name, embedding_function=embeddings, persist_directory=persist_dir)
        if require_nonempty:
            try:
                count = store._collection.count()
            except Exception:
                count = None
            if not count:
                logger.info(f"Chroma collection at {persist_dir} has no documents (or couldn't be counted); falling back.")
                return None
        return store
    except Exception as e:
        logger.info(f"Chroma/Azure backend unavailable ({e}); trying Sentence-Transformers+FAISS.")
        return None


def _try_st_faiss(persist_dir: str):
    try:
        from app.requirement_genie_bi.services.embeddings.st_faiss_store import SentenceTransformerFaissStore
        store = SentenceTransformerFaissStore.load(persist_dir)
        if store is None:
            logger.info(f"No Sentence-Transformers+FAISS index found at {persist_dir}.")
        return store
    except Exception as e:
        logger.info(f"Sentence-Transformers+FAISS backend unavailable ({e}); falling back to local TF-IDF.")
        return None


def get_store(domain_dir: str, collection_name: str = "Pharma", prefer: str = "auto"):
    """
    domain_dir: e.g. knowledge_base/Pharma
    prefer: "postgres" | "chroma" | "st_faiss" | "local" | "auto"
            ("auto" tries postgres, then chroma, then st_faiss, then local)
    Returns (store, backend_name)
    """
    chroma_dir = os.path.join(domain_dir, "chroma_db")
    st_faiss_dir = os.path.join(domain_dir, "st_faiss")
    local_dir = os.path.join(domain_dir, "local_store")

    if prefer in ("postgres", "auto"):
        store = _try_postgres(collection_name)
        if store is not None:
            return store, "postgres"
        if prefer == "postgres":
            raise RuntimeError("Postgres/pgvector backend explicitly requested but unavailable.")

    if prefer in ("chroma", "auto"):
        store = _try_chroma(chroma_dir, collection_name)
        if store is not None:
            return ChromaScoredWrapper(store), "chroma"
        if prefer == "chroma":
            raise RuntimeError("Chroma backend explicitly requested but unavailable.")

    if prefer in ("st_faiss", "auto"):
        store = _try_st_faiss(st_faiss_dir)
        if store is not None:
            return store, "st_faiss"
        if prefer == "st_faiss":
            raise RuntimeError("Sentence-Transformers+FAISS backend explicitly requested but unavailable.")

    store = LocalTfidfStore.load(local_dir)
    if store is None:
        raise FileNotFoundError(f"No usable store found under {domain_dir} (checked postgres, chroma_db/, st_faiss/, local_store/).")
    return store, "local_tfidf"


def build_local_store(domain_dir: str, texts, metadatas, dim: int = 4096) -> LocalTfidfStore:
    store = LocalTfidfStore(dim=dim)
    store.build(texts, metadatas)
    local_dir = os.path.join(domain_dir, "local_store")
    store.save(local_dir)
    return store


def build_st_faiss_store(domain_dir: str, texts, metadatas):
    from app.requirement_genie_bi.services.embeddings.st_faiss_store import SentenceTransformerFaissStore
    store = SentenceTransformerFaissStore()
    store.build(texts, metadatas)
    st_faiss_dir = os.path.join(domain_dir, "st_faiss")
    store.save(st_faiss_dir)
    return store


def build_postgres_store(collection_name: str, texts, metadatas):
    """
    Unlike the other build_* helpers, this one isn't keyed by domain_dir --
    Postgres data lives in the database, not on disk, so there's no local
    folder to write to. The connection is entirely determined by
    POSTGRES_DSN; raises if that's not set, rather than silently doing
    nothing.
    """
    dsn = os.environ["POSTGRES_DSN"]  # deliberately KeyError, not .get(), if unset during an explicit postgres ingest
    from app.requirement_genie_bi.services.embeddings.pgvector_store import PgVectorStore
    from app.requirement_genie_bi.services.embeddings.embed_provider import get_default_embed_fn

    embed_fn, dim = get_default_embed_fn()
    store = PgVectorStore(dsn=dsn, collection_name=collection_name, embed_fn=embed_fn, embedding_dim=dim)
    store.build(texts, metadatas)
    return store
