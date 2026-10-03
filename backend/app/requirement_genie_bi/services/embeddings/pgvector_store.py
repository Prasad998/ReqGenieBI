"""
pgvector_store.py
-------------------
Postgres + pgvector (+ pgvectorscale where available) retrieval backend,
with hybrid search: vector similarity + Postgres full-text search,
combined via Reciprocal Rank Fusion (RRF).

WHY POSTGRES INSTEAD OF CHROMA: Chroma is an embedded, single-process
store -- fine for one server, but it doesn't give concurrent writers,
replication, backups, or the ability to join retrieved chunks against
other relational data. Postgres + pgvector gives all of that essentially
for free, since it's just another table in a database most production
systems already run.

WHY PGVECTORSCALE SPECIFICALLY: it adds a StreamingDiskANN index
(`CREATE INDEX ... USING diskann`), designed to keep ANN search fast as a
table grows into the millions of rows. Plain pgvector's own HNSW index
gets slow to *build* at that scale (though queries stay fast) -- this
project's corpus (5,000 docs, tens of thousands of chunks) isn't
anywhere near where that distinction matters yet. The point of moving to
Postgres now is to not need a second migration when it does.

WHY HYBRID SEARCH (this project's own experiments justify it, not a
generic RAG-best-practice claim): docs/EVALUATION.md documented that this
corpus's heavily-templated phrasing causes both lexical (TF-IDF) AND
semantic retrieval to struggle at 5,000-document scale, in different
ways. Combining a vector-similarity ranking with a plain full-text
keyword ranking via RRF is a standard pattern for exactly this failure
mode (same idea used by Supabase's and Elastic's hybrid search) -- it
gives exact-token matches (document IDs, table names, KPI names) a
chance to surface even when the embedding alone doesn't rank them highly.

GRACEFUL DEGRADATION: tries to build a `diskann` index; if the
`vectorscale` extension isn't installed (e.g. a plain postgres:16 image
instead of timescale/timescaledb-ha), falls back automatically to
pgvector's own `hnsw` index. Search and RRF fusion work identically
either way -- pgvectorscale only changes which index the ANN search uses
under the hood.

NOT EXECUTED anywhere this project has run so far -- no PostgreSQL,
psycopg, pgvector, or pgvectorscale available in any sandbox this code
has touched. Internally consistent with the rest of this project's store
interface (RetrievedDoc, .similarity_search(query, k)); the RRF fusion
logic specifically was unit-tested against a mock cursor before this was
handed over (see the accompanying verification), but the SQL itself has
not run against a real database yet.

KNOWN OPEN ISSUE, same category as the Chroma-vs-local abstention gap
already documented in docs/EVALUATION.md: hybrid search's returned
`.score` is an RRF fusion score, NOT a cosine similarity -- it lands in a
much smaller numeric range (roughly 0 to ~0.033 for two contributing
lists) than the pure-vector search's [0,1] similarity, or than the
local/Chroma backends' scores. `guardrails.ABSTAIN_SCORE_THRESHOLD`
(0.15, calibrated on the local backend, already known not to transfer to
Chroma) will need its OWN fresh calibration pass against this backend --
not yet done, and it's the same open problem, now with a third backend
added to the list.
"""
import logging
from typing import List, Dict, Any, Callable, Tuple

from app.requirement_genie_bi.services.embeddings.local_vector_store import RetrievedDoc

logger = logging.getLogger("pgvector_store")

RRF_K = 60  # standard constant from the original Reciprocal Rank Fusion paper;
            # dampens how much rank 1 dominates over rank 2, 3, ...


def _sanitize_table_name(name: str) -> str:
    """Postgres identifiers: lowercase, [a-z0-9_] only, can't start with a digit."""
    cleaned = "".join(c if (c.isalnum() or c == "_") else "_" for c in name.lower())
    if cleaned and cleaned[0].isdigit():
        cleaned = f"t_{cleaned}"
    return cleaned or "chunks"


