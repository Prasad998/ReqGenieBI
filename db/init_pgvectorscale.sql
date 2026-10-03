-- db/init_pgvectorscale.sql
-- --------------------------
-- Reference only -- PgVectorStore.ensure_schema() (in
-- backend/app/requirement_genie_bi/services/embeddings/pgvector_store.py)
-- runs the equivalent of this automatically, idempotently, every time a
-- store is constructed. You do NOT need to run this file by hand for the
-- app to work. It's here so the schema is inspectable without reading
-- Python, and so you can run it manually via `psql` to sanity-check the
-- extensions are actually available in your container before debugging
-- anything else.
--
-- Usage (optional, for manual verification only):
--   docker compose up -d timescaledb
--   psql "postgresql://postgres:password@localhost:5432/postgres" -f db/init_pgvectorscale.sql

CREATE EXTENSION IF NOT EXISTS vector CASCADE;

-- This will fail on a plain postgres image without the extension built in.
-- The Python code catches that failure and falls back to pgvector's own
-- HNSW index automatically -- it is NOT a fatal error for the app, only
-- for this manual script if you're using the wrong base image.
CREATE EXTENSION IF NOT EXISTS vectorscale CASCADE;

-- Example table shape (the real table name is derived from whichever
-- collection_name/chunk-size config is being ingested, e.g. "pharma_c128" --
-- see PgVectorStore._sanitize_table_name). This is illustrative, not
-- something you need to create by hand.
CREATE TABLE IF NOT EXISTS example_chunks (
    id BIGSERIAL PRIMARY KEY,
    document_id TEXT,
    document_type TEXT,
    domain TEXT,
    project TEXT,
    chunk_index INT,
    source TEXT,
    content TEXT NOT NULL,
    content_tsv TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    embedding VECTOR(1536)  -- dimension must match your embedding model's actual output size
);

-- Full-text search index (the "keyword" half of hybrid search)
CREATE INDEX IF NOT EXISTS example_chunks_tsv_idx
    ON example_chunks USING GIN (content_tsv);

-- Vector ANN index -- pgvectorscale's StreamingDiskANN, if the extension
-- above succeeded:
CREATE INDEX IF NOT EXISTS example_chunks_diskann_idx
    ON example_chunks USING diskann (embedding);

-- Fallback if vectorscale isn't available -- plain pgvector HNSW:
-- CREATE INDEX IF NOT EXISTS example_chunks_hnsw_idx
--     ON example_chunks USING hnsw (embedding vector_cosine_ops);

DROP TABLE IF EXISTS example_chunks;  -- this file is illustrative only; remove this line if you want to keep it