class PgVectorStore:
    def __init__(
        self,
        dsn: str,
        collection_name: str,
        embed_fn: Callable[[List[str]], List[List[float]]],
        embedding_dim: int,
        use_hybrid: bool = True,
    ):
        """
        dsn: Postgres connection string, e.g.
             postgresql://postgres:password@localhost:5432/postgres
        collection_name: becomes the (sanitized) table name -- one table
             per chunk-size/domain config, matching how Chroma used one
             collection per config in this project.
        embed_fn: texts -> embedding vectors. This class never calls an
             embedding API directly -- see embed_provider.py for the
             actual Azure OpenAI / Sentence-Transformers choice.
        embedding_dim: must exactly match embed_fn's output size; pgvector
             columns are fixed-dimension.
        """
        self.dsn = dsn
        self.table_name = _sanitize_table_name(collection_name)
        self.embed_fn = embed_fn
        self.embedding_dim = embedding_dim
        self.use_hybrid = use_hybrid
        self._index_kind = None  # set by ensure_schema(): "diskann" or "hnsw"

    def _connect(self):
        import psycopg
        return psycopg.connect(self.dsn, autocommit=True)

    # -----------------------------------------------------------------
    # Schema setup -- idempotent, safe to call on every store construction
    # -----------------------------------------------------------------
    def ensure_schema(self) -> str:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("CREATE EXTENSION IF NOT EXISTS vector CASCADE;")

                vectorscale_available = False
                try:
                    cur.execute("CREATE EXTENSION IF NOT EXISTS vectorscale CASCADE;")
                    vectorscale_available = True
                except Exception as e:
                    logger.info(
                        f"pgvectorscale extension unavailable ({e}); "
                        "will use pgvector's own HNSW index instead."
                    )

                cur.execute(f"""
                    CREATE TABLE IF NOT EXISTS {self.table_name} (
                        id BIGSERIAL PRIMARY KEY,
                        document_id TEXT,
                        document_type TEXT,
                        domain TEXT,
                        project TEXT,
                        chunk_index INT,
                        source TEXT,
                        content TEXT NOT NULL,
                        content_tsv TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
                        embedding VECTOR({self.embedding_dim})
                    );
                """)

                cur.execute(f"""
                    CREATE INDEX IF NOT EXISTS {self.table_name}_tsv_idx
                    ON {self.table_name} USING GIN (content_tsv);
                """)

                if vectorscale_available:
                    try:
                        cur.execute(f"""
                            CREATE INDEX IF NOT EXISTS {self.table_name}_diskann_idx
                            ON {self.table_name} USING diskann (embedding);
                        """)
                        self._index_kind = "diskann"
                    except Exception as e:
                        logger.warning(f"diskann index creation failed ({e}); falling back to hnsw.")

                if self._index_kind is None:
                    cur.execute(f"""
                        CREATE INDEX IF NOT EXISTS {self.table_name}_hnsw_idx
                        ON {self.table_name} USING hnsw (embedding vector_cosine_ops);
                    """)
                    self._index_kind = "hnsw"

        logger.info(f"{self.table_name}: schema ready, ANN index = {self._index_kind}")
        return self._index_kind

    def row_count(self) -> int:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(f"SELECT count(*) FROM {self.table_name};")
                return cur.fetchone()[0]

    # -----------------------------------------------------------------
    # Ingestion
    # -----------------------------------------------------------------
    def build(self, texts: List[str], metadatas: List[Dict[str, Any]], batch_size: int = 100):
        self.ensure_schema()

        embeddings: List[List[float]] = []
        for i in range(0, len(texts), batch_size):
            embeddings.extend(self.embed_fn(texts[i:i + batch_size]))

        with self._connect() as conn:
            with conn.cursor() as cur:
                for text, meta, emb in zip(texts, metadatas, embeddings):
                    cur.execute(
                        f"""
                        INSERT INTO {self.table_name}
                            (document_id, document_type, domain, project, chunk_index, source, content, embedding)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            meta.get("document_id"), meta.get("document_type"), meta.get("domain"),
                            meta.get("project"), meta.get("chunk_index"), meta.get("source"),
                            text, emb,
                        ),
                    )
        logger.info(f"{self.table_name}: inserted {len(texts)} chunks (index={self._index_kind})")

    # -----------------------------------------------------------------
    # Retrieval
    # -----------------------------------------------------------------
    def similarity_search(self, query: str, k: int = 4) -> List[RetrievedDoc]:
        if self.use_hybrid:
            return self._hybrid_search(query, k)
        return self._vector_search(query, k)

    def _vector_search(self, query: str, k: int) -> List[RetrievedDoc]:
        qvec = self.embed_fn([query])[0]
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT document_id, document_type, domain, project, chunk_index, source, content,
                           1 - (embedding <=> %s) AS similarity
                    FROM {self.table_name}
                    ORDER BY embedding <=> %s
                    LIMIT %s;
                    """,
                    (qvec, qvec, k),
                )
                rows = cur.fetchall()
        return [self._row_to_doc(row[:7], score=row[7]) for row in rows]

    def _hybrid_search(self, query: str, k: int, candidate_pool: int = 30) -> List[RetrievedDoc]:
        """Reciprocal Rank Fusion of vector similarity and full-text search.
        See the module docstring's "KNOWN OPEN ISSUE" note on score scale."""
        qvec = self.embed_fn([query])[0]

        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT document_id, document_type, domain, project, chunk_index, source, content
                    FROM {self.table_name}
                    ORDER BY embedding <=> %s
                    LIMIT %s;
                    """,
                    (qvec, candidate_pool),
                )
                vector_rows = cur.fetchall()

                cur.execute(
                    f"""
                    SELECT document_id, document_type, domain, project, chunk_index, source, content
                    FROM {self.table_name}
                    WHERE content_tsv @@ plainto_tsquery('english', %s)
                    ORDER BY ts_rank_cd(content_tsv, plainto_tsquery('english', %s)) DESC
                    LIMIT %s;
                    """,
                    (query, query, candidate_pool),
                )
                text_rows = cur.fetchall()

        return self._fuse_rrf(vector_rows, text_rows, k)

    @staticmethod
    def _fuse_rrf(vector_rows, text_rows, k: int) -> List[RetrievedDoc]:
        """
        Pulled out as its own staticmethod (rather than inlined in
        _hybrid_search) specifically so it can be unit-tested without a
        database connection -- this is the part of hybrid search that's
        pure logic, and the part most likely to have an off-by-one or
        dedup bug if written carelessly.
        """
        def row_key(row):
            # (document_id, chunk_index) is a stable-enough identity for
            # fusing the two rank lists without a round trip for a real id.
            return (row[0], row[4])

        rrf_scores: Dict[tuple, float] = {}
        row_lookup: Dict[tuple, tuple] = {}

        for rank, row in enumerate(vector_rows, start=1):
            key = row_key(row)
            rrf_scores[key] = rrf_scores.get(key, 0.0) + 1.0 / (rank + RRF_K)
            row_lookup[key] = row

        for rank, row in enumerate(text_rows, start=1):
            key = row_key(row)
            rrf_scores[key] = rrf_scores.get(key, 0.0) + 1.0 / (rank + RRF_K)
            row_lookup[key] = row

        ranked = sorted(rrf_scores.items(), key=lambda kv: kv[1], reverse=True)[:k]
        return [PgVectorStore._row_to_doc(row_lookup[key], score=score) for key, score in ranked]

    @staticmethod
    def _row_to_doc(row: Tuple, score: float) -> RetrievedDoc:
        document_id, document_type, domain, project, chunk_index, source, content = row
        metadata = {
            "document_id": document_id, "document_type": document_type, "domain": domain,
            "project": project, "chunk_index": chunk_index, "source": source,
        }
        return RetrievedDoc(page_content=content, metadata=metadata, score=float(score))
